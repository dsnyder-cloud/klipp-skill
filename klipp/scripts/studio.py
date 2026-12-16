"""Single-user, loopback-only studio. Only session-selected files can be used."""
import json, platform, secrets, re, threading, time, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from engine import PROTOCOL, STATE, call, check, plan, probe, render, destination, ff

LIB=STATE/'projects'
EXPORTS=STATE.parent/'Exports'

def pick():
    check(platform.system()=='Darwin','Pass absolute paths to ./run studio on this platform')
    return call('osascript','-e','''set picked to choose file with prompt "Add videos or photos to Klipp" with multiple selections allowed
set paths to ""
repeat with f in picked
set paths to paths & POSIX path of f & linefeed
end repeat
return paths''').splitlines()

def start(files,no_open):
    import tempfile
    cache=tempfile.TemporaryDirectory(dir=STATE/'tmp')
    media={}
    busy=threading.Lock()
    def add(paths):
        for path in paths:
            m=probe(path)
            media[m['file']]=m
    add(files)
    token='/'+secrets.token_urlsafe(26)+'/'
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args): pass
        def send(self,data,mime='application/json',status=200):
            if mime=='application/json':
                data=json.dumps(data).encode()
            self.send_response(status)
            self.send_header('Content-Type',mime)
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Cache-Control','no-store')
            self.send_header('Referrer-Policy','no-referrer')
            self.send_header('Content-Security-Policy',"default-src 'self'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; frame-ancestors 'none'")
            self.send_header('Content-Length',str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        def valid(self):
            return self.headers.get('Host')==host and self.path.startswith(token)
        def do_GET(self):
            if not self.valid():
                return self.send({},status=404)
            route=self.path[len(token):]
            if route=='':
                return self.send(Path(__file__).with_name('studio.html').read_bytes(),'text/html; charset=utf-8')
            if route.startswith('thumb/'):
                try:
                    m=list(media.values())[int(route[6:])]
                    jpg=Path(cache.name)/(route[6:]+'.jpg')
                    if not jpg.exists():
                        ff(*PROTOCOL,'-i',m['file'],'-frames:v','1','-vf','scale=480:-2',jpg)
                    return self.send(jpg.read_bytes(),'image/jpeg')
                except Exception:
                    pass
            self.send({},status=404)
        def do_POST(self):
            if not self.valid() or self.path!=token or self.headers.get('Origin')!='http://'+host or self.headers.get('Content-Type')!='application/json':
                return self.send({},status=403)
            try:
                size=int(self.headers['Content-Length'])
                check(0<size<=1000000,'Invalid request')
                req=json.loads(self.rfile.read(size))
                with busy:
                    result=self.action(req)
                self.send(result)
            except Exception as e:
                self.send({'error':str(e)},status=400)
        def action(self,req):
            op=req['op']
            if op=='quit':
                threading.Thread(target=server.shutdown).start()
                return {}
            if op=='pick':
                add(pick())
            if op in ('pick','list'):
                return dict(media=list(media.values()),saved=sorted([p.stem for p in LIB.glob('*.json')],reverse=True))
            name=req.get('name','')
            check(re.fullmatch(r'[\w -]{1,80}',name),'Use a short name with letters, numbers, spaces or dashes')
            saved=LIB/(name+'.json')
            if op=='load':
                data=json.loads(saved.read_text())
                add(data['files'])
                return data
            project=req['project']
            for panel in project['panels']:
                for clip in panel['clips']:
                    check((clip if isinstance(clip,str) else clip['file']) in media,'Choose the source file first')
            info=plan(project)
            if op=='save':
                LIB.mkdir(exist_ok=True)
                settings=req['settings']
                selected=[list(media)[i] for i in settings['order']]
                settings['order']=list(range(len(selected)))
                with destination(saved).open('x') as f:
                    json.dump(dict(files=selected,settings=settings,project=project),f,indent=2)
                return {'file':str(saved)}
            check(op in ('preview','render'),'Invalid action')
            if op=='preview':
                output=Path(cache.name)/(str(time.time_ns())+'.mp4')
            else:
                EXPORTS.mkdir(exist_ok=True)
                output=EXPORTS/(name+'.mp4')
            result=render(project,output,op=='preview')
            if platform.system()=='Darwin':
                call('open',output)
            else:
                webbrowser.open(output.as_uri())
            return result
    with ThreadingHTTPServer(('127.0.0.1',0),Handler) as server:
        host='127.0.0.1:'+str(server.server_port)
        url='http://'+host+token
        print(url,flush=True)
        if not no_open:
            webbrowser.open(url)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
        finally:
            cache.cleanup()
    return 'Studio closed'
