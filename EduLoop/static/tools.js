'use strict'
// Canvas edits stay local. Only a flattened copy is submitted to OCR.
let sheet=null,mode='mask',startPoint=null,rawCanvas=null,voiceSession=null
function capturePanel(){
 return '<article><h2>拍照与整卷拆题</h2><p>先在预览中遮盖姓名、学校和人脸，再识别。支持单栏编号题。双栏请先裁剪为单栏，每栏分别识别。</p><input id="photo" type="file" accept="image/jpeg,image/png"><div id="edit" hidden><div class="actions">'+B('遮盖隐私','mask',true)+B('裁切选区','crop')+B('向右旋转','rotate')+B('恢复原图','resetImg')+'</div><small id="tip">在图片上拖出矩形，松手遮盖。</small><canvas id="preview" aria-label="试卷预览"></canvas>'+tick('privacy','我已检查处理后的图片，可以传至家庭服务器')+B('识别并拆题','ocr',true)+'</div><div id="lines"></div></article>'
}
function copyCanvas(src,x=0,y=0,w=src.width,h=src.height){
 const out=document.createElement('canvas');out.width=w;out.height=h
 out.getContext('2d').drawImage(src,x,y,w,h,0,0,w,h)
 return out
}
function repaint(){
 const canvas=$('preview')
 if(!canvas||!sheet)return
 canvas.width=sheet.width;canvas.height=sheet.height
 canvas.getContext('2d').drawImage(sheet,0,0)
}
function edited(){
 $('privacy').checked=false;$('lines').innerHTML='';source='';photo=[]
 $('source').value=String(Date.now());startPoint=null;repaint()
}
async function loadPage(file){
 if(!file||file.size>10485760||!['image/jpeg','image/png'].includes(file.type))throw Error('请选择 10 MB 以内的 JPEG 或 PNG')
 const bitmap=await createImageBitmap(file)
 const scale=Math.min(1,2600/bitmap.width,3200/bitmap.height)
 rawCanvas=document.createElement('canvas')
 rawCanvas.width=Math.round(bitmap.width*scale);rawCanvas.height=Math.round(bitmap.height*scale)
 const ctx=rawCanvas.getContext('2d');ctx.fillStyle='white';ctx.fillRect(0,0,rawCanvas.width,rawCanvas.height)
 ctx.drawImage(bitmap,0,0,rawCanvas.width,rawCanvas.height);bitmap.close()
 sheet=copyCanvas(rawCanvas);$('edit').hidden=false;edited()
 const canvas=$('preview')
 function xy(e){
 const r=canvas.getBoundingClientRect()
 return [Math.max(0,Math.min(sheet.width,Math.round((e.clientX-r.left)*sheet.width/r.width))),Math.max(0,Math.min(sheet.height,Math.round((e.clientY-r.top)*sheet.height/r.height)))]
 }
 canvas.onpointerdown=e=>{canvas.setPointerCapture(e.pointerId);startPoint=xy(e)}
 canvas.onpointercancel=()=>{startPoint=null;repaint()}
 canvas.onpointermove=e=>{
 if(!startPoint)return
 const [x,y]=xy(e),[sx,sy]=startPoint,ctx=canvas.getContext('2d')
 ctx.drawImage(sheet,0,0);ctx.fillStyle=mode==='mask'?'#111':'#00868855';ctx.fillRect(sx,sy,x-sx,y-sy)
 }
 canvas.onpointerup=e=>{
 if(!startPoint)return
 let [x,y]=xy(e),[sx,sy]=startPoint,w=Math.abs(x-sx),h=Math.abs(y-sy)
 startPoint=null
 if(w<5||h<5){repaint();return}
 if(mode==='crop')sheet=copyCanvas(sheet,Math.min(x,sx),Math.min(y,sy),w,h)
 else{let ctx=sheet.getContext('2d');ctx.fillStyle='black';ctx.fillRect(Math.min(x,sx),Math.min(y,sy),w,h)}
 edited()
 }
}
function highlight(i){
 repaint()
 const ctx=$('preview').getContext('2d')
 for(const row of photo[i].rows){
 const [x,y,w,h]=row.rect;ctx.fillStyle=row.confidence<75?'#ff602d55':'#efd04666'
 ctx.fillRect(x*sheet.width,y*sheet.height,w*sheet.width,h*sheet.height)
 }
 $('preview').scrollIntoView({block:'nearest'})
}
function scanRow(g,i){
 return '<div class="panel">'+tick('use'+i,'收录第 '+g.part+' 题',false)+'<small class="'+(g.uncertain?'red':'')+'">'+(g.uncertain?'请重点核对 · ':'')+'最低识别置信分 '+g.confidence+'</small> '+B('定位原文','locate:'+i)+I('part'+i,'题号',g.part)+A('body'+i,'核对题干',g.text)+A('ans'+i,'学生原答，可稍后补充',g.answer)+A('work'+i,'原始解题步骤，可稍后补充')+options('node'+i)+'</div>'
}
async function scanAction(action,k){
 if(action==='crop'||action==='mask'){
 mode=action;$('tip').textContent=mode==='mask'?'在图片上拖出矩形，松手遮盖。':'在图片上框选要保留的区域。'
 for(let v of ['mask','crop'])document.querySelector('[data-action="'+v+'"]').className=v===mode?'on':''
 }
 if(action==='rotate'){
 const rotated=document.createElement('canvas');rotated.width=sheet.height;rotated.height=sheet.width
 const ctx=rotated.getContext('2d');ctx.translate(rotated.width,0);ctx.rotate(Math.PI/2);ctx.drawImage(sheet,0,0)
 sheet=rotated;edited()
 }
 if(action==='resetImg'){sheet=copyCanvas(rawCanvas);edited()}
 if(action==='locate')highlight(+k)
 if(action==='ocr'){
 if(!sheet||!C('privacy'))throw Error('请先检查图片并确认隐私遮盖。')
 const image=sheet.toDataURL('image/jpeg',.95).split(',')[1]
 notify('识别中，请稍候…')
 const r=await api('photo',{image})
 source=r.source;photo=r.groups;$('source').value=source
 $('lines').innerHTML=photo.map(scanRow).join('')+(photo.length?B('批量加入待复核','batch',true):'')
 notify(photo.length?'请逐条核对并勾选，低置信行可定位原文，必要时使用下方手录。':'未识别文字，请重拍或手录。')
 }
 if(action==='batch'){
 let rows=photo.flatMap((_,i)=>C('use'+i)?[{part:V('part'+i),text:V('body'+i),answer:V('ans'+i),working:V('work'+i),node:V('node'+i)}]:[])
 if(!rows.length)throw Error('请先勾选题目')
 let r=await api('batch',{source,rows})
 for(let i=0;i<photo.length;i++)$('use'+i).checked=false
 notify('新增 '+r.added+' 题，重复 '+r.duplicates+' 题。可继续选题，完成后刷新查看待复核箱。')
 }
}
function variantPanel(){
 return '<article><h2>变式审核</h2><p>按已确认错因生成。请核对题意、难度和答案，选择一个版本。学生先独立订正原题，下一次到期再做变式。</p>'+S.variants.map(v=>'<details><summary>'+E(name(v.node))+' · '+v.focus+'</summary><small>'+E(v.reason)+'</small><p>'+E(v.text)+'</p><p>参考　'+E(v.answer)+'　'+E(v.hint)+'</p>'+B('确认采用','variant:'+v.id,true)+'</details>').join('')+(!S.variants.length?'<small>目前没有可生成的新变式。</small>':'')+'<details><summary>最近确认的变式 · '+S.savedVariants.length+'</summary>'+S.savedVariants.map(v=>'<p>'+E(v.text)+'</p>').join('')+'</details></article>'
}
function oralPanel(){
 if(!S.voice)return '<small>未授权语音转写，可直接输入文字或由家长忠实转录。</small>'
 return '<div class="panel"><small>仅录制英文作答。停止后先试听，确认后才传到家长授权的转写服务。最长 30 秒。</small><div class="actions">'+B('开始录音','record')+B('停止录音','stopVoice')+B('放弃录音','discardVoice')+'</div><div id="audioReview"></div></div>'
}
function discardVoice(){
 const session=voiceSession;voiceSession=null
 if(session){clearTimeout(session.timeout);if(session.rec.state==='recording')session.rec.stop();session.stream.getTracks().forEach(t=>t.stop());if(session.url)URL.revokeObjectURL(session.url)}
 if($('audioReview'))$('audioReview').innerHTML=''
}
async function voiceAction(cmd){
 if(cmd==='discardVoice')return discardVoice()
 if(cmd==='stopVoice'){if(voiceSession?.rec.state==='recording')voiceSession.rec.stop();return}
 if(cmd==='transcribe'){
 let s=voiceSession;if(!s?.clip)throw Error('请先录音')
 let clip=S.voiceWav?await voiceWav(s.clip):s.clip
 let audio=await readFile(clip)
 if(voiceSession!==s)return
 let r=await api('transcribe',{audio,mime:clip.type})
 if(voiceSession===s){$('text').value=(V('text')+' '+r.text).trim();discardVoice();notify('请核对转写内容，修改后再发送。')}
 return
 }
 discardVoice()
 let stream
 try{
 if(!navigator.mediaDevices?.getUserMedia||!window.MediaRecorder)throw Error()
 stream=await navigator.mediaDevices.getUserMedia({audio:true})
 const rec=new MediaRecorder(stream),parts=[],s={rec,stream};voiceSession=s
 rec.ondataavailable=e=>{if(e.data.size)parts.push(e.data)}
 rec.onstop=()=>{
 stream.getTracks().forEach(t=>t.stop());clearTimeout(s.timeout)
 if(voiceSession!==s||!$('audioReview'))return
 s.clip=new Blob(parts,{type:rec.mimeType||parts[0]?.type});s.url=URL.createObjectURL(s.clip)
 $('audioReview').innerHTML='<audio controls></audio>'+B('确认上传并转写','transcribe',true)
 $('audioReview').querySelector('audio').src=s.url
 }
 rec.start();$('audioReview').textContent='正在录音…';s.timeout=setTimeout(()=>{if(rec.state==='recording')rec.stop()},30000)
 }catch{if(stream)stream.getTracks().forEach(t=>t.stop());notify('麦克风不可用或授权被拒绝，请改用文字。')}
}
window.addEventListener('pagehide',discardVoice)
function trialPanel(){
 const x=S.trial,eligible=Object.keys(S.report).filter(k=>S.report[k].change)
 let panel='<article><h2>两周单变量观察</h2>'
 if(x){
 panel+='<p>'+E(x.subject)+'　基线 '+x.baseline+'/6　·　每日学习上限 '+x.before+' → '+x.after+' 分钟</p><p>到期 '+time(x.until)+'</p><p>后续两周 '+x.scores.map(n=>n===null?'暂无':n+'/6').join('，')+'</p><div class="panel">'+E(x.status)+'</div>'+B('恢复原上限','trial:undo')
 if(S.now>=x.until&&!x.scores.includes(null)&&!x.status.includes('失效'))panel+=' '+B('保留本次调整','trial:keep',true)
 }else if(eligible.length){
 panel+='<p>最近两周没有提升。可只调整每日学习时长，两科共同生效，按所选学科的周测观察。期间其他训练设置锁定，可随时撤销。</p><select id="trialSubject">'+eligible.map(s=>'<option>'+s+'</option>').join('')+'</select>'+I('trialMinutes','新上限（当前 '+S.config.minutes+' 分钟）',Math.max(5,S.config.minutes-5),'number')+B('确认开始观察','trial:start',true)
 }else panel+='<small>连续三次可比周测且最近两周没有提升时，可由家长调整每日学习上限并观察两周。缺周不会自动补零。</small>'
 return panel+S.trialHistory.filter(t=>t.ended).map(t=>'<p>'+time(t.ended)+' · '+t.subject+' · '+(t.decision==='undo'?'已撤销':'已保留')+'</p>').join('')+'</article>'
}
function serverPanel(){
 const h=S.health
 return '<article><div class="row"><h2>服务状态 · '+E(h.release)+'</h2><small>SQLite '+E(h.sqlite)+'</small></div><p>学习事件 '+(h.records.event||0)+'　作答 '+(h.records.paper||0)+'　确认变式 '+(h.records.variant||0)+'</p><p>可用空间 '+h.freeMB+' MB　·　受管日备份 '+h.snapshots+' 份　·　最近 '+E(h.last||'暂无')+'</p><p class="'+(h.missing.length?'red':'green')+'">OCR 字库　'+E(h.languages.join('、')||'未检测到')+(h.missing.length?'　缺少 '+E(h.missing.join('、')):'')+'</p><small>审核模式　'+(S.policy==='agent'?'规则与模型双审':'家长与规则复核')+'　·　'+(h.secure?'已要求安全 Cookie':'未要求安全 Cookie，仅适合回环开发')+'</small></article>'
}

