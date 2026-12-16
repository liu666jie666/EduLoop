"""Reuse the synthetic tablet flow on mobile browser engines. No device keys or real profiles."""
from pathlib import Path
source=Path(__file__).with_name('tablet.py').read_text()
source=source[:source.index('                # Chromium produces')]+source[source.index('                assert not errors'):]
for engine,width,height in [('webkit',390,844),('chromium',800,1280)]:
    print(engine,width,height,flush=True)
    run=source.replace('pw.chromium.launch()',f'pw.{engine}.launch()').replace('width=768,height=1024',f'width={width},height={height}').replace('has_touch=True','has_touch=True,is_mobile=True').replace('[(768,1024),(1024,768)]',str([(width,height),(height,width)]))
    exec(compile(run,'mobile-flow.py','exec'),{'__name__':'__main__','__file__':__file__})
