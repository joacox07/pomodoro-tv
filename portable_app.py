"""Control local para Timer TV: navegador en PC o celular y Google Cast."""
import argparse
import hmac
import io
import json
import os
import secrets
import socket
import sys
import threading
import time
from pathlib import Path

from flask import Flask, Response, jsonify, request, send_file
from werkzeug.serving import make_server
import pychromecast
import frases
import pomodoro
import portable_classic

ROOT = Path(__file__).resolve().parent
if getattr(sys, 'frozen', False):
    os.environ['PATH'] = str(ROOT / 'bin') + os.pathsep + os.environ.get('PATH', '')

TOKEN = secrets.token_urlsafe(24)
app = Flask(__name__, static_folder=None)
app.config['MAX_CONTENT_LENGTH'] = 256 * 1024
lock = threading.RLock()
state = {'status': 'idle', 'progress': 0, 'message': '', 'video': None, 'renderer': None,
         'variants': [], 'devices': {}, 'browser': None, 'cast': None, 'port': 0, 'media_token': None, 'media_files': {}}


class JobRenderer:
    def __init__(self):
        self.procs=[]
        self.cancelled=False
    def cancel(self):
        self.cancelled=True
        for process in list(self.procs):
            if process.poll() is None:
                try: process.terminate()
                except OSError: pass


@app.before_request
def authorize():
    if request.endpoint in ('media', 'index'):
        return None
    supplied=request.headers.get('X-Timer-Token','')
    if not hmac.compare_digest(supplied,TOKEN):
        return jsonify(error='Enlace inv\u00e1lido o vencido.'),403
    return None


@app.after_request
def headers(response):
    response.headers['Cache-Control']='no-store'
    response.headers['Referrer-Policy']='no-referrer'
    response.headers['X-Content-Type-Options']='nosniff'
    return response


@app.errorhandler(ValueError)
def invalid(error): return jsonify(error=str(error)),400


def validated(data):
    if not isinstance(data, dict): raise ValueError('Faltan los ajustes.')
    def integer(key, default, low, high):
        try: value=int(data.get(key,default))
        except (TypeError,ValueError): raise ValueError('Valor inv\u00e1lido: '+key)
        if not low <= value <= high: raise ValueError('Valor fuera de rango: '+key)
        return value
    mode=data.get('mode','pomodoro')
    if mode not in ('pomodoro','classic'): raise ValueError('Modo inv\u00e1lido.')
    res=str(data.get('res','720'))
    if res not in ('720','1080'): raise ValueError('Resoluci\u00f3n inv\u00e1lida.')
    sound=data.get('sound','none')
    if sound not in ('none','end','end_warn'): raise ValueError('Sonido inv\u00e1lido.')
    cfg=dict(mode=mode,res=res,focus=integer('focus',1500,1,59999),rest=integer('rest',300,1,59999),
             rounds=integer('rounds',4,1,18),h=integer('h',0,0,9),m=integer('m',40,0,59),s=integer('s',0,0,59),
             brown_noise=data.get('brown_noise') is True,countdown_sound=data.get('countdown_sound') is True,
             quotes_enabled=data.get('quotes_enabled') is True,sound=sound)
    for key,default in [('title',''),('end_msg','\u00a1TIEMPO!')]:
        value=data.get(key,default)
        if not isinstance(value,str) or len(value)>120: raise ValueError('Texto inv\u00e1lido: '+key)
        cfg[key]=value
    if mode=='classic' and portable_classic.duration(cfg)<=0: raise ValueError('La duraci\u00f3n debe ser mayor que cero.')
    cfg['quote_texts']=frases.validar_puntos(data.get('quote_texts',{}))
    return cfg


def selected(cfg, reroll=False):
    with lock:
        if reroll or len(state['variants'])!=cfg['rounds']*2:
            state['variants']=pomodoro.variant(cfg['rounds'])
        return list(state['variants'])


@app.get('/')
def index():
    if not hmac.compare_digest(request.args.get('token',''),TOKEN): return 'Enlace inv\u00e1lido o vencido.',403
    return Response((ROOT/'portable_ui.html').read_text(encoding='utf8'),mimetype='text/html')


@app.post('/api/variant')
def variant():
    cfg=validated(request.get_json(silent=True)); selected(cfg,True)
    return jsonify(ok=True)


