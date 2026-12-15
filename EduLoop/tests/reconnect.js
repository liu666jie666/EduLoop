const vm=require('vm'),fs=require('fs'),assert=require('assert'),crypto=require('crypto').webcrypto
let widgets={},drafts=new Map(),listeners={},timer
let ctx={document:{hidden:false,getElementById:id=>widgets[id]??={},addEventListener:(k,f)=>listeners[k]=f},window:{addEventListener:(k,f)=>listeners[k]=f},crypto,localStorage:{getItem:k=>drafts.get(k),setItem:(k,v)=>drafts.set(k,v),removeItem:k=>drafts.delete(k)},sessionStorage:{setItem(){},getItem(){},removeItem(){}},navigator:{onLine:true},setInterval:f=>timer=f,setTimeout(){},clearTimeout(){},assert,console,confirm:()=>true,listeners,drafts,runTick:()=>timer()}
const src=fs.readFileSync('static/tools.js','utf8')+'\n'+fs.readFileSync('static/app.js','utf8').split('refresh().catch(e=>{login()')[0]
vm.runInNewContext(src+`
;(async()=>{
S={role:'student'}
tab='答题'
let calls=[],sample={id:'a',revision:0,end:Date.now()/1000+5400,kind:'专项',status:'作答中',items:[{answer:'',math:true}]}
paper=JSON.parse(JSON.stringify(sample))
render=()=>{}
api=async(cmd,b)=>{calls.push([cmd,b]);throw Error('offline')}
listeners.input({target:{id:'answer',value:'56'}})
listeners.input({target:{id:'working',value:'7×8=56'}})
await assert.rejects(act('submit'))
assert(JSON.parse(drafts.get('draft-a')).pendingSubmit)
let initial=calls[0][1].writeId
paper=sample;dirty=false;pendingSubmit=false
resumeDraft()
assert.equal(paper.items[0].answer,'56')
assert.equal(paper.items[0].working,'7×8=56')
api=async(cmd,b)=>{calls.push([cmd,b]);return cmd==='draft'?{revision:1}:{...paper,status:'已完成'}}
await listeners.online()
assert.equal(calls[1][1].writeId,initial)
assert.equal(calls[2][0],'submit')
assert.equal(calls[2][1].revision,1)
assert(!drafts.has('draft-a'))
paper=sample;idleSeconds=1199.5;lastIdle=Date.now()-1500
document.hidden=true;runTick();assert(!paused)
document.hidden=false;lastIdle=Date.now()-1500;runTick();assert(paused)
console.log('Offline answer, steps, pending submit, retry and foreground pause passed')
})()`,ctx).catch(e=>{console.error(e);process.exitCode=1})
