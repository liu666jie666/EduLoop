// The first 401 is handled by the startup catch. Replacing the form twice loses early input.
const vm=require('node:vm'),fs=require('node:fs'),assert=require('node:assert/strict')
let forms=0, app={set innerHTML(html){if(html.includes('id="login"')) forms++}}
const ctx={
 document:{getElementById:id=>id==='app'?app:{},addEventListener(){}},
 window:{addEventListener(){}},setInterval(){},setTimeout,clearTimeout,AbortController,
 fetch:async()=>({ok:false,status:401,json:async()=>({detail:'请重新登录'})})
}
;(async()=>{
 await vm.runInNewContext(fs.readFileSync('static/app.js','utf8'),ctx)
 assert.equal(forms,1,'initial sign-in rendered twice')
 await vm.runInNewContext('S={role:"student"};api("state").catch(()=>{})',ctx)
 assert.equal(forms,2,'expired session must return to login')
 let tries=0,retry
 const boot={...ctx,setTimeout(fn,ms){if(ms===2000)retry=fn},
  fetch:async url=>{assert.equal(url,'/api/state');tries++
   if(tries===1)throw new TypeError('network')
   return {ok:true,status:200,json:async()=>({nodes:[],role:'student'})}
  }}
 await vm.runInNewContext(fs.readFileSync('static/app.js','utf8'),boot)
 assert.equal(forms,2,'network failure must not show login')
 assert.equal(typeof retry,'function')
 vm.runInNewContext('render=()=>{}',boot)
 await Promise.all([retry(),retry()])
 assert.equal(tries,2)
 assert.equal(vm.runInNewContext('S.role',boot),'student')
 assert.equal(forms,2)
 console.log('Initial sign-in and session expiration passed')
})().catch(e=>{console.error(e);process.exitCode=1})
