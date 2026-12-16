"""Only local synthetic profiles. The application is served on a free loopback port."""
from pathlib import Path
import os,sys,tempfile,secrets,socket,threading,time
from playwright.sync_api import sync_playwright,expect
import uvicorn

def run(home,engine='chromium',width=768,height=1024,mobile=False):
    passwords={r:secrets.token_urlsafe(22) for r in ('student','parent')}
    os.environ.update(EDU_HOME=home,COOKIE_SECURE='0',PUBLIC_ORIGIN='',REVIEW_POLICY='human',
                      PARENT_PASSWORD=passwords['parent'],STUDENT_PASSWORD=passwords['student'])
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'EduLoop'))
    import service
    service.clock=lambda:1797296400
    with socket.socket() as sock:
        sock.bind(('127.0.0.1',0))
        url='http://127.0.0.1:'+str(sock.getsockname()[1])
        server=uvicorn.Server(uvicorn.Config(service.app,access_log=False,log_level='warning'))
        thread=threading.Thread(target=server.run,kwargs={'sockets':[sock]},daemon=True)
        thread.start()
        try:
            for _ in range(100):
                if server.started:break
                time.sleep(.05)
            assert server.started
            with sync_playwright() as pw:
                browser=getattr(pw,engine).launch()
                errors=[]
                def login(role):
                    ctx=browser.new_context(viewport=dict(width=width,height=height),has_touch=True,is_mobile=mobile)
                    page=ctx.new_page()
                    page.on('pageerror',lambda e:errors.append(str(e)))
                    page.on('dialog',lambda dialog:dialog.accept())
                    page.set_default_timeout(9000)
                    page.on('response',lambda r:print(r.status,r.url.split('/')[-1],flush=True))
                    page.on('pageerror',lambda e:print(str(e),flush=True))
                    page.goto(url)
                    page.locator('#msg').evaluate("(el)=>new MutationObserver(()=>console.log(el.textContent)).observe(el,{childList:true})")
                    page.on('console',lambda m:print(m.text[:140],flush=True) if m.type=='log' else None)
                    page.locator('#role').select_option(role)
                    page.locator('#password').fill(passwords[role])
                    page.locator('[data-action="login"]').tap()
                    expect(page.locator('#pick')).to_be_visible(timeout=9000)
                    return page
                parent=login('parent')
                parent.locator('#nav [data-action="tab:考试"]').tap()
                parent.locator('[data-action="baseline:数学"]').wait_for()
                assert parent.evaluate('document.documentElement.scrollWidth <= innerWidth')
                parent.locator('[data-action="approve:数学"]').tap()
                expect(parent.locator('#msg')).to_contain_text('今日已授权')
                parent.locator('[data-action="approve:数学"]').tap()
                expect(parent.locator('#msg')).to_contain_text('撤销')
                parent.locator('#nav [data-action="tab:管理"]').tap()
                parent.locator('#rotation').wait_for()
                assert parent.locator('#rotation').is_checked()
                parent.locator('[data-action="config"]').tap()
                expect(parent.locator('#msg')).to_contain_text('已保存')
                parent.locator('#nav [data-action="tab:复核"]').tap()
                parent.locator('[data-action="authorize"]').tap()
                expect(parent.locator('#app')).to_contain_text('已确认本版队列')
                child=login('student')
                expect(child.locator('[data-action="tab:管理"]')).to_have_count(0)
                child.locator('#pick').select_option('xc-040')
                child.locator('[data-action="pick"]').tap()
                answer=child.locator('#answer')
                answer.wait_for()
                prompt=child.locator('#app h2').first.inner_text()
                correct=next(q['answer'] for q in service.nodes['xc-040']['questions'] if q['text']==prompt)
                for w,h in [(width,height),(height,width)]:
                    child.set_viewport_size(dict(width=w,height=h))
                    assert child.evaluate('document.documentElement.scrollWidth <= innerWidth')
                    target=child.locator('[data-action="submit"]').bounding_box()
                    assert target['width']>=44 and target['height']>=44
                # A transient proxy error does not fire the online event.
                child.route('**/api/draft',lambda route:route.fulfill(status=502,content_type='text/html',body='Bad gateway'),times=1)
                answer.fill('55')
                expect(child.locator('#msg')).to_contain_text('HTTP 502')
                expect(child.locator('#msg')).to_contain_text('草稿已同步',timeout=8500)
                child.reload()
                expect(answer).to_have_value('55')
                print('Recovered one failed draft with no online event')
                child.context.set_offline(True)
                answer.fill(correct)
                expect(child.locator('#msg')).to_contain_text('草稿未同步')
                with child.expect_response('**/api/draft') as synced:
                    child.context.set_offline(False)
                assert synced.value.ok
                expect(child.locator('#msg')).to_contain_text('草稿已同步')
                child.reload()
                expect(answer).to_have_value(correct)
                child.locator('[data-action="submit"]').tap()
                expect(child.locator('#app')).to_contain_text('回答正确')
                child.locator('[data-action="back"]').tap()
                child.locator('[data-action="tab:记录"]').tap()
                expect(child.locator('[data-action^="show:"]')).to_have_count(1)
                # Complete a keyboard-only dialogue with all model permissions off.
                def english():
                    child.locator('#nav [data-action="tab:英语"]').tap()
                english()
                expect(child.locator('#app')).to_contain_text('What did you do yesterday?')
                for message,expected in [
                    ('I played football yesterday.', 'Who played with you'),
                    ('I played with a friend.', '提交我的总结'),
                    ('I used the past tense.', '本地关键词检查'),
                    ('Yesterday I played football with Tom.', 'Yesterday I played football with Tom.')]:
                    child.locator('#text').fill(message)
                    child.locator('[data-action="chat"]').tap()
                    expect(child.locator('#app')).to_contain_text(expected)
                child.reload()
                english()
                expect(child.locator('#app')).to_contain_text('Yesterday I played football with Tom.')
                print('Keyboard-only English: follow-up, summary, local feedback and saved rewrite passed')
                if engine=='chromium':
                    # Chromium produces WebM/Opus. Generate a tone locally, without microphone or cloud.
                    assert child.evaluate("""async () => {
                        const ctx=new AudioContext(),osc=ctx.createOscillator(),dest=ctx.createMediaStreamDestination()
                        osc.connect(dest);osc.start();await ctx.resume()
                        const rec=new MediaRecorder(dest.stream),parts=[]
                        rec.ondataavailable=e=>parts.push(e.data)
                        const done=new Promise(resolve=>rec.onstop=resolve)
                        rec.start();await new Promise(resolve=>setTimeout(resolve,500));rec.stop();await done
                        osc.stop();await ctx.close()
                        const blob=await voiceWav(new Blob(parts,{type:rec.mimeType}))
                        const v=new DataView(await blob.arrayBuffer())
                        return blob.type==='audio/wav' && v.getUint32(24,true)===16000 && v.getUint16(22,true)===1
                          && v.getUint32(40,true)===blob.size-44 && blob.size>1000
                    }""")
                assert not errors,errors
                browser.close()
                print('Portrait, landscape, parent approval, offline sync and one submission passed')
        finally:
            server.should_exit=True
            thread.join(timeout=8)
if __name__=='__main__':
    with tempfile.TemporaryDirectory(dir='.') as home:run(home)
