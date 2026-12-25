import socket,json,hmac,ipaddress,secrets,webbrowser,threading,urllib.request,urllib.error
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
models=['qwen4:35b-a3b','qwen2.5:3b','qwen3:4b']
status={'message':'Choisissez votre modèle','model':''}
lock=threading.Lock()
def send(ip,key,commands):
    ip=ipaddress.IPv4Address(ip.strip())
    if not ip.is_private or ip.is_unspecified:raise ValueError("Saisissez une IPv4 privée")
    key=key.strip().lower().encode()
    if len(key)!=32:raise ValueError('Clé de 32 caractères attendue')
    def sign(msg):return hmac.digest(key,msg,'sha256').hex().encode()
    with socket.create_connection((str(ip),49731),timeout=6) as c,c.makefile('rb') as f:
        nonce=f.readline(50).strip()
        if len(nonce)!=48:raise ValueError("Service Atelier introuvable")
        data=json.dumps(commands,allow_nan=False).encode()
        if len(data)>65000:raise ValueError("Plan trop volumineux")
        c.sendall(sign(nonce+data)+b' '+data+b'\n')
        c.settimeout(3600 if commands[0]['op']=='render' else 60)
        line=f.readline(110000000)
        if not line:raise ValueError("Vérifiez la clé et la connexion")
        sig,body=line.rstrip(b'\n').split(b' ',1)
        if not hmac.compare_digest(sig,sign(b'reply'+nonce+body)):raise ValueError("Signature invalide")
        return json.loads(body)
def ollama(route,payload=None):
    data=None if payload is None else json.dumps(payload).encode()
    req=urllib.request.Request('http://127.0.0.1:11434/api/'+route,data,{'Content-Type':'application/json'})
    try:return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(req,timeout=600)
    except urllib.error.HTTPError as e:raise ValueError(e.read(500).decode(errors='replace'))
    except urllib.error.URLError:raise ValueError("Démarrez Ollama puis réessayez")
def prepare(model):
    try:
        with ollama('tags') as f:installed=[x['name'] for x in json.load(f)['models']]
        if model not in installed:
            with ollama('pull',dict(model=model,stream=True)) as f:
                for line in f:
                    row=json.loads(line)
                    if 'error' in row:raise ValueError(row['error'])
                    msg=row['status']
                    if row.get('total'):msg='Téléchargement • %d %%'%(100*row.get('completed',0)/row['total'])
                    status.update(message=msg)
                if msg!='success':raise ValueError("Téléchargement incomplet")
        status.update(message='Prêt',ready=True)
    except Exception as e:status.update(message=str(e))
    finally:lock.release()
prompt="""You are a Blender planner. Return JSON {"actions":[...]} only. 1 to 32 operations. No Python. Allowed:
{"op":"add","kind":"cube","name":"Unique","p":[0,0,1],"s":[1,1,1],"r":[0,0,0],"color":"#ff8844"}
kind cube,plane,cone,cylinder,uv_sphere,ico_sphere,torus,monkey,text,camera,area,point,sun,spot. Cube side 2. p absolute location, s scale factors, r XYZ degrees. Optional metal and rough 0..1 with color for mesh. text uses text. Camera uses lens and target [x,y,z], lights energy and target. Do not color cameras. 
{"op":"edit","name":"Exact existing name","p":[0,0,2]} only include properties to change.
{"op":"timeline","start":1,"end":120,"frame":1} then {"op":"key","name":"Exact name"} records transforms. No other operations. Respect existing objects. Scene follows:
"""
def api(d):
    a=d['action']
    if a=='quit':
        threading.Thread(target=server.shutdown,daemon=True).start()
        return dict(stopped=True)
    if a=='status':return status.copy()
    if a=='blender':return send(d['ip'],d['key'],d['commands'])
    model=d['model']
    if model not in models:raise ValueError("Modèle inconnu")
    if a=='prepare':
        if lock.acquire(False):
            status.update(model=model,message='Vérification…',ready=False)
            threading.Thread(target=prepare,args=(model,),daemon=True).start()
        return status.copy()
    if a=='plan':
        if not status.get('ready') or status['model']!=model:raise ValueError("Préparez ce modèle")
        scene=send(d['ip'],d['key'],[dict(op='state')])['scene']
        scene['objects']=scene['objects'][:80]
        payload=dict(model=model,stream=False,format='json',system=prompt+json.dumps(scene),prompt=d['text'][:4000],options=dict(temperature=0.15,num_predict=3000))
        if model!=models[1]:payload['think']=False
        with ollama('generate',payload) as f:plan=json.loads(json.load(f)['response'])['actions']
        if not isinstance(plan,list) or not 1<=len(plan)<=32 or any(x['op'] not in ('add','edit','timeline','key') for x in plan):raise ValueError("Plan invalide. Reformulez.")
        return dict(plan=plan)
    raise ValueError("Action inconnue")
token=secrets.token_hex(32)
class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path!='/' or self.headers.get('Host')!=host:return self.send_error(404)
        self.reply(Path(__file__).with_name('atelier.html').read_text(encoding='utf8').replace('TOKEN_HERE',token),'text/html')
    def do_POST(self):
        if self.headers.get('Host')!=host or self.headers.get('X-Atelier')!=token or self.headers.get('Origin')!='http://'+host:return self.send_error(403)
        try:
            n=int(self.headers['Content-Length'])
            if not 0<n<100000:raise ValueError("Taille invalide")
            result=api(json.loads(self.rfile.read(n)))
        except Exception as e:result=dict(error=str(e))
        self.reply(json.dumps(result),'application/json')
    def reply(self,data,mime):
        self.send_response(200)
        self.send_header('Content-Type',mime+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Frame-Options','DENY')
        self.end_headers()
        self.wfile.write(data.encode())
    def log_message(self,*args):pass
if __name__=='__main__':
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
    host='127.0.0.1:'+str(server.server_port)
    print('Atelier • http://'+host+' • Ctrl+C pour quitter',flush=True)
    import sys
    if '--smoke-test' in sys.argv:
        threading.Thread(target=server.serve_forever,daemon=True).start()
        with urllib.request.urlopen('http://'+host,timeout=10) as f:
            if token.encode() not in f.read():raise RuntimeError("Interface absente")
        server.shutdown()
        server.server_close()
        sys.exit(0)
    webbrowser.open('http://'+host)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
