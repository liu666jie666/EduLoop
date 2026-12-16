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
 console.log('Initial sign-in and session expiration passed')
})().catch(e=>{console.error(e);process.exitCode=1})
