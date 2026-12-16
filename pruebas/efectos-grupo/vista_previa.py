from base64 import b64decode
from functools import partial
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from io import BytesIO
from pathlib import Path
from subprocess import Popen, PIPE
from threading import Thread
from PIL import Image
from playwright.sync_api import sync_playwright

root=Path(__file__).resolve().parents[2]/'samsung-tv'
dest=Path.home()/'Downloads'/'Pomodoro - Fondos del grupo sin enredadera.mp4'
instrumentation='  window.demoEffects.add(variant.effect);'

class Silent(SimpleHTTPRequestHandler):
    def log_message(self,*_): pass
    def do_GET(self):
        if self.path=='/app.js':
            js=(root/'app.js').read_text()
            point="  if(progress<=0)return;"
            assert js.count(point)==1
            data=js.replace(point,point+'\n'+instrumentation).encode()
            self.send_response(200)
            self.send_header('Content-Type','text/javascript')
            self.send_header('Content-Length',str(len(data)))
            self.end_headers()
            self.wfile.write(data)
        else:
            return super().do_GET()

cases=[('snow',7,2),('pixels-out',7,6),('pixels',7,5),('diagonal',2,0),('cortinas',7,4),('cortinas',2,2)]
with ThreadingHTTPServer(('127.0.0.1',0),partial(Silent,directory=root)) as server,sync_playwright() as pw:
    Thread(target=server.serve_forever,daemon=True).start()
    browser=pw.chromium.launch(executable_path='/usr/bin/google-chrome')
    args=['ffmpeg','-v','error','-y','-f','image2pipe','-framerate','20','-c:v','png','-i','-','-an','-c:v','libx264','-crf','17','-pix_fmt','yuv420p','-movflags','+faststart',str(dest)]
    with Popen(args,stdin=PIPE) as encoder:
        for effect,count,palette in cases:
            page=browser.new_page(viewport={'width':1280,'height':720})
            page.add_init_script("""(() => {
              localStorage.setItem('pomodoroBg','3');
              localStorage.setItem('pomodoroTvLastSession',JSON.stringify({focus:4,rest:13,rounds:1}));
              window.demoClock=100;
              Object.defineProperty(performance,'now',{value:()=>demoClock});
              requestAnimationFrame=next=>{window.nextFrame=next;};
              window.painted=[];window.words=[];window.demoEffects=new Set();
              const draw=CanvasRenderingContext2D.prototype.drawImage;
              CanvasRenderingContext2D.prototype.drawImage=function(image,...a){
                if(this.canvas.id==='canvas'&&image.src)painted.push([image.src.split('/').pop(),a[0],a[1]]);
                return draw.apply(this,[image,...a]);
              };
              const native=CanvasRenderingContext2D.prototype.fillText;
              CanvasRenderingContext2D.prototype.fillText=function(text,...a){
                if(this.canvas.id==='canvas')words.push(text);
                return native.call(this,text,...a);
              };
            })()""")
            errors=[]
            page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto(f'http://127.0.0.1:{server.server_port}/index.html',wait_until='networkidle')
            page.evaluate("""async ({count,effect,palette})=>{
              await document.fonts.load('18px pixel');
              await Promise.all(['presentes','mesa-presentes','estiramientos','estiramientos-utiles','mesa-santos-v1'].map(async name=>{
                const image=new Image();image.src='assets/sprites/'+name+'.png';await image.decode();
              }));
              const shuffle=TimerCore.shuffle;
              TimerCore.shuffle=items=>items.includes('diagonal')?items.map(()=>effect):shuffle(items);
              const plan=TimerCore.plan;
              TimerCore.plan=(...args)=>plan(...args).map(v=>Object.assign(v,{effect,palette,saint:'jose'}));
              document.querySelector('#openAttendance').click();
              const tiles=[...document.querySelectorAll('#attendanceOptions button')];
              [7,0,1,2,3,4,5].slice(0,count).forEach(id=>tiles[id].click());
              document.querySelector('#closeAttendance').click();
              document.querySelector('#start').click();
              demoClock=10100;nextFrame();
            }""",{'count':count,'effect':effect,'palette':palette})
            def frame(time):
                data=page.evaluate("""ms=>{
                   painted=[];words=[];demoClock=10100+ms;nextFrame();
                   return {png:document.getElementById('canvas').toDataURL().split(',')[1],painted,words};
                }""",time)
                return b64decode(data['png']),data['painted'],data['words']
            glyph_is_visible=False
            alvi_still=True
            for i in range(45):
                data,actors,_=frame((i+1)*70)
                glyph_is_visible|=any(name=='presentes.png' and y==96 for name,x,y in actors)
                alvi_still&=all(y==0 for name,x,y in actors if name=='presentes.png' and x==192)
                if effect=='snow':encoder.stdin.write(data)
            assert glyph_is_visible and alvi_still,(effect,glyph_is_visible,alvi_still)
            frame(4000)
            page.evaluate('PomodoroHistory.dismissRating()')
            stretched=False
            for i in range(98):
                pos=4200+i*129
                data,actors,_=frame(pos)
                stretched|=any(name=='estiramientos.png' for name,x,y in actors)
                assert all(y==0 for name,x,y in actors if name=='presentes.png')
                if i==39:
                    rgb=Image.open(BytesIO(data)).convert('RGB')
                    assert rgb.size==(1280,720) and rgb.getcolors(18) is None
                    Path('/tmp',f'pomodoro-efecto-{effect}.png').write_bytes(data)
                encoder.stdin.write(data)
            end,_,words=frame(17033)
            assert '00:00' in words and stretched,(effect,stretched,words)
            if effect=='cortinas':
                final=Image.open(BytesIO(end)).convert('RGB')
                left=640 if count==2 else 0
                center=(left+1280)//2
                assert final.getpixel((left+6,4))==final.getpixel((center,4))==final.getpixel((1274,4))
                assert rgb.getpixel((left+6,4))!=rgb.getpixel((center,4))
            for _ in range(8):encoder.stdin.write(end)
            assert page.evaluate('[...demoEffects]') == [effect], (effect,page.evaluate('[...demoEffects]'))
            assert not errors,(effect,errors)
            print(effect,count,'escritura, estiramiento y final correctos',flush=True)
            page.close()
        encoder.stdin.close()
        assert encoder.wait()==0
    browser.close()
print(dest)