function scoringGuide(x){
 if(!x.scoreVersion)return ''
 let criteria=x.rubric.map(t=>'<li>'+E(t)+'</li>').join('')
 return (criteria?'<div class="panel"><b>评分要求 · 每项都要完成</b><ol>'+criteria+'</ol></div>':'')+
 (x.math?'<label>解题过程 · '+(criteria?'必填':'可选，填写后需逐步核分')+
 A('working','每行一步，算式和文字说明分行写，最多 30 行',x.working)+'</label>':'')
}
function scoreDetails(x,id){
 if(!x.scoreVersion)return ''
 const review=id!==undefined&&x.ok===null
 function row(type,i,text,bad=false){
  if(review)return '<label>'+E(text)+'<select id="'+type+i+'_'+id+'"><option value="">请选择</option>'+
   (bad?'':'<option value="yes">通过</option>')+'<option value="no">未通过</option></select></label>'
  return '<p>'+E(text)+(x.marks?' · '+(x.marks[type][i]?'通过':'未通过'):'')+'</p>'
 }
 let lines=x.lines||[],missing=x.math&&!lines.length
 return (x.objective===false?'<p class="red">最终答案未通过，请补充首错步骤和缺失规则。</p>':x.objective===true?'<p>最终答案匹配</p>':'')+
 lines.map((l,i)=>row('steps',i,'第 '+(i+1)+' 步　'+l.text+'　· '+(l.equal===null?'需判断推理':l.equal?'等式成立，仍需核对题意':'等式不成立'),l.equal===false)).join('')+
 (missing&&x.rubric.length?'<p>未写过程。请补讲并记录诊断，本次过程项不通过。</p>':'')+
 x.rubric.map((t,i)=>row('points',i,t,missing)).join('')+
 (review?tick('confirmed'+id,'已对照原答逐项核实。未通过或使用提示时请填写诊断。'):'')
}
function readMarks(x,id){
 const fields=diagnosis(id)
 if(x.ok!==null||!x.scoreVersion)return {...fields,ok:!!$('ok'+id)&&C('ok'+id)}
 function read(type,rows){
  return rows.map((_,i)=>{
   let v=V(type+i+'_'+id)
   if(!v)throw Error('请完成所有步骤与评分点的核对')
   return v==='yes'
  })
 }
 return {...fields,steps:read('steps',x.lines),points:read('points',x.rubric),confirmed:C('confirmed'+id)}
}

