"""Mobile viewport acceptance with synthetic profiles. No device keys or real profiles."""
import tempfile,sys,subprocess
from tablet import run
for engine,width,height in [('webkit',390,844),('chromium',800,1280)]:
    if len(sys.argv)==1:
        subprocess.run([sys.executable,__file__,engine],check=True)
        continue
    if sys.argv[1]!=engine:continue
    print(engine,width,height,flush=True)
    with tempfile.TemporaryDirectory(dir='.') as home:
        run(home,engine,width,height,True)
        break
