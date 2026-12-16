"""Exercise the real loopback service and Studio UI with an isolated Chrome profile."""
import os, sys, tempfile, subprocess, json, shutil, urllib.request
from pathlib import Path
with tempfile.TemporaryDirectory(dir='.runtime/tmp') as tmp:
    root=Path(tmp).resolve()
    shutil.copytree('klipp',root/'klipp')
    (root/'.runtime/tmp').mkdir(parents=True)
    os.environ['TMPDIR']=str(root/'.runtime/tmp')
    os.environ['PATH']=str(Path('.runtime/env/bin').resolve())+':'+os.environ['PATH']
    ui=root/'klipp/scripts/studio.html'
    ui.write_text(ui.read_text().replace('refresh().catch(e=>say(e.message))',"""refresh().then(async()=>{
      if(groups.length!==2)throw Error('Missing panels')
      el('pins').value=1;draw();await act('save')
      await act('load')
      if(el('status').textContent!=='Project loaded')throw Error(el('status').textContent)
      document.title='PASS'
    }).catch(e=>document.title=e.message)"""))
    files=[]
    for color in ['red','blue']:
        files.append(str(root/(color+'.png')))
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','color='+color+':s=64x64','-frames:v','1',files[-1]],check=True)
    p=subprocess.Popen([sys.executable,'-B',str(root/'klipp/scripts/engine.py'),'studio','--no-open',*files],stdout=subprocess.PIPE,text=True)
    try:
        url=p.stdout.readline().strip()
        print('Studio listening',flush=True)
        chrome='/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
        dom=subprocess.run([chrome,'--headless','--no-first-run','--no-default-browser-check','--disable-background-networking','--disable-sync','--disable-extensions','--disable-component-update','--user-data-dir='+str(root/'profile'),'--virtual-time-budget=5000','--dump-dom',url],capture_output=True,text=True,timeout=35)
        assert '<title>PASS</title>' in dom.stdout,(dom.stderr[-350:],dom.stdout[:300])
        saved=json.loads((root/'.runtime/projects/My project.json').read_text())
        assert len(saved['project']['panels'])==2
        print('PASS Studio save and reopen')
    finally:
        p.terminate();p.wait()