let pendingCourse=null
const courseOps={install:'安装并启用',disable:'停用',enable:'启用',rollback:'回滚'}
function libraryView(){
 const c=S.catalog
 return '<div class="hero"><small>基础课程 '+E(S.packVersion)+' · 目录修订 '+c.revision+'</small><h1>课程包管理</h1><p>已启用 '+Object.keys(c.active).length+' 个扩展包。六年级周测与小升初模拟保留原有范围。</p></div>'+
 '<article><h2>添加课程</h2><p>选择 JSON 文件，或直接填写一个新主题。预览不会改变当前课程。</p><input type="file" id="packFile" accept=".json,application/json"><div class="actions">'+B('校验并预览','pkg:preview',true)+B('下载示例','pkg:example')+'</div>'+
 '<details><summary>填写一个新主题</summary><div class="grid">'+I('pkgCode','包编号 · 小写字母开头，如 g5math')+I('pkgGrade','年级','五年级')+I('pkgTerm','学期','上册')+I('pkgTextbook','教材及版次')+I('pkgUnit','单元')+I('pkgName','主题名称')+I('pkgGoal','学习目标')+'<label>学科<select id="pkgSubject"><option>数学</option><option>英语</option></select></label></div>'+
 '<label>可选先修主题<select id="pkgParent"><option value="">无</option>'+S.nodes.filter(n=>!n.extension).map(n=>'<option value="'+E(n.id)+'">'+E(n.subject+' · '+n.name+' · '+n.id)+'</option>').join('')+'</select></label>'+
 '<div class="grid">'+[0,1].map(i=>'<div class="panel"><b>'+(i?'独立复测':'首次练习')+'</b><select id="pkgType'+i+'"><option value="number">数值</option><option value="word">词语</option><option value="manual">开放题</option></select>'+A('pkgQ'+i,'题干')+A('pkgA'+i,'答案或评分参考')+A('pkgH'+i,'解析')+A('pkgR'+i,'开放题必填，每行一个评分点')+'</div>').join('')+'</div>'+B('预览新主题','pkg:compose',true)+'</details><div id="coursePreview"></div></article>'+
 '<h2>已安装版本</h2>'+(c.releases.slice().reverse().map(d=>{
 let current=c.active[d.code],op=current===d.version?'disable':current>d.version?'rollback':'enable',k=d.code+'@'+d.version
 return '<article><small>'+E(k)+' · '+(op==='disable'?'已启用':'未启用')+'</small><h3>'+E(d.title)+'</h3><p>'+E([d.region,d.grade,d.term,d.textbook].join(' · '))+'</p><p>'+d.count+' 个主题 · '+d.questions+' 道题</p>'+B(courseOps[op]+'此版本','pkg:'+op+','+k)+' '+B('导出此版本','pkg:read,'+k)+'</article>'
 }).join('')||'<p>暂未添加扩展包。基础课程保留在“课程”页。</p>')+
 '<article><h3>最近的版本变更</h3>'+c.history.map(x=>'<p>'+time(x.time)+'　'+E(x.code)+' · '+courseOps[x.op]+'　'+(x.previous||'未启用')+' → '+(x.current||'未启用')+'</p>').join('')+'</article>'
}
function composeCourse(){
 const code=V('pkgCode').trim(),id=code+'-topic',title=V('pkgName'),pre=V('pkgParent')
 const questions=[0,1].map(i=>{
  let q={id:code+'-q'+i,kind:V('pkgType'+i),text:V('pkgQ'+i),answer:V('pkgA'+i),hint:V('pkgH'+i),level:i+1}
  let c=V('pkgR'+i).split(/\n/).map(v=>v.trim()).filter(Boolean)
  if(c.length)q.criteria=c
  return q
 })
 return {format:'eduloop-1',base:S.packVersion,code,version:1,title,stage:'小学',region:'河南省许昌市',grade:V('pkgGrade'),term:V('pkgTerm'),textbook:V('pkgTextbook'),source:'家庭录入',links:pre?{[id]:[pre]}:{},nodes:[{id,name:title,unit:V('pkgUnit'),goal:V('pkgGoal'),subject:V('pkgSubject'),parents:[],questions}]}
}
function previewCourse(doc,r){
 return '<div class="panel"><small>校验通过 · '+E(r.code)+' · '+(r.previous||'未启用')+' → '+r.version+'</small><h2>'+E(r.title)+'</h2><p>'+E([r.region,r.stage,r.grade,r.term,r.textbook,r.source].join(' · '))+'</p><p>共 '+r.count+' 个主题、'+r.questions+' 道题。新增 '+r.changes.filter(x=>x.added).length+' 个主题、'+r.changes.reduce((a,x)=>a+x.extra,0)+' 道题。</p>'+
 doc.nodes.map((n,i)=>'<details><summary>'+E(n.unit+' · '+n.name)+'　+'+r.changes[i].extra+' 题</summary><p>'+E(n.subject+' · '+n.goal)+'</p><p>先修　'+E([...n.parents,...(doc.links?.[n.id]||[])].map(name).join('、')||'无')+'</p>'+n.questions.map(q=>'<div class="panel"><small>'+E(q.id)+' · '+E(q.kind)+' · 难度 '+q.level+'</small><p>'+E(q.text)+'</p><b>参考　'+E(q.answer)+'</b><p>'+E(q.hint)+'</p>'+E((q.criteria||[]).join(' · '))+(q.matching?'<p>'+E(JSON.stringify(q.matching))+'</p>':'')+'</div>').join('')+'</details>').join('')+
 tick('reviewedCourse','已核实教材、题目、答案和先修关系，同意使用预览内容')+B('安装并启用','pkg:install',true)+' '+B('保存预览文件','pkg:save')+'</div>'
}
async function courseAction(arg){
 let [op,k]=arg.split(','),[code,v]=(k||'').split('@'),version=Number(v),revision=S.catalog.revision
 const save=d=>download(new Blob([JSON.stringify(d,null,2)],{type:'application/json'}),d.code+'-v'+d.version+'.json')
 if(op==='example')return save(await api('catalog',{op:'example'}))
 if(op==='read')return save(await api('catalog',{op,code,version}))
 if(op==='save')return save(pendingCourse.document)
 if(['preview','compose'].includes(op)){
  pendingCourse=null;$('coursePreview').innerHTML=''
  let doc
  if(op==='preview'){
   let f=$('packFile').files[0]
   if(!f||f.size>524288)throw Error('请选择不超过 512 KiB 的 JSON 文件')
   try{doc=JSON.parse(await f.text())}catch{throw Error('JSON 格式无效，请检查括号、引号和逗号')}
  }else doc=composeCourse()
  const r=await api('catalog',{op:'preview',revision,document:doc})
  pendingCourse={revision,document:doc,token:r.token}
  $('coursePreview').innerHTML=previewCourse(doc,r)
  $('coursePreview').scrollIntoView({block:'start'})
  return
 }
 if(op==='install'&&(!pendingCourse||!C('reviewedCourse')))throw Error('请先核对预览并勾选确认')
 if(!confirm(courseOps[op]+' '+(k||pendingCourse.document.title)+'？将保留历史作答并重算队列，请重新授权今日任务和周测。'))return
 await api('catalog',{op,code,version,revision,confirm:true,...(op==='install'?pendingCourse:{})})
 pendingCourse=null;scope='全部';difficulty=0;await refresh();notify('课程目录已更新')
}

