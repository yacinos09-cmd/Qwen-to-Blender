bl_info = {"name":"Atelier LAN","author":"Atelier","version":(1,0,0),"blender":(4,3,0),"location":"Vue 3D > N > Atelier","category":"System"}
import bpy, socket, json, math, secrets, hmac, time, base64, tempfile, re, ipaddress
from pathlib import Path
from mathutils import Vector

server=None
clients={}
key=''
def num(x,a=-10000,b=10000):
    if type(x) not in (int,float) or not a<=x<=b: raise ValueError("Valeur hors limites")
    return x
def vec(v):
    if len(v)!=3: raise ValueError("Trois coordonnées attendues")
    return [num(x) for x in v]
def state():
    s=bpy.context.scene
    return dict(frame=s.frame_current,start=s.frame_start,end=s.frame_end,engine=s.render.engine,
        camera=s.camera.name if s.camera else '',objects=[dict(name=o.name,type=o.type,p=list(o.location),
        r=[math.degrees(x) for x in o.rotation_euler],s=list(o.scale),hidden=o.hide_render) for o in s.objects])
def action(d):
    s=bpy.context.scene
    a=d['op']
    if a=='state': return
    if bpy.context.mode!='OBJECT': raise ValueError("Passez en mode Objet")
    if a=='save':
        folder=Path.home()/'Atelier-Blender'
        folder.mkdir(exist_ok=True)
        path=folder/(time.strftime('%Y%m%d-%H%M%S')+'-'+secrets.token_hex(4)+'.blend')
        if 'FINISHED' not in bpy.ops.wm.save_as_mainfile(filepath=str(path),copy=True): raise ValueError("Échec de sauvegarde")
        return str(path)
    if a=='timeline':
        x=int(num(d['start'],0,100000))
        y=int(num(d['end'],x,100000))
        s.frame_start=x;s.frame_end=y;s.frame_set(int(num(d['frame'],0,100000)))
        return
    if a=='render':
        if not s.camera: raise ValueError("Ajoutez une caméra")
        t=s.render
        engine=d['engine']
        if engine not in ('CYCLES','EEVEE','BLENDER_WORKBENCH'): raise ValueError("Moteur inconnu")
        old=(t.engine,t.resolution_x,t.resolution_y,t.resolution_percentage,t.image_settings.file_format,s.cycles.samples,s.cycles.device,t.use_compositing,t.use_sequencer,s.cycles.use_denoising)
        try:
            t.engine=('BLENDER_EEVEE_NEXT' if bpy.app.version<(5,0,0) else 'BLENDER_EEVEE') if engine=='EEVEE' else engine
            t.resolution_x=int(num(d['w'],64,3840));t.resolution_y=int(num(d['h'],64,2160));t.resolution_percentage=100
            s.cycles.samples=int(num(d['samples'],1,512))
            s.cycles.device='GPU' if d.get('gpu') else 'CPU'
            s.cycles.use_denoising=bool(d.get('denoise'))
            t.use_compositing=False;t.use_sequencer=False
            t.image_settings.file_format='PNG'
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/'vue.png'
                if 'FINISHED' not in bpy.ops.render.render(): raise ValueError("Rendu interrompu")
                bpy.data.images['Render Result'].save_render(str(path),scene=s)
                return base64.b64encode(path.read_bytes()).decode()
        finally:
            t.engine,t.resolution_x,t.resolution_y,t.resolution_percentage,t.image_settings.file_format,s.cycles.samples,s.cycles.device,t.use_compositing,t.use_sequencer,s.cycles.use_denoising=old
    if a=='add':
        kind=d['kind']
        p=vec(d.get('p',[0,0,0]))
        if kind=='camera':
            bpy.ops.object.camera_add(location=p)
            s.camera=bpy.context.object
        elif kind in ('area','point','sun','spot'):
            bpy.ops.object.light_add(type=kind.upper(),location=p)
            bpy.context.object.data.energy=3 if kind=='sun' else 500
        elif kind=='text':
            bpy.ops.object.text_add(location=p)
            bpy.context.object.data.body=str(d.get('text','Atelier'))[:200]
        elif kind in ('cube','uv_sphere','cylinder','cone','plane','torus','ico_sphere','monkey'):
            getattr(bpy.ops.mesh,'primitive_'+kind+'_add')(location=p)
        else: raise ValueError("Forme inconnue")
        o=bpy.context.object
        if d.get('name'): o.name=str(d['name'])[:60]
    else:
        o=s.objects.get(d['name'])
        if not o or o.library: raise ValueError("Objet absent ou lié")
        if a=='delete':
            bpy.data.objects.remove(o,do_unlink=True);return
        if a=='duplicate':
            o=o.copy()
            if o.data: o.data=o.data.copy()
            bpy.context.collection.objects.link(o)
            o.location.x+=2
        elif a=='key':
            for prop in ('location','rotation_euler','scale'):o.keyframe_insert(data_path=prop,frame=s.frame_current)
        elif a=='visible': o.hide_render=not o.hide_render
        elif a=='active':
            if o.type!='CAMERA':raise ValueError("Sélectionnez une caméra")
            s.camera=o
        elif a=='select':
            bpy.ops.object.select_all(action='DESELECT')
            o.select_set(True);bpy.context.view_layer.objects.active=o
        elif a in ('bevel','subsurf'):
            if o.type!='MESH':raise ValueError("Maillage requis")
            m=o.modifiers.new('Atelier',a.upper())
            if a=='bevel':m.width=0.08;m.segments=3
            else:m.levels=1;m.render_levels=1
        elif a!='edit':raise ValueError("Commande inconnue")
    if 'p' in d:o.location=vec(d['p'])
    if 'r' in d:o.rotation_mode='XYZ';o.rotation_euler=[math.radians(x) for x in vec(d['r'])]
    if 's' in d:o.scale=vec(d['s'])
    if 'target' in d:
        direction=Vector(vec(d['target']))-o.location
        if direction.length:o.rotation_mode='XYZ';o.rotation_euler=direction.to_track_quat('-Z','Y').to_euler()
    if 'energy' in d and o.type=='LIGHT':o.data.energy=num(d['energy'],0,1000000)
    if 'lens' in d and o.type=='CAMERA':o.data.lens=num(d['lens'],1,500)
    if 'color' in d:
        c=d['color']
        if not re.fullmatch('#[0-9a-fA-F]{6}',c):raise ValueError("Couleur hexadécimale attendue")
        rgb=[(x/255)**2.2 for x in bytes.fromhex(c[1:])]
        if o.type=='LIGHT':o.data.color=rgb
        elif o.type in ('MESH','FONT','CURVE'):
            mat=bpy.data.materials.new('Atelier '+c)
            mat.diffuse_color=(*rgb,1)
            mat.use_nodes=True
            node=next(n for n in mat.node_tree.nodes if n.type=='BSDF_PRINCIPLED')
            node.inputs['Base Color'].default_value=mat.diffuse_color
            for field,label in [('rough','Roughness'),('metal','Metallic')]:
                node.inputs[label].default_value=num(d.get(field,0.45 if field=='rough' else 0),0,1)
            if o.material_slots:o.active_material=mat
            else:o.data.materials.append(mat)
    return o.name