@app.post('/api/preview')
def preview():
    data=request.get_json(silent=True); cfg=validated(data)
    where=data.get('where','start')
    if where not in ('start','middle','end','quote','rest_quote'): raise ValueError('Vista inv\u00e1lida.')
    if cfg['mode']=='classic':
        total=portable_classic.duration(cfg)
        second={'start':0,'middle':total//2,'end':total,'quote':total//2,'rest_quote':total//2}[where]
        image=portable_classic.preview(cfg,second)
    else:
        variants=selected(cfg); total=(cfg['focus']+cfg['rest'])*cfg['rounds']
        second={'start':0,'middle':total//2,'end':max(total-1,0),'quote':0,'rest_quote':cfg['focus']}[where]
        if where in ('quote','rest_quote') and cfg['quotes_enabled']:
            side=0 if where=='quote' else 1
            stage=cfg['focus'] if side==0 else cfg['rest']
            plan=frases.agenda(stage,side,variants[side],cfg.get('quote_texts'))
            item=plan[1] if len(plan)>1 else plan[0]
            second=(cfg['focus'] if side else 0)+min(stage-1,(item[0]+24)//24)
        path=pomodoro.preview(cfg,variants,min(second*24,total*24-1))
        try: image=path.read_bytes()
        finally: path.unlink(missing_ok=True)
    return Response(image,mimetype='image/png')


def get_host_for(target):
    sock=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)
    try:
        sock.connect((target,8009)); address=sock.getsockname()[0]
    finally: sock.close()
    if address.startswith('127.'): raise RuntimeError('No pude determinar la IP de la red local.')
    return address


def cast_video(device_id,path):
    with lock: cast=state['devices'].get(device_id); port=state['port']; token=state['media_token']
    if not cast: raise ValueError('Primero busc\u00e1 y eleg\u00ed un Chromecast.')
    cast.wait(timeout=12)
    host=get_host_for(cast.host)
    if not token: raise ValueError('No hay un video listo.')
    url=f'http://{host}:{port}/media/{token}.mp4'
    with lock: state['video']=Path(path).resolve(); state['cast']=cast
    cast.media_controller.play_media(url,'video/mp4',title=Path(path).name)
    cast.media_controller.block_until_active(timeout=15)


@app.post('/api/render')
def render():
    data=request.get_json(silent=True); cfg=validated(data)
    cast_requested=data.get('cast') is True
    device=str(data.get('device',''))
    with lock:
        if state['status'] in ('rendering','casting'): return jsonify(error='Ya se est\u00e1 generando un video.'),409
        if cast_requested and device not in state['devices']: return jsonify(error='Primero busc\u00e1 y eleg\u00ed un Chromecast.'),400
        variants=selected(cfg) if cfg['mode']=='pomodoro' else []
        renderer=JobRenderer()
        state.update(status='rendering',progress=0,message='Generando video...',renderer=renderer)
    def progress(value):
        with lock: state['progress']=min(1,max(0,float(value)))
    def work():
        try:
            path=pomodoro.render(cfg,variants,progress,renderer) if cfg['mode']=='pomodoro' else portable_classic.render(cfg,progress,renderer)
            if renderer.cancelled: raise RuntimeError('Cancelado')
            with lock:
                state['video']=Path(path).resolve(); state['media_token']=secrets.token_urlsafe(24)
                state['media_files'][state['media_token']]=state['video']
                state['status']='casting' if cast_requested else 'ready'; state['message']='Video listo.'
            if cast_requested:
                cast_video(device,path)
                with lock: state['status']='ready'; state['message']='Reproduciendo en el Chromecast.'
        except Exception as exc:
            with lock: state['status']='cancelled' if renderer.cancelled else 'error'; state['message']=str(exc)
        finally:
            with lock: state['renderer']=None
    threading.Thread(target=work,daemon=True).start()
    return jsonify(ok=True)


@app.post('/api/cancel')
def cancel():
    with lock: renderer=state['renderer']
    if renderer: renderer.cancel()
    return jsonify(ok=True)


@app.get('/api/status')
def status():
    with lock:
        data={k:state[k] for k in ('status','progress','message')}
        data['media_url']=f"/media/{state['media_token']}.mp4" if state['video'] and state['media_token'] else None
    return jsonify(data)


@app.post('/api/scan')
def scan():
    devices,browser=pychromecast.get_chromecasts(timeout=6)
    with lock:
        old=state['browser']; state['browser']=browser
        state['devices']={str(device.uuid):device for device in devices}
        result=[dict(id=str(d.uuid),name=d.name,host=d.host) for d in devices]
    if old: pychromecast.discovery.stop_discovery(old)
    return jsonify(devices=result)


@app.post('/api/cast')
def cast_existing():
    data=request.get_json(silent=True) or {}
    with lock: path=state['video']
    if not path: raise ValueError('Primero gener\u00e1 un video.')
    cast_video(str(data.get('device','')),path)
    return jsonify(ok=True)


@app.post('/api/control')
def control():
    action=(request.get_json(silent=True) or {}).get('action')
    if action not in ('pause','play','stop'): raise ValueError('Acci\u00f3n inv\u00e1lida.')
    with lock: cast=state['cast']
    if not cast: raise ValueError('No hay un Chromecast conectado.')
    getattr(cast.media_controller,action)()
    return jsonify(ok=True)


@app.get('/media/<token>.mp4')
def media(token):
    with lock: path=state['media_files'].get(token)
    if not path or not path.is_file(): return '',404
    return send_file(path,mimetype='video/mp4',conditional=True,download_name=path.name)


def lan_address():
    try: return get_host_for('192.0.2.1')
    except OSError: return '127.0.0.1'
    except RuntimeError: return '127.0.0.1'


def self_test():
    cfg=validated(dict(mode='pomodoro',focus=3,rest=2,rounds=1,res='720',quotes_enabled=True))
    p=pomodoro.preview(cfg,pomodoro.variant(1),0)
    assert p.stat().st_size>100; p.unlink()
    cfg.update(mode='classic',h=0,m=0,s=3,end_msg='FIN')
    assert len(portable_classic.preview(cfg,0))>100
    print('Autoprueba correcta')


def self_test_render():
    import av
    cfg=validated(dict(mode='pomodoro',focus=1,rest=1,rounds=1,res='720',quotes_enabled=True,
                       countdown_sound=True))
    path=pomodoro.render(cfg,pomodoro.variant(1),lambda _:None,JobRenderer())
    try:
        with av.open(str(path)) as media:
            if media.streams.video[0].frames != 48 or not media.streams.audio:
                raise RuntimeError('Falló la prueba de cuadros o sonido.')
    finally:
        path.unlink(missing_ok=True)


if __name__=='__main__':
    if '--self-test' in sys.argv: self_test()
    elif '--self-test-render' in sys.argv: self_test_render()
    elif '--self-test-ui' in sys.argv:
        import native_ui
        native_ui.self_test(sys.modules[__name__])
    else:
        import native_ui
        native_ui.launch(sys.modules[__name__])
