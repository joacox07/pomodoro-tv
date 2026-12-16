from pathlib import Path
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from functools import partial
from threading import Thread
from base64 import b64decode
from io import BytesIO
from PIL import Image
from subprocess import Popen,PIPE
import sys
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parent
output=Path.home()/'Downloads'/'Pomodoro - Prueba de animaciones dinámicas v4.mp4'
class Handler(SimpleHTTPRequestHandler):
    def translate_path(self,path):
        if path.startswith('/demo/'):
            return str(root/Path(path).name)
        return super().translate_path(path)
    def log_message(self,*args): pass

with ThreadingHTTPServer(('127.0.0.1',0),partial(Handler,directory=root/'../../samsung-tv')) as server,sync_playwright() as p:
    Thread(target=server.serve_forever,daemon=True).start()
    browser=p.chromium.launch(executable_path='/usr/bin/google-chrome')
    page=browser.new_page(viewport={'width':1280,'height':720})
    errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.goto(f'http://127.0.0.1:{server.server_port}/demo/preview.html')
    seats=page.evaluate('window.ready')
    assert sorted(seats)==['0','1','2','4','6'],seats
    def frame(t):
        return b64decode(page.evaluate('window.render',t))

    for time in (0,4.1,7.38,11.6,17.05,22):
        with Image.open(BytesIO(frame(time))) as image:
            assert image.size == (640,360), (time,image.size)
            colors = image.convert('RGB').crop((60,135,580,253)).getcolors(10000)
            assert colors is None or len(colors) > 30, (time, colors)

    if '--muestras' in sys.argv:
        for name,t in [('mate',4.1),('pase',7.38),('cuaderno',11.6),('pausa',17.05),('estirar',22)]:
            (Path('/tmp')/f'pomodoro-v4-{name}.png').write_bytes(frame(t))
    else:
        with Popen(['ffmpeg','-hide_banner','-loglevel','error','-y','-f','image2pipe','-framerate','24','-vcodec','png','-i','-','-an','-vf','scale=1280:720:flags=neighbor','-c:v','libx264','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',str(output)],stdin=PIPE) as encode:
            for n in range(24*25):
                encode.stdin.write(frame(n/24))
            encode.stdin.close()
            assert encode.wait()==0
        print(output)
    assert not errors,errors
    browser.close()