def sign(data):return hmac.digest(key.encode(),data,'sha256').hex().encode()
def tick():
    if not server:return None
    if len(clients)<6:
        try:
            c,addr=server.accept()
            c.setblocking(False)
            nonce=secrets.token_hex(24).encode()
            clients[c]=[nonce,b'',memoryview(nonce+b'\n'),time.monotonic()+12,False]
        except BlockingIOError:pass
    for c,z in list(clients.items()):
        try:
            if time.monotonic()>z[3]:raise EOFError
            if z[2]:
                z[2]=z[2][c.send(z[2][:262144]):]
                continue
            if z[4]:raise EOFError
            part=c.recv(65536)
            if not part or len(z[1])+len(part)>65536:raise EOFError
            z[1]+=part
            if b'\n' not in z[1]:continue
            sig,data=z[1].split(b'\n')[0].split(b' ',1)
            if not hmac.compare_digest(sig,sign(z[0]+data)):raise EOFError
            try:
                cmds=json.loads(data)
                if not isinstance(cmds,list) or not 1<=len(cmds)<=32:raise ValueError("1 à 32 actions")
                if len(cmds)>1 and any(d['op'] not in ('add','edit','key','timeline') for d in cmds):raise ValueError("Lot refusé")
                for i,d in enumerate(cmds):result=action(d)
                out=dict(scene=state(),result=result)
            except Exception as e:out=dict(error=str(e),scene=state())
            body=json.dumps(out,allow_nan=False).encode()
            z[2]=memoryview(sign(b'reply'+z[0]+body)+b' '+body+b'\n')
            z[3]=time.monotonic()+180;z[4]=True
        except BlockingIOError:pass
        except Exception:c.close();del clients[c]
    return .005 if clients else .15

def stop():
    global server,key
    if server:server.close()
    server=None;key=''
    for c in clients:c.close()
    clients.clear()
    if bpy.app.timers.is_registered(tick):bpy.app.timers.unregister(tick)
def start(ip):
    global server,key
    address=ipaddress.IPv4Address(ip)
    if not address.is_private or address.is_unspecified:raise ValueError("IPv4 privée requise")
    sock=socket.socket()
    sock.bind((ip,49731));sock.listen(6);sock.setblocking(False)
    server=sock;key=secrets.token_hex(16)
    bpy.app.timers.register(tick,persistent=True)
class LAN_OT_switch(bpy.types.Operator):
    bl_idname='atelier.switch'
    bl_label='Connexion Atelier'
    def execute(self,context):
        try:
            if server:stop()
            else:start(context.window_manager.atelier_ip)
        except Exception as e:self.report({'ERROR'},str(e));return {'CANCELLED'}
        return {'FINISHED'}
class LAN_OT_copy(bpy.types.Operator):
    bl_idname='atelier.copy'
    bl_label='Copier la clé'
    def execute(self,context):
        context.window_manager.clipboard=key
        return {'FINISHED'}
class LAN_PT_panel(bpy.types.Panel):
    bl_space_type='VIEW_3D'
    bl_region_type='UI'
    bl_category='Atelier'
    bl_label='Atelier LAN'
    def draw(self,context):
        l=self.layout
        if server:
            l.label(text=server.getsockname()[0]+' • 49731')
            l.label(text=key[:16]);l.label(text=key[16:])
            l.operator('atelier.copy')
        else:l.prop(context.window_manager,'atelier_ip',text='IPv4')
        l.operator('atelier.switch',text='Arrêter' if server else 'Démarrer')
classes=(LAN_OT_switch,LAN_OT_copy,LAN_PT_panel)
def register():
    for cls in classes:bpy.utils.register_class(cls)
    try:ip=socket.gethostbyname(socket.gethostname())
    except OSError:ip='127.0.0.1'
    bpy.types.WindowManager.atelier_ip=bpy.props.StringProperty(default=ip)
def unregister():
    stop()
    del bpy.types.WindowManager.atelier_ip
    for cls in reversed(classes):bpy.utils.unregister_class(cls)
if __name__=='__main__':register()
