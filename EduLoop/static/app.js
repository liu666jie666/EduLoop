'use strict'
const $=id=>document.getElementById(id),V=id=>$(id).value,C=id=>$(id).checked
const E=x=>String(x??'').replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const B=(text,action,on=false)=>'<button type="button" data-action="'+E(action)+'" class="'+(on?'on':'')+'">'+E(text)+'</button>'
const I=(id,label,value='',type='text')=>'<label>'+E(label)+'<input id="'+id+'" type="'+type+'" value="'+E(value)+'"></label>'
const A=(id,placeholder,value='')=>'<textarea id="'+id+'" maxlength="2000" placeholder="'+E(placeholder)+'">'+E(value)+'</textarea>'
const tick=(id,t,v=false)=>'<label><input type="checkbox" id="'+id+'" '+(v?'checked':'')+'> '+E(t)+'</label>'
const time=t=>t?new Date(t*1000).toLocaleString('zh-CN',{timeZone:'Asia/Shanghai'}):'—'
let lastIdle=Date.now(),warnAt=0,idleSeconds=0,paused=false,writeId='',pendingSubmit=false,retrying=false;
let difficulty=0,scene='yesterday',scope='全部',subject='全部'
let S,tab='学习',busy=false,delta=0,paper,pos=0,saver,saving=Promise.resolve(),dirty=false,photo=[],source='',mapped={},locked=false
const name=k=>mapped[k]?.name||k
const notify=s=>$('msg').textContent=s
function transportError(message,temporary=false){
 return Object.assign(new Error(message),{temporary})
}
async function api(action,b={}){
 const controller=new AbortController(),long=['transcribe','photo','chat','start'].includes(action)
 let cancelled=false
 const timer=setTimeout(()=>controller.abort(),long?30000:18000)
 const stop=long?setTimeout(()=>{
   if($('msg')){$('msg').innerHTML='仍在等待服务器。取消等待后请先刷新查看结果。 '+B('取消等待','cancel')
    $('msg').querySelector('button').onclick=()=>{cancelled=true;controller.abort()}}
 },3500):null
 try{
  const r=await fetch('/api/'+action,{signal:controller.signal,method:'POST',headers:{'Content-Type':'application/json','X-Edu':'1'},body:JSON.stringify(b)})
  if(r.status===401&&S===undefined)throw transportError('请重新登录')
  if(r.status===401){
   login()
   if(action!=='login')throw transportError('登录已过期或被重置，请在当前网址重新登录。')
  }
  if(action==='backup'&&r.ok)return await r.blob()
  let j
  try{j=await r.json()}catch(e){
   if(e.name!=='SyntaxError')throw e
   throw transportError('服务器响应异常（HTTP '+r.status+'），请核对入口与服务状态。',[502,503,504].includes(r.status))
  }
  if(r.status===422&&typeof j.detail==='string')throw transportError(j.detail)
  if(!r.ok)throw transportError((typeof j.detail==='string'?j.detail:'请求失败')+'（HTTP '+r.status+'）',[502,503,504].includes(r.status))
  return j
 }catch(e){
  if(e?.temporary!==undefined)throw e
  if(cancelled)throw transportError('已停止等待。请刷新核对服务器结果，再决定是否重试。')
  if(controller.signal.aborted)throw transportError('请求超时（'+action+'），请核对保存状态。',true)
  throw transportError('连接中断（'+action+'），服务器尚未确认。',true)
 }finally{
  clearTimeout(timer);clearTimeout(stop);if(long&&$('msg')?.querySelector?.('button'))notify('')
 }
}
function login(){
 clearRecovery()
 S=null;paper=null;$('account').innerHTML='';$('nav').innerHTML=''
 $('app').innerHTML='<article id="login"><small>拾阶 · 家庭学习</small><h1>欢迎回来</h1><p>选择身份，继续上一次学习。</p><select id="role"><option value="student">学生</option><option value="parent">家长</option></select>'+I('password','登录口令','','password')+B('进入学习台','login',true)+'</article>'
}
async function refresh(){
 S=await api('state');mapped=Object.fromEntries(S.nodes.map(n=>[n.id,n]));delta=S.now*1000-Date.now()
 if(S.run){paper=S.run;dirty=false;writeId='';pendingSubmit=false;resumeDraft();tab='答题'}else if(tab==='答题'){paper=null;tab='学习'}
 render()
}
function options(id,k=''){return '<select id="'+id+'"><option value="">待确认节点</option>'+S.nodes.map(n=>'<option '+(n.id===k?'selected':'')+' value="'+n.id+'">'+E(n.subject+' · '+n.scope+' · '+n.name)+'</option>').join('')+'</select>'}
function render(){
 const parent=S.role==='parent'
 $('account').innerHTML=(parent?'家长':'学生')+'　'+B('刷新','refresh')+' '+B('退出','logout')
 const tabs=['学习','课程','图谱','英语','错题','记录',...(parent?['考试','复核','收题','家庭','课程包','管理']:[])]
 $('nav').innerHTML=tab==='答题'?'':tabs.map(t=>B(t,'tab:'+t,tab===t)).join('')
 let h=''
 if(tab==='学习'){
 const {usage,config}=S
 h='<div class="hero"><small>'+S.date+'　·　今日已开 '+usage[0]+' 题</small><h1>'+(S.rest?'现在是休息时间':S.tasks.some(x=>x.rank<5)?'先复习，再学新内容':'从一个小问题开始')+'</h1><p>日常上限 '+config.budget+' 题 / '+config.minutes+' 分钟　·　待核实 '+S.pending.length+' 个主题</p></div>'
 if(parent){
 const f=S.family
 h+='<div class="actions">'+B('安排考试','tab:考试',true)+B('训练设置','tab:管理')+'</div>'
 h+='<article><h2>家庭提醒</h2><p>'+(f.recorded?'已记睡眠与学习块':'别忘记今天的睡眠与学习块')+'　·　'+(f.planned?'明日计划已确认':'今晚确认明天的第一步')+'　·　'+(f.weekly?'本周有已完成的周测':'本周尚无已完成的周测')+'</p>'+B('家庭记录','tab:家庭')+' '+B('待核分 '+S.reviews.length,'tab:复核')+'</article>'
 }
 if(!parent&&S.policy==='human'&&!S.authorized)h+='<p class="panel">请家长登录复核页确认当前队列。学习状态变化后需重新核对。</p>'
 if(config.exam&&config.exam<=S.now)h+='<p class="panel">考试日期已过，请家长更新目标。</p>'
 if(!config.accepted)h+='<p class="panel">目前为试练。家长未确认课程映射，不生成绿色证据。</p>'
 if(!S.rest){
 h+=tick('closed','我会闭卷独立作答，不查资料')
 if(S.practiceStop)h+='<p class="panel">'+E(S.practiceStop)+'</p>'
 else{h+='<h2>今日队列</h2><div class="grid">'+S.tasks.filter(x=>x.rank<5).map(t=>'<article><small>'+(t.variant?'错因变式':['先修补练','错题重做','基础诊断','到期复测','保持检查'][t.rank])+'</small><h3>'+E(name(t.node))+'</h3>'+B('开始'+t.mode,'start:'+t.node,true)+'</article>').join('')+'</div>'
 if(!S.tasks.some(t=>t.rank<5))h+='<p>目前没有到期任务，可选择新主题或结束。</p>'
 h+='<article><div class="row"><h2>自主选题</h2>'+B('按册次与科目查看','tab:课程')+'</div><small>六下未核主题只能练习，不生成绿色证据。</small><select id="pick">'+S.tasks.map(t=>'<option value="'+t.node+'">'+E(mapped[t.node].subject+' · '+mapped[t.node].scope+' · '+name(t.node))+'</option>').join('')+'</select>'+B('开始一题','pick',true)+'</article>'
 }
 h+=examCards(false)
 if(parent&&!usage[0])h+='<article><h2>小升初模拟 · 20 题</h2><p>家长确认后开始，30 分钟，替代当日普通练习。试卷与专项共用题库。</p>'+B('确认开始 A 卷','mock:A')+' '+B('确认开始 B 卷','mock:B')+'</article>'
 }}
 if(tab==='课程')h=courseView()
 if(tab==='图谱')h='<h2>学习证据</h2><p>灰 · 未评估　红 · 需补练　黄 · 待验证　绿 · 已通过延迟验证</p><article>'+S.nodes.map(n=>'<details><summary><b class="'+({红:'red',黄:'gold',绿:'green'}[n.color]||'')+'">'+n.color+'</b>　'+E(n.name)+'　<small>'+E(n.scope)+(n.suspect?' · 疑似薄弱':'')+(n.blocks.length?' · 受阻':'')+'</small></summary><p>直接前置　'+E(n.parents.map(name).join('、')||'无')+'</p><p>最近学习　'+time(n.anchor)+'<br>下次到期　'+time(n.due)+'<br>连续错误　'+n.streak+'</p>'+n.blocks.map(path=>'<p>需先修复　'+E(path.slice().reverse().map(name).join(' → '))+'</p>').join('')+(n.proof?'<pre>'+E(JSON.stringify(n.proof,null,2))+'</pre>':'')+'</details>').join('')+'</article>'
 if(tab==='错题')h=diagnosticView()+'<h2>仍需练习 · '+S.wrong.length+'</h2>'+S.wrong.map(w=>'<article><small>'+E(name(w.node))+'</small><p>'+E(w.text)+'</p><div class="panel">'+E(w.diagnosis)+'</div>按到期队列重做</article>').join('')
 if(tab==='英语'){
 let c=S.chats[scene],t=c.turns||[],scenario=S.scenes[scene]
 h='<article><small>英语情境 · 两轮回答后闭卷总结</small><select id="scenario">'+Object.entries(S.scenes).map(([id,v])=>'<option value="'+id+'" '+(id===scene?'selected':'')+'>'+E(v[0])+(S.chats[id].rewrite?' ✓':'')+'</option>').join('')+'</select><h2>'+E(scenario[0])+'</h2>'
 if(t.length<2)h+='<p>'+E(scenario[1])+'</p>'+(t.length?'<p class="panel">'+E(t[0])+'</p><p>'+E(c.question||scenario[2])+'</p>':'')
 else if(!c.summary)h+='<p>不回看对话，用自己的话写下刚才说了什么、用了哪些表达、还缺什么。</p>'
 else h+='<small>'+(c.model?'模型反馈':'本地关键词检查，仅作提示')+'</small><p>两次回答　'+E(t.join(' / '))+'</p><p>你的总结原稿</p><div class="panel">'+E(c.summary)+'</div><p>'+E(c.feedback)+'</p><p>'+E(c.rewrite)+'</p>'
 h+=(t.length<2||c.summary?oralPanel():'')+A('text','写下自己的回答')+B(t.length<2?'发送':!c.summary?'提交我的总结':'保存改写','chat',true)+'</article>'
 }
 if(tab==='记录'){
 h=qualityPanel()+'<h2>周测趋势</h2>'+Object.entries(S.report).map(([s,r])=>'<article><b>'+s+'</b><p>'+E(r.scores.map(x=>x.day+'　'+x.correct+'/6').join(' · ')||'暂无可比样本')+'</p>'+(r.delta!==null?'<p>相对首次有效周测　'+r.delta+' 个百分点'+(r.rising?' · 连续两周上升':'')+'</p>':'')+(r.change?'连续两周无提升，建议只调整一个变量并观察两周。':'')+'</article>').join('')
 h+='<h2>作答记录 · '+S.history.length+' / '+S.historyTotal+'</h2>'+S.history.map(p=>'<article class="row"><div>'+E(p.kind)+'　'+(p.revoked?'已更正，成绩失效':p.status==='已完成'?p.correct+'/'+p.count:p.status)+'<br><small>'+time(p.start)+'</small></div>'+B('查看','show:'+p.id)+'</article>').join('')+(S.history.length<S.historyTotal?B('加载更早的作答','older'):'')}
 if(tab==='答题')h=work()
 if(tab==='复核')h=weeklyReviewPanel()+variantPanel()+'<article><h2>今日候选队列</h2><p>验收必须闭卷独立作答，满 24 小时且跨日，前置无红。审核模式　'+(S.policy==='agent'?'独立模型与规则双审':'家长与规则复核')+'</p><details><summary>展开 '+S.proposals.length+' 项，核对目标和题目</summary>'+S.proposals.map(t=>'<p><b>'+E(name(t.node))+' / '+t.mode+'</b>　'+E(t.text)+'</p>').join('')+'</details>'+(S.policy==='human'?S.authorized?'已确认本版队列':B('已核对，允许学生开题','authorize',true):'每次开题自动送审')+'</article><h2>待核分 · '+S.reviews.length+'</h2>'+S.reviews.map(gradeForm).join('')+'<h2>发布检查</h2>'+S.audits.map(a=>'<details><summary>'+time(a.time)+' · 第 '+a.round+' 轮 · '+a.result+'</summary><pre>'+E(JSON.stringify(a,null,2))+'</pre></details>').join('')
 if(tab==='收题')h=inbox()
 if(parent&&tab==='考试')h=examCards(true)
 if(tab==='家庭')h='<article><div class="row"><h2>周测授权与预约</h2>'+B('安排考试','tab:考试',true)+'</div></article>'+family()+trialPanel()
 if(parent&&tab==='课程包')h=libraryView()
 if(tab==='管理')h=settings()+serverPanel()
 $('app').innerHTML=h
}
function work(){
 let p=paper,i=pos=Math.min(pos,p.items.length-1),x=p.items[i],live=p.status==='作答中'
 if(live&&paused)return '<article><h2>暂停思考</h2><p>可以休息一下，或记录卡点再查看提示。暂停不延长本次作答截止时间。</p><b id="clock"></b><div class="actions">'+B('继续独立尝试','pause',true)+B('查看提示并补练','hint')+B('交卷','submit')+'</div></article>'
 return mockResult(p)+'<article><div class="row"><b>'+p.kind+(p.form?' '+p.form+' 卷':'')+' · '+(i+1)+' / '+p.items.length+'</b><b id="clock"></b></div>'+(p.interruption?'<p class="red">'+E(p.interruption)+'</p>':'')+(p.limited?'<p>近期做过本卷部分题目，仅供练习。</p>':'')+(x.edition?'<small>'+E(x.name+' · '+x.edition)+'</small>':'')+'<h2>'+E(x.text)+'</h2>'+
 (live?scoringGuide(x)+'<small>'+(x.type==='number'?'只填数字或分数，按题意带 %，不填单位。':'按题意作答。')+'</small>'+A('answer','写下答案',x.answer)+'<small id="draft">'+(dirty?'本机草稿，尚未提交':'')+'</small>'+(p.kind==='专项'?B('需要提示','hint')+' '+B('暂停思考','pause'):''):
 '<p>原答　'+E(x.answer||'未答')+'</p><div class="panel">参考　'+E(x.key)+'</div><p>'+E(x.void?'记录已撤销':x.ok===null?'待家长评分':x.ok?'回答正确':'需补练')+'</p><p>'+E(x.diagnosis)+'</p>'+scoreDetails(x)+
 (S.role==='parent'&&x.event&&!x.void?amendPanel(x,p)+I('why','撤销原因')+B('撤销并重算','revoke:'+x.event):''))+
 (x.hintText?'<div class="panel">'+E(x.hintText)+'</div>':'')+(live?'<details><summary>断网与草稿</summary><p>断网后答案暂存在本机。恢复网络后自动重试。若发生版本冲突，请先导出，再刷新对照。</p>'+B('导出本机草稿','saveLocal')+'</details>':'')+'<div class="actions submitBar">'+(i?B('上一题','pos:'+(i-1)):'')+(i+1<p.items.length?B('下一题','pos:'+(i+1),true):'')+(live?B('交卷','submit',true):B('返回','back',true))+'</div><div class="actions">'+p.items.map((a,j)=>B((j+1)+(a.answer?' ·':''),'pos:'+j,i===j)).join('')+'</div></article>'
}
function diag(id){return I('step'+id,'首个出错步骤')+I('rule'+id,'缺失的知识或规则')}
function gradeForm(p){
 return '<article><h3>'+p.kind+' · '+time(p.start)+'</h3>'+p.items.filter(x=>x.ok!==true||x.hint).map(x=>{let k=p.id+x.node;return '<div class="panel"><b>'+E(x.text)+'</b><p>原答　'+E(x.answer||'未答')+'</p><p>参考　'+E(x.key)+'</p>'+(x.scoreVersion?scoreDetails(x,k):x.ok===null?tick('ok'+k,'根据评分点确认答对（答对免填诊断）'):'')+diag(k)+'</div>'}).join('')+(p.kind==='周测'?tick('verify'+p.id,'确认本次闭卷、限时、无提示且可比'):'')+B('确认核分','grade:'+p.id,true)+'</article>'
}
function inbox(){
 return capturePanel()+'<article><h2>单题手录</h2>'+I('source','来源编号（同张图片共用）',source||String(Date.now()))+I('part','题号','1')+A('question','题干，可粘贴或手录')+A('original','孩子的原答')+A('originalWork','原始解题步骤，可稍后补充')+options('node')+B('加入待复核','inbox',true)+'</article>'+S.inbox.map(x=>'<article><small>'+x.status+'</small>'+(x.status==='待复核'?A('q'+x.id,'题干',x.text)+A('a'+x.id,'原答',x.answer)+A('w'+x.id,'原始解题步骤',x.working)+I('k'+x.id,'已核实的参考答案')+options('n'+x.id,x.node)+diag(x.id)+B('确认错题','confirm:'+x.id,true)+' '+B('排除','discard:'+x.id):'<p>'+E(x.text)+'</p><p>'+E(x.working)+'</p>'+E(x.diagnosis))+'</article>').join('')
}
function family(){
 let r=S.days.find(x=>x.day===S.date)||{}
 let f=S.family
 return '<article><h2>本周记录</h2><p>睡眠 '+f.current.sleep+'/7　确认计划 '+f.current.plans+'/7　实际执行 '+f.current.done+'/7　学习块 '+f.current.blocks+'</p><p>1–3 天重做正确率　'+(f.total?f.correct+'/'+f.total:'暂无样本')+'　待重做 '+f.remaining+'　超期 '+f.overdue+'</p>'+(f.alerts.length?'有记录连续两周为零，请检查家庭执行负担。':'')+'</article><article><h2>今日家庭记录</h2>'+I('wake','起床时间',r.wake,'time')+I('sleep','睡眠小时数',r.sleep,'number')+I('fatigue','疲劳度 1–5',r.fatigue,'number')+I('blocks','完成学习块数',r.blocks,'number')+I('plan','明天的第一步',r.plan||'明天 19:00，我在书桌前先独立完成一道复习题。')+tick('confirmed','已确认明日计划',r.confirmed)+tick('executed','今天执行了昨日计划',r.executed)+B('保存家庭记录','daily',true)+'</article>'+S.days.map(x=>'<article>'+x.day+'　睡眠 '+x.sleep+' 小时 · 疲劳 '+x.fatigue+' · 完成 '+x.blocks+' 块<p>'+E(x.plan)+'</p>'+(x.confirmed?'已确认':'草稿')+' · '+(x.executed?'已执行昨日计划':'未记录执行')+'</article>').join('')
}
function examCards(manage){
 const parent=S.role==='parent',pending=S.policy==='human'&&!S.authorized
 let h='<article><div class="row"><h2>每周综合测验</h2><small>'+E(S.date)+' · 每科 6 题 / 10 分钟</small></div>'
 h+='<p>当天先考，可分两科。专项、模拟和起点测验请另选一天。</p>'
 if(manage){
  h+='<div class="actions">'+B('核对队列','tab:复核')+B('查看作答','tab:记录')+B('训练设置','tab:管理')+'</div>'
  if(pending)h+='<p class="panel">学生开考前，请在复核页核对今日候选队列。</p>'
  if(!S.config.accepted)h+='<p class="panel">当前为试练。请先在训练设置中核对课程映射，才能记录正式趋势。</p>'
  h+=tick('closed','我会监督学生闭卷独立作答（开卷前勾选）')
 }
 h+='<div class="grid">'
 for(const [sub,x] of Object.entries(S.exams)){
  const reason=x.reason||(!x.approved?'等待家长授权':!parent&&pending?'等待家长复核队列':'')
  h+='<article><div class="row"><h3>'+sub+'周测</h3><small>'+(x.approved?'今日已授权':'今日未授权')+'</small></div><p class="panel">'+E(reason||'可以开考，先勾选闭卷声明')+'</p>'
  if(x.scheduled)h+='<p>下次预约　'+E(x.scheduled)+'</p>'
  if(manage){
   h+='<p>可复测主题　本周 '+x.fresh+' / 需 3　往周 '+x.old+' / 需 3</p><small>基础 '+x.levels[0]+'　应用 '+x.levels[1]+'　迁移 '+x.levels[2]+'　各需 2 题</small>'
   h+='<div class="actions">'+B(x.approved?'撤销今日授权':'授权今天'+sub+'周测','approve:'+sub,!x.approved)+'</div>'
   h+='<details><summary>'+(x.scheduled?'修改或取消预约':'预约其他日期')+'</summary><p>未来 28 天内任选一天，当天自动授权。仍需核对队列并满足组卷条件。</p>'+I('when'+sub,'考试日期',x.scheduled,'date')+B('保存预约','reserve:'+sub)+(x.scheduled?B('取消预约','unschedule:'+sub):'')+'</details>'
  }
  if(!reason)h+=B('开始'+sub+'周测','week:'+sub,true)
  h+='</article>'
 }
 h+='</div></article>'
 if(manage){
  h+='<article><h2>起点测验</h2><p>没有跨周记录也能测。每科 6 题，10 分钟，家长勾选闭卷后开卷。占用当天训练，结果只进作答记录，不计周测趋势。</p>'
  for(const [sub,x] of Object.entries(S.exams))h+=x.baselineReason?'<p>'+sub+' · '+E(x.baselineReason)+'</p>':B('开始'+sub+'起点测验','baseline:'+sub)+' '
  h+='</article>'
 }
 return h
}
function settings(){
 let c=S.config
 let h='<article><div class="row"><h2>训练与休息</h2>'+B('周测与预约','tab:考试')+'</div>'
 h+='<div class="grid">'+[['budget','每天最多几题'],['minutes','每天最多几分钟'],['wake','开始时间（整点，5–12）'],['bed','停止时间（整点，18–23）']].map(([k,t])=>I(k,t,c[k],'number')).join('')+'</div>'
 h+='<label>每周半天休息<select id="rest">'+[...'一二三四五六日'].map((x,i)=>'<option value="'+i+'" '+(i===c.rest?'selected':'')+'>周'+x+' 12 点起休息</option>').join('')+'</select></label>'
 h+=tick('rotation','随机轮换训练题',c.rotation!==false)+'<small>当前题库 '+S.bankSize+' 题。优先未做题，尽量避开近 7 天的题。错题先重做原题。关闭后按原题库顺序练习。</small>'
 h+='<details><summary>考前安排与前置知识</summary>'+I('depth','前置检查层数（1 或 2）',c.depth,'number')+I('studyStart','考前可用开始小时',c.studyStart??c.wake,'number')+I('exam','考试日期（北京时间上午 9 点）',c.exam?new Date((c.exam+28800)*1000).toISOString().slice(0,10):'','date')+I('changeReason','改期或调整时段的原因（选填）')+'<details><summary>最近的安排变更</summary>'+(S.scheduleHistory||[]).map(r=>'<p>'+time(r.time)+'　'+E(r.reason)+'　'+time(r.before.exam)+' → '+time(r.after.exam)+'</p>').join('')+'</details>'+'</details>'+tick('accepted','家长已核对并接受当前试点节点、题目及前置映射，允许后续验证生成证据',c.accepted)+B('保存设置','config',true)+'</article>'
 return h+'<article><h2>模型授权</h2><p>默认关闭。外部服务可能产生费用并留存输入，请先核对服务商的计费和保留条款。关闭后停止后续调用。</p>'+Object.entries(S.permissions).map(([k,p])=>'<div class="panel">'+(k==='VOICE'?'语音 · 确认上传的英文录音，最长 30 秒':k==='REVIEW'?'审核 · 节点、计划、去标识的证据与时间':'英语 · 学生英文原答及总结，请勿写个人身份信息')+'<p>'+E(p.host||'尚未配置')+'　'+E(p.model)+'<br>费用　'+E(p.cost||'尚未登记')+'<br>保留说明　'+E(p.retention||'尚未登记')+'</p>'+(p.configured?B(p.on?'撤销授权':'授权此服务','allow:'+k):'')+'</div>').join('')+'</article><article><h2>备份和数据</h2>'+B('加密备份','backup')+' '+B('导出证据','trace')+'<p>恢复会替换全部学习记录并退出所有会话。请先备份。</p><input type="file" id="restore">'+B('只校验备份','check_backup')+' '+B('恢复同密钥备份','restore')+'<p>旧版 JSON 仅归档，不计入掌握。已归档 '+(S.legacy.rounds||0)+' 轮。</p><input id="legacy" type="file" accept=".json">'+B('归档旧记录','legacy')+'<hr>'+B('删除全部记录','delete')+'</article>'
}
function clearDrafts(){try{for(const key of Object.keys(localStorage))if(key.startsWith('draft-')||key.startsWith('idle-'))localStorage.removeItem(key)}catch{}}
function resumeDraft(){
 try{idleSeconds=Number(sessionStorage.getItem('idle-'+paper.id))||0}catch{idleSeconds=0}
 paused=false;warnAt=0;lastIdle=Date.now()
 try{let v=JSON.parse(localStorage.getItem('draft-'+paper.id))
 if(v&&v.rev!==paper.revision&&(!v.writeId||v.writeId!==paper.writeId)){
   notify('其他设备已保存不同版本，暂不覆盖。可先导出本机草稿。');return
 }
 if(v&&v.a.length===paper.items.length){
 writeId=v.writeId||'';pendingSubmit=!!v.pendingSubmit;if(pendingSubmit)setTimeout(reconnect,800);paper.items.forEach((x,i)=>{x.answer=v.a[i];if(x.math&&v.w)x.working=v.w[i]});dirty=true;planSave()}}catch{}
}
let recoveryTimer,recoveryAttempt=0,recoveryPending=false
function clearRecovery(){
 clearTimeout(recoveryTimer);recoveryAttempt=0;recoveryPending=false
}
function scheduleRecovery(p){
 if(!p||paper!==p||p.status!=='作答中')return
 clearTimeout(recoveryTimer);recoveryPending=true
 if(recoveryAttempt>=5)return
 const wait=[2000,4000,8000,15000,30000][recoveryAttempt++]
 recoveryTimer=setTimeout(()=>{
  if(p===paper&&recoveryPending&&!document.hidden&&navigator.onLine){
   if(busy)scheduleRecovery(p)
   else reconnect()
  }
 },wait)
}
function planSave(){
 clearTimeout(saver)
 saver=setTimeout(()=>flush().catch(e=>notify('草稿未同步，'+e.message)),600)
}
function flush(){
 saving=saving.catch(()=>{}).then(async()=>{
 if(!dirty||!paper||paper.status!=='作答中')return
 const p=paper;dirty=false;const id=writeId||(writeId=uniqueWrite())
 try{
 let j=await api('draft',{id:p.id,writeId:id,revision:p.revision,answers:p.items.map(x=>x.answer),workings:p.items.map(x=>x.working||'')})
 if(p!==paper)return
 p.revision=j.revision
 clearRecovery()
 try{if(!dirty&&!pendingSubmit)localStorage.removeItem('draft-'+p.id);else stash()}catch{}
 if($('draft'))$('draft').textContent=dirty?'正在保存':'已保存　'
 }catch(e){
  if(p===paper){dirty=true;if(e.temporary)scheduleRecovery(p);else clearRecovery()}
  throw e
 }
 })
 return saving
}
function uniqueWrite(){return Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-')}
function stash(){localStorage.setItem('draft-'+paper.id,JSON.stringify({writeId,pendingSubmit,rev:paper.revision,a:paper.items.map(x=>x.answer),w:paper.items.map(x=>x.working||'')}))}
function readFile(f){return new Promise((ok,fail)=>{let r=new FileReader();r.onload=()=>ok(r.result.split(',')[1]);r.onerror=fail;r.readAsDataURL(f)})}
function download(blob,file){let a=document.createElement('a');a.href=URL.createObjectURL(blob);a.download=file;a.click();setTimeout(()=>URL.revokeObjectURL(a.href),2000)}
function diagnosis(id){return {step:V('step'+id),rule:V('rule'+id)}}
document.addEventListener('input',e=>{
 if(['answer','working'].includes(e.target.id)){
 clearRecovery();idleSeconds=0;lastIdle=Date.now();warnAt=0;writeId=uniqueWrite();pendingSubmit=false
 paper.items[pos][e.target.id]=e.target.value;dirty=true
 try{stash();$('draft').textContent='本机草稿 · 等待同步　'}catch{$('draft').textContent='本机无法保存　'}
 planSave()
 }
})
document.addEventListener('change',e=>{if(e.target.id==='scenario'){discardVoice();scene=V('scenario');return render()}if(e.target.id==='photo'&&e.target.files.length){$('edit').hidden=true;$('lines').innerHTML='';sheet=null;loadPage(e.target.files[0]).catch(err=>notify(err.message))}})
async function act(cmd,k){
 if(cmd==='pkg')return courseAction(k)
 if(['tab','refresh','logout','login'].includes(cmd))pendingCourse=null
 if(['login','logout','tab','refresh','chat'].includes(cmd))discardVoice()
 if(['login','logout','tab','refresh'].includes(cmd)){sheet=null;rawCanvas=null;photo=[];source=''}
 if(cmd==='login'){await api('login',{role:V('role'),password:V('password')});tab='学习';return refresh()}
 if(cmd==='logout'){if(dirty||paper?.status==='作答中')await flush();await api('logout');clearDrafts();location.reload();return}
 if(cmd==='refresh'){if(dirty&&!confirm('草稿尚未同步，确定刷新？'))return;dirty=false;return refresh()}
 if(cmd==='book'||cmd==='unbind'){
 const active=cmd==='book'
 if(!active&&!confirm('取消后，依赖这次确认的证据将失效。确认继续？'))return
 await api('book',{node:k,version:S.packVersion,previous:S.book[k]?.uid||'',active,edition:V('edition'+k),unit:V('unit'+k),page:V('page'+k)})
 return refresh()
 }
 if(cmd==='difficulty'){difficulty=+k;return render()}
 if(cmd==='scope'){scope=k;difficulty=0;return render()}
 if(cmd==='subject'){subject=k;return render()}
 if(cmd==='tab'){if(k==='考试'){await refresh();if(paper?.status==='作答中')return}tab=k;return render()}
 if(cmd==='pos'){pos=+k;return render()}
 if(cmd==='older'){
  let more=await api('history',{offset:S.history.length})
  if(more.total!==S.historyTotal)return refresh()
  S.history.push(...more.items);return render()
 }
 if(cmd==='show'){paper=await api('paper',{id:k});tab='答题';pos=0;return render()}
 if(cmd==='saveLocal'){
   const raw=localStorage.getItem('draft-'+paper.id)
   if(!raw)throw Error('当前设备没有待同步草稿')
   return download(new Blob([raw],{type:'application/json'}),'local-draft.json')
 }
 if(cmd==='pause'){paused=!paused;lastIdle=Date.now();if(!paused){idleSeconds=0;warnAt=0}return render()}
 if(cmd==='back'){tab='学习';return refresh()}
 if(['week','mock','start','pick','baseline'].includes(cmd)){
 if(['week','baseline'].includes(cmd)&&!C('closed'))return notify('请先勾选闭卷声明，再开始测验。')
 if(['pick','start','mock'].includes(cmd)&&Object.values(S.exams).some(x=>x.approved||x.scheduled===S.date)&&!S.usage[0]&&!confirm('今天有周测授权。现在开题后，今天将无法周测。仍要继续吗？'))return
 if(cmd==='baseline'&&!confirm('开始'+k+'起点测验？开卷即计时，今天无法再做专项或周测。'))return
 let kind=cmd==='baseline'?'起点测验':cmd==='week'?'周测':cmd==='mock'?'模拟':'专项'
 let node=cmd==='pick'?V('pick'):k
 if(!node)return
 idleSeconds=0;paused=false;dirty=false;pendingSubmit=false;writeId='';lastIdle=Date.now();warnAt=0;paper=await api('start',{kind,node,subject:k,form:k,approved:cmd==='mock'||cmd==='baseline',closed:C('closed')})
 pos=0;tab='答题';return render()
 }
 if(cmd==='submit'||cmd==='hint'){
 if(cmd==='submit'&&!retrying&&paper.end*1000>Date.now()+delta&&!confirm('确认交卷？空白按未答处理，交卷后无法改答。'))return
 if(cmd==='submit'){pendingSubmit=true;try{stash()}catch{}}
 if(cmd==='hint'&&!confirm('查看提示后，本次不能通过掌握验证。'))return
 for(let field of ['answer','working'])if($(field))$(field).disabled=true
 try{
 if(paper.end*1000>Date.now()+delta){await flush();if(dirty)await flush()}
 let p=await api(cmd,{id:paper.id,revision:paper.revision,answers:paper.items.map(x=>x.answer),workings:paper.items.map(x=>x.working||'')})
 clearRecovery();dirty=false;pendingSubmit=false;paused=false;idleSeconds=0;paper=p;try{localStorage.removeItem('draft-'+p.id);sessionStorage.removeItem('idle-'+p.id)}catch{}
 render()
 if(p.status==='待核分')notify('已交卷，请家长核分或补充错因诊断。')
 }catch(e){
  if(cmd==='submit'&&pendingSubmit&&e.temporary&&!recoveryPending)scheduleRecovery(paper)
  throw e
 }finally{for(let field of ['answer','working'])if($(field))$(field).disabled=false}
 return
 }
 if(cmd==='authorize')await api('authorize',{signature:S.signature,confirm:true})
 if(cmd==='allow'&&!S.permissions[k].on&&!confirm('请核实接收方、数据用途、费用及保留说明。确认授权后才允许后续发送。'))return
 if(cmd==='allow')await api('permission',{role:k,on:!S.permissions[k].on})
 if(cmd==='grade'){
 let p=S.reviews.find(x=>x.id===k),marks={}
 for(let x of p.items){let id=k+x.node;if($('step'+id))marks[x.node]=readMarks(x,id)}
 await api('grade',{id:k,marks,confirmed:!!$('verify'+k)&&C('verify'+k)})
 }
 if(cmd==='amend'){
  const x=paper.items[pos]
  if(!confirm('将保留原核分记录，并重算后续证据与成绩。确认更正？'))return
  paper=await api('amend',{event:x.event,id:paper.id,mark:readMarks({...x,ok:null},'am'),reason:V('amReason')})
  render();notify('已保存更正。返回记录页后可查看重算结果。');return
 }
 if(cmd==='revoke'){await api('revoke',{event:k,reason:V('why')});tab='记录'}
 if(['approve','reserve','unschedule'].includes(cmd)){
  let b={subject:k}
  if(cmd==='approve')b.on=!S.exams[k].approved
  else{
   b.schedule=cmd==='reserve'?V('when'+k):''
   if(cmd==='reserve'&&!b.schedule)return notify('请选择预约日期。')
  }
  await api('approve_week',b)
  await refresh()
  return notify(k+' · '+(cmd==='approve'?(b.on?'今日已授权':'已撤销今日授权'):b.schedule?'已预约 '+b.schedule:'已取消预约'))
 }
 if(cmd==='trial'){
    if(k==='start')await api('trial',{op:k,minutes:+V('trialMinutes'),subject:V('trialSubject')})
    else await api('trial',{op:k,id:S.trial.id})
 }
 if(cmd==='daily'){
 for(let n of ['sleep','blocks','fatigue'])if(!V(n))throw Error('请填写当日数据，缺失不能当作 0')
 await api('daily',{sleep:+V('sleep'),blocks:+V('blocks'),wake:V('wake'),fatigue:+V('fatigue'),plan:V('plan'),confirmed:C('confirmed'),executed:C('executed')})
 }
 if(cmd==='config'){
 if(+V('studyStart')<+V('wake'))$('studyStart').value=V('wake')
 let b={rotation:C('rotation'),accepted:C('accepted'),exam:V('exam')?Date.parse(V('exam')+'T09:00:00+08:00')/1000:0}
 b.reason=V('changeReason');for(let n of ['studyStart','budget','minutes','bed','wake','rest','depth'])b[n]=+V(n)
 await api('config',b)
 }
 if(cmd==='chat')await api('chat',{scene,version:S.chats[scene].version||0,text:V('text')})
 if(['mask','crop','resetImg','rotate','locate','ocr','batch'].includes(cmd))return scanAction(cmd,k)
 if(['record','stopVoice','transcribe','discardVoice'].includes(cmd))return voiceAction(cmd)
 if(cmd==='variant')await api('variant',{id:k,verified:true})
 if(cmd==='inbox'){
 await api('inbox',{source:V('source'),part:V('part'),text:V('question'),answer:V('original'),working:V('originalWork'),node:V('node')})
 $('question').value='';$('original').value='';$('originalWork').value='';$('part').value=String((+V('part')||1)+1)
 notify('已入箱。可继续拆题，全部完成后刷新查看。');return
 }
 if(cmd==='confirm'||cmd==='discard')await api('confirm',{id:k,discard:cmd==='discard',text:V('q'+k),answer:V('a'+k),working:V('w'+k),key:V('k'+k),node:V('n'+k),...diagnosis(k)})
 if(cmd==='backup')return download(await api('backup'),'edu-'+S.date+'.bin')
 if(cmd==='trace')return download(new Blob([JSON.stringify(await api('trace'),null,2)]),'verification-log.json')
 if(cmd==='legacy')await api('legacy',{archive:JSON.parse(await $('legacy').files[0].text())})
 if(cmd==='check_backup'||cmd==='restore'){
   const file=$('restore').files[0]
   if(!file||file.size>11999000)throw Error('请选择不超过 11,999,000 字节的加密备份。大文件请使用服务器运维工具。')
   const blob=await readFile(file)
   const report=await api('check_backup',{blob})
   const info='副本重放完成。课程 '+report.version+'，有效事件 '+report.events+' 项，绿色 '+report.green+' 项，队列 '+report.tasks+' 项。'
   if(cmd==='check_backup')return notify(info)
   if(prompt(info+'恢复会覆盖现有档案并退出所有设备。请输入“恢复”确认')!=='恢复')return
   await api('restore',{confirm:'恢复',blob})
   clearDrafts();location.reload();return
 }
 if(cmd==='delete'){
 let phrase='删除全部记录'
 if(!confirm('将删除所有学习记录、扩展课程、授权和受管备份。其他设备草稿与外部导出须单独清除。')||prompt('请输入“'+phrase+'”再次确认')!==phrase)return
 await api(cmd,{confirm:phrase})
 for(let key of Object.keys(localStorage))if(key.startsWith('draft-'))localStorage.removeItem(key);location.reload();return
 }
 await refresh();notify('已保存')
}
document.addEventListener('click',async e=>{
 let a=e.target.dataset.action;if(!a||busy)return
 busy=true;notify('')
 try{if(a==='retryStart')await startPage();else await act(...a.split(':'))}catch(err){notify(err.message)}finally{busy=false}
})
setInterval(async()=>{
 if(tab!=='答题'||!paper||paper.status!=='作答中'||!$('clock'))return
 const tickAt=Date.now()
 if(!document.hidden&&!paused&&paper.kind==='专项'&&!paper.items[0].hint){
   idleSeconds+=Math.max(0,Math.min(2,(tickAt-lastIdle)/1000))
   if(Math.floor(idleSeconds)%5===0)try{sessionStorage.setItem('idle-'+paper.id,String(idleSeconds))}catch{}
   if(idleSeconds>=900&&!warnAt){warnAt=1;notify('前台连续思考 15 分钟没有新输入。可以记录卡点或查看提示。')}
   if(idleSeconds>=1200&&!busy){paused=true;render()}
 }
 lastIdle=tickAt
 let n=Math.ceil((paper.end*1000-Date.now()-delta)/1000)
 $('clock').textContent=n>0?Math.floor(n/60)+':'+String(n%60).padStart(2,'0'):'时间到'
 if(n<=0&&!busy&&navigator.onLine&&Date.now()>nextTry){nextTry=Date.now()+15000;busy=true;try{await act('submit')}catch(e){notify(e.message)}finally{busy=false}}
},1000)
let nextTry=0
document.addEventListener('visibilitychange',()=>{lastIdle=Date.now();if(document.hidden&&dirty)flush().catch(()=>{});else if(!document.hidden&&recoveryPending)reconnect()})
async function reconnect(){
 if(!paper||paper.status!=='作答中'||busy||!navigator.onLine||(!dirty&&!pendingSubmit))return
 busy=true;retrying=true
 try{
  if(pendingSubmit)await act('submit')
  else await flush()
  if(!paper||dirty)return
  notify(paper.status==='作答中'?'网络已恢复，草稿已同步':'已确认交卷，请查看作答记录')
 }catch(e){
  notify(e.message)
  if(!e.temporary){clearRecovery();pendingSubmit=false}
  else if(pendingSubmit&&!dirty)scheduleRecovery(paper)
 }finally{busy=false;retrying=false}
}
window.addEventListener('offline',()=>notify('网络已断开。未同步的草稿只保存在本机，尚未确认交卷。'))
window.addEventListener('online',()=>{
 if(S===undefined&&startAttempt)return startPage()
 if($('msg')?.textContent?.startsWith('网络已断开'))notify('网络已连接，正在检查待同步的内容。')
 if(!dirty&&!pendingSubmit){if($('msg')?.textContent?.startsWith('网络已连接'))notify('');return}
 return reconnect()
})
window.addEventListener('pagehide',()=>{if(dirty&&paper)try{stash()}catch{}})


function courseView(){
 let levels=new Map(S.tasks.map(t=>[t.node,t.level]))
 let ns=S.nodes.filter(n=>(!difficulty||levels.get(n.id)===difficulty)&&(scope==='全部'||scope===n.scope)&&(subject==='全部'||subject===n.subject))
 let ready=new Set(S.tasks.map(t=>t.node))
 let h='<div class="hero"><small>'+E(S.packVersion)+' · 课程范围</small><h1>'+ns.length+' 个主题　'+ns.reduce((a,b)=>a+b.questionCount,0)+' 道题</h1><p>已练 '+ns.filter(n=>n.count).length+' 项　·　延迟通过 '+ns.filter(n=>n.color==='绿').length+' 项</p></div>'
 h+='<div class="actions">'+['全部',...new Set(S.nodes.map(n=>n.scope))].map(v=>B(v,'scope:'+v,scope===v)).join('')+'</div><div class="actions">'+['全部','数学','英语'].map(v=>B(v,'subject:'+v,subject===v)).join('')+'</div>'
 h+='<div class="actions">'+['全部难度','基础','应用','迁移'].map((v,i)=>B(v,'difficulty:'+i,difficulty===i)).join('')+'</div><small>选择难度后只显示队列中相应难度的题目，仍需满足休息和审核要求。</small>'
 if(ns.some(n=>n.scope==='六下待核'))h+='<p class="panel">六下按主题核对。家长确认实物教材和相关前置后，后续合格验证才可记绿。全局课程开关仍需开启。</p>'
 h+=tick('closed','我会闭卷独立作答')+'<div class="grid">'
 for(let n of ns){
 let available=ready.has(n.id)&&!S.rest&&!S.practiceStop
 h+='<article><small>'+E(n.subject)+' · '+E(n.scope)+' · '+n.questionCount+' 题</small><h3>'+E(n.name)+'</h3><p>'+E(n.color)+'　已练 '+n.count+' 次</p>'
 if(n.schedule)h+='<p>'+E(n.schedule.reason)+' · '+time(n.schedule.due)+'</p>'
 if(n.extension)h+='<p>'+E(n.textbook+' · '+n.unit)+'</p><small>'+E(n.goal+' · '+n.extension)+'</small>'
 if(n.blocks.length)h+='<p>先修　'+E(n.blocks[0].slice().reverse().map(name).join(' → '))+'</p>'
 else if(!available)h+='<small>'+(S.practiceStop?E(S.practiceStop):S.rest?'休息时间':S.pending.includes(n.id)?'等待复核':n.due?'计划时间 '+time(n.due):'等待前置核分')+'</small>'
 if(n.scope==='六下待核'){
    h+='<p class="panel">'+(n.eligible?'已核对，可参与正式复测':'暂仅练习，需核对本项及相关前置')+'</p>'
    if(S.role==='parent'){
        let rec=S.book[n.id]||{},k=n.id
        h+='<details><summary>'+(rec.uid?'修改教材对应关系':'核对实物教材')+'</summary><p>直接基础　'+E(n.parents.map(name).join('、'))+'</p>'+I('edition'+k,'版次或 ISBN',rec.edition)+I('unit'+k,'教材单元',rec.unit)+I('page'+k,'对应页码',rec.page)+'<small>重新确认会使此前对应关系下的证据失效。</small><div class="actions">'+B('已核对并保存','book:'+k)+(rec.uid?B('撤销核对','unbind:'+k):'')+'</div></details>'
    }
 }
 if(available)h+=B('开始一题 · '+['','基础','应用','迁移'][levels.get(n.id)],'start:'+n.id,true)
 h+='</article>'
 }
 return h+'</div>'
}
function diagnosticView(){
 let out='<h2>错题诊断与修复路径</h2>'
 if(!S.diagnostics.length)return out+'<p>确认错因后，这里会列出优先修复的主题。</p>'
 out+=tick('closed','我会闭卷独立作答')
 for(const d of S.diagnostics){
 const ready=d.targets.filter(k=>!S.rest&&S.tasks.some(t=>t.node===k))
 out+='<article><small>'+time(d.last)+' · '+E(d.kind)+'</small><h3>'+E(name(d.node))+'</h3><p>共 '+d.total+' 次，错误或求助 '+d.miss+' 次</p><p>'+E(d.reason)+'</p>'
 for(let path of d.paths)out+='<div class="panel">'+E(path.map(name).join(' → '))+'</div>'
 if(d.kind!=='延迟已通过')out+=ready.length?ready.map(k=>B('练习 '+name(k),'start:'+k,true)).join(' '):'<small>等待复核、休息结束或到期。'+d.targets.map(k=>E(name(k))+' '+time(mapped[k].due)).join(' / ')+'</small>'
 out+='</article>'
 }
 return out
}
function qualityPanel(){
 const ratio=(n,m)=>m?n+' / '+m+'（'+Math.round(100*n/m)+'%）':'暂无样本'
 return '<h2>本周复核</h2><p>按周一零点的状态确定样本。抽检使用满 7 天的绿色节点，未测不计错。</p><div class="grid">'+Object.entries(S.quality).map(([subject,v])=>'<article><small>'+subject+'</small><h3>前置脱红　'+ratio(v.resolved,v.opening)+'</h3><p>其中转绿 '+v.turnedGreen+'　新变红 '+v.new+'　当前红色 '+v.remaining+'</p><h3>绿色复测　'+ratio(v.passed,v.tested)+'</h3><p>抽取 '+v.sample.length+'　未取得有效结果 '+(v.sample.length-v.tested)+'</p><small>'+E(v.sample.map(name).join('、'))+'</small><p>'+(v.low?'低于 80%，请复核掌握条件。':v.tested<5?'不足 5 项，仅作记录。':'')+'</p></article>').join('')+'</div>'
}
let starting=false,startTimer,startAttempt=0
async function startPage(){
 if(starting||S!==undefined)return
 starting=true
 clearTimeout(startTimer)
 notify('')
 $('app').innerHTML='<article>正在读取学习状态…</article>'
 try{await refresh()}
 catch(e){
  if(S!==undefined){notify('学习页面显示异常，请重新加载页面。');return}
  if(e.message==='请重新登录'){login();return}
  const delay=e.temporary?[2,5,10,20][startAttempt++]:0
  $('app').innerHTML='<article><h2>暂时无法读取学习状态</h2><p>'+E(e.message)+'</p><p>'+(delay?delay+' 秒后自动重试。':'请检查网络后重试。')+'</p>'+B('立即重试','retryStart',true)+'</article>'
  if(delay)startTimer=setTimeout(startPage,delay*1000)
 }finally{starting=false}
}
// Bootstrap
startPage()
