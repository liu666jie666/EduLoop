const vm=require('vm'),fs=require('fs'),assert=require('assert')
let asked=0,msg='',sent=0
const ctx={window:{MediaRecorder:{},addEventListener(){}},navigator:{mediaDevices:{getUserMedia:async()=>{asked++;throw Error('denied')}}},S:{voice:false},notify:s=>msg=s,api:()=>sent++,$:()=>null}
vm.createContext(ctx)
vm.runInContext(fs.readFileSync('static/tools.js','utf8'),ctx)
assert(ctx.oralPanel().includes('文字'))
ctx.voiceAction('record').then(()=>{assert(asked===1&&sent===0&&msg.includes('文字'));console.log('Microphone denial fallback OK')})
