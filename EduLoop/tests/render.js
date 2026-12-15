const fs=require('fs'),vm=require('vm'),assert=require('assert')
const ctx={window:{addEventListener(){}},console,assert,setInterval(){},data:JSON.parse(fs.readFileSync(process.argv[2],'utf8'))}
const widgets={}
ctx.document={getElementById:id=>widgets[id]??={},addEventListener(){}}
const src=fs.readFileSync('static/tools.js','utf8')+'\n'+fs.readFileSync('static/app.js','utf8').split('refresh().catch(e=>{login()')[0]
vm.runInNewContext(src+`
S=data;mapped=Object.fromEntries(S.nodes.map(x=>[x.id,x]))
for(const name of ['学习','课程','复核','图谱','英语','错题','记录','管理','课程包','家庭','收题']){tab=name;render();assert($('app').innerHTML.length>10,name)}
paper=S.reviews[0];tab='答题';render();assert($('app').innerHTML.includes('参考'))
`,ctx)
vm.runInNewContext(`
let sample={scoreVersion:'points-1',math:true,rubric:['单位一致','计算准确'],working:'2×3=6',lines:[{text:'2×3=6',equal:true}],ok:null}
assert(scoringGuide(sample).includes('id="working"'))
assert(scoreDetails(sample,'k').includes('id="steps0_k"'))
for(let id of ['steps0_k','points0_k','points1_k'])$(id).value='yes'
$('confirmedk').checked=true
let grade=readMarks(sample,'k')
assert(grade.points.every(Boolean)&&grade.steps[0]&&grade.confirmed)
$('points0_k').value=''
assert.throws(()=>readMarks(sample,'k'))
sample.lines[0]={text:'<img>',equal:null}
assert(!scoreDetails(sample,'k').includes('<img>'))
`,ctx)
vm.runInNewContext(`
const mock={kind:'模拟',items:[{name:'题目'}],breakdown:{correct:14,total:20,subjects:{数学:{correct:8,total:10,wrong:[0]},英语:{correct:6,total:10,wrong:[]}}}}
assert(mockResult(mock).includes('14 / 20'))
assert(mockResult(mock).includes('pos:0'))
assert(!mockResult({...mock,revoked:true}).includes('14 / 20'))
const doc={nodes:[{name:'<img>',subject:'数学',unit:'单元',goal:'目标',parents:[],questions:[{id:'ab-q',kind:'number',level:1,text:'<script>',answer:'5',hint:'说明'}]}]}
let html=previewCourse(doc,{changes:[{added:true,extra:1}],title:'检查'})
assert(html.includes('安装并启用')&&!html.includes('<script>')&&!html.includes('<img>'))
`,ctx)