function mockResult(p){
 if(p.kind!=='模拟')return ''
 if(p.revoked)return '<article>该卷有评分已撤销，整卷成绩失效。</article>'
 if(!p.breakdown)return p.status==='待核分'?'<article>待家长核分，暂不计总分。</article>':''
 let r=p.breakdown
 return '<article><small>小升初模拟 · '+(p.limited?'近期题目重复，仅供复练':'独立统计，不计入周测')+'</small><h2>总分 '+r.correct+' / '+r.total+'</h2><div class="grid">'+
 Object.entries(r.subjects).map(([subject,x])=>'<div class="panel"><h3>'+E(subject)+'　'+x.correct+' / '+x.total+'</h3>'+
 (x.wrong.length?'<p>错题 '+x.wrong.length+' 道 · 点击查看原答与诊断</p>'+x.wrong.map(i=>B('第 '+(i+1)+' 题 · '+p.items[i].name,'pos:'+i)).join(' '):'<p>全部答对</p>')+'</div>').join('')+'</div></article>'
}

function amendPanel(x,p){
 if(!x.marks||p.revoked)return ''
 return '<details><summary>重新核分 · 保留原记录</summary>'+scoreDetails({...x,ok:null,marks:null},'am')+diag('am')+
 I('amReason','本次更正原因')+B('确认更正并重算','amend',true)+'</details>'
}
function weeklyReviewPanel(){
 const r=S.weeklyReview
 if(!r)return ''
 return '<article><small>上周发布核查 · '+E(r.start)+' 起</small><h3>'+r.papers+' 轮 · '+r.tasks+' 项任务</h3><p>'+
 (r.issues.length?r.issues.map(x=>E(x.reason)+' '+B('查看作答','show:'+x.paper)).join('<br>'):r.tasks?'已核对原审核记录和题号。':'上周没有发布记录。')+'</p></article>'
}

