"""Single-process Linux container entrypoint."""
import os,fcntl
from storage import HOME
if __name__=='__main__':
    os.umask(0o077)
    HOME.mkdir(parents=True,exist_ok=True)
    with (HOME/'server.lock').open('a') as f:
        try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise SystemExit('数据卷已有服务进程')
        import uvicorn,service
        import operations
        operations.startup(service.pack['version'])
        tls={}
        if os.getenv('EDU_TLS_CERT') or os.getenv('EDU_TLS_KEY'):
            tls=dict(ssl_certfile=os.environ['EDU_TLS_CERT'],ssl_keyfile=os.environ['EDU_TLS_KEY'])
        uvicorn.run(service.app,host=os.getenv('EDU_BIND','127.0.0.1'),port=int(os.getenv('EDU_PORT','8080')),
                    proxy_headers=False,access_log=False,server_header=False,limit_concurrency=40,timeout_graceful_shutdown=30,timeout_keep_alive=5,**tls)