async function voiceWav(clip){
 const rate=16000
 const ctx=new OfflineAudioContext(1,1,rate)
 const decoded=await ctx.decodeAudioData(await clip.arrayBuffer())
 const frames=Math.min(rate*30,decoded.length)
 if(!frames||decoded.length>rate*31)throw Error('录音长度异常，请重新录制')
 const bytes=new ArrayBuffer(44+2*frames),v=new DataView(bytes)
 const tag=(at,s)=>[...s].forEach((c,i)=>v.setUint8(at+i,c.charCodeAt(0)))
 tag(0,'RIFF');v.setUint32(4,bytes.byteLength-8,true);tag(8,'WAVEfmt ')
 v.setUint32(16,16,true);v.setUint16(20,1,true);v.setUint16(22,1,true)
 v.setUint32(24,rate,true);v.setUint32(28,rate*2,true);v.setUint16(32,2,true)
 v.setUint16(34,16,true);tag(36,'data');v.setUint32(40,frames*2,true)
 const channels=Array.from({length:decoded.numberOfChannels},(_,i)=>decoded.getChannelData(i))
 for(let i=0;i<frames;i++){
   const sample=channels.reduce((total,ch)=>total+ch[i],0)/channels.length
   v.setInt16(44+2*i,Math.round(Math.max(-1,Math.min(1,sample))*32767),true)
 }
 return new Blob([bytes],{type:'audio/wav'})
}
