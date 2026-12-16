#!/usr/bin/env python3
"""Pruebas de extremo a extremo del Pomodoro Samsung en Chrome real (sin pantalla), con tiempos reales.
Uso: python3 e2e/run.py   (desde samsung-tv/). Necesita playwright (python) y /usr/bin/google-chrome."""
import http.server, threading, os, sys, time, json, functools
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a, **k): pass
Handler = functools.partial(H, directory=ROOT)
class Quiet(http.server.ThreadingHTTPServer):
    pass
srv = Quiet(('127.0.0.1', 0), Handler)
PORT = srv.server_address[1]
threading.Thread(target=srv.serve_forever, daemon=True).start()

results = []
def check(name, cond, detail=''):
    results.append((name, bool(cond), detail))
    print(('PASS ' if cond else 'FAIL ') + name + ((' :: ' + str(detail)) if (detail and not cond) else ''))

ARROW = {'up': 'ArrowUp', 'down': 'ArrowDown', 'left': 'ArrowLeft', 'right': 'ArrowRight'}

def st(page):
    return page.evaluate('window.PomodoroDebug.state()')

def setcfg(page, fm=0, fs=3, rm=0, rs=3, rounds=2):
    page.evaluate('''([fm,fs,rm,rs,r])=>{const set=(id,v)=>{document.getElementById(id).value=String(v)};
      set('focusMin',fm);set('focusSec',fs);set('restMin',rm);set('restSec',rs);set('rounds',r);}''', [fm, fs, rm, rs, rounds])

def start(page, skip_countdown=True):
    page.focus('#start')
    page.keyboard.press('Enter')
    page.wait_for_function('document.getElementById("player").hidden===false')
    if skip_countdown:
        page.keyboard.press('ArrowLeft')  # salta la cuenta previa
        page.wait_for_function('window.PomodoroDebug.state().countdown===false', timeout=3000)

def fresh(browser_ctx, errors, url='/index.html'):
    page = browser_ctx.new_page()
    page.on('pageerror', lambda e: errors.append('pageerror: ' + str(e)))
    page.on('console', lambda m: errors.append('console.error: ' + m.text) if m.type == 'error' and 'Failed to load resource' not in m.text else None)
    page.on('requestfailed', lambda r: errors.append('requestfailed: ' + r.url) if 'ERR_ABORTED' not in str(r.failure) and 'WEBAPIS' not in r.url.upper() and ':8799' not in r.url else None)
    page.on('response', lambda r: errors.append('http %d: %s' % (r.status, r.url)) if r.status >= 400 and 'favicon' not in r.url and 'WEBAPIS' not in r.url.upper() else None)
    page.add_init_script('''
      window.__plays=[];const _p=HTMLMediaElement.prototype.play;
      HTMLMediaElement.prototype.play=function(){window.__plays.push((this.src||'').split('/').pop());return _p.apply(this,arguments)};
    ''')
    page.goto('http://127.0.0.1:%d%s' % (PORT, url))
    return page

def wait_stage(page, side, timeout=15000):
    page.wait_for_function('(()=>{const s=window.PomodoroDebug.state().stage;return s&&s.side===%d})()' % side, timeout=timeout)
    if side == 1 and page.locator('#studyRating').is_visible():
        page.locator('#skipStudyRating').click()

def main():
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome', headless=True,
                              args=['--autoplay-policy=no-user-gesture-required', '--no-sandbox', '--disable-gpu'])
        ctx = b.new_context(viewport={'width': 1920, 'height': 1080})
        errors = []

        # ---- T1 carga limpia
        page = fresh(ctx, errors)
        page.wait_for_timeout(1500)
        check('T1 carga sin errores ni recursos rotos', not errors, errors)
        check('T1 botones de setup presentes', page.evaluate('["start","reroll","bgSetup","testSound"].every(i=>document.getElementById(i))'))
        cue_peaks = page.evaluate('''async () => {
          const context = new AudioContext();
          const cues = ['tick', 'three', 'two', 'one', 'focus', 'rest'];
          const peaks = await Promise.all(cues.map(async key => {
            const response = await fetch('assets/cue-' + key + '.mp3');
            const audio = await context.decodeAudioData(await response.arrayBuffer());
            const samples = audio.getChannelData(0);
            let peak = 0;
            for (const sample of samples) peak = Math.max(peak, Math.abs(sample));
            return peak;
          }));
          await context.close();
          return peaks;
        }''')
        check('T1 los seis avisos contienen señal audible', all(peak > 0.1 for peak in cue_peaks), cue_peaks)

        # ---- T2 selector de fondo en setup + persistencia
        labels = []
        expected = ['Ruido marrón', 'Nolan (focus)', 'Oppenheimer', 'Silencio',
                    'Ruido blanco', 'Lluvia', 'Tormenta', 'Chimenea', 'Arroyo',
                    'Mar', 'Río', 'Bosque', 'Noche de campo', 'Ventilador']
        for _ in expected:
            labels.append(page.inner_text('#bgSetup'))
            page.click('#bgSetup')
        check('T2 selector recorre todos los fondos y vuelve', labels == ['Fondo: ' + label for label in expected] and page.inner_text('#bgSetup') == 'Fondo: Ruido marrón', labels)
        page.click('#bgSetup'); page.click('#bgSetup')  # Oppenheimer
        page.reload(); page.wait_for_timeout(500)
        check('T2 la elección persiste tras recargar', page.inner_text('#bgSetup') == 'Fondo: Oppenheimer' and 'Oppenheimer' in page.inner_text('#bgSetup'))
        page.evaluate('localStorage.setItem("pomodoroBg","5")')
        page.reload()
        check('T2 la lluvia guardada aparece en el selector', page.inner_text('#bgSetup') == 'Fondo: Lluvia')
        google_rain = 'https://www.gstatic.com/voice_delight/sounds/long/rain.mp3'
        # El servidor de pruebas entrega un MP3 local en la URL de Google.
        # La prueba ejercita el reproductor sin depender de acceso externo.
        page.route(google_rain, lambda route: route.fulfill(
            path=os.path.join(ROOT, 'assets', 'brown.mp3'), content_type='audio/mpeg'))
        page.click('#testSound')
        check('T2 la muestra usa la pista de Google', st(page)['bgSrc'] == google_rain, st(page))
        page.wait_for_function('window.PomodoroDebug.state().bgTime > 0.1', timeout=4000)
        page.unroute(google_rain)
        page.evaluate('localStorage.setItem("pomodoroBg","0")'); page.reload(); page.wait_for_timeout(300)

        # ---- T3 Probar sonido (fondo marrón + beeps)
        page.click('#testSound'); page.wait_for_timeout(1800)
        plays = page.evaluate('window.__plays')
        d = st(page)
        check('T3 Probar sonido reproduce un aviso grave y el de arranque', 'cue-three.mp3' in plays and 'cue-focus.mp3' in plays, plays)
        check('T3 Probar sonido reproduce el fondo (avanza currentTime)', d['bgPaused'] is False and d['bgTime'] > 0.5, d)
        page.wait_for_timeout(4200)
        d = st(page)
        check('T3 la prueba se detiene sola', d['bgPaused'] is True, d)

        # ---- T4 sesión completa y +5 min
        setcfg(page, 0, 12, 0, 3, 2)
        start(page)
        d = st(page)
        check('T4 arranca en foco, +5 oculto', d['stage']['side'] == 0 and page.is_hidden('#addRest'), d)
        page.keyboard.press('ArrowUp')
        check('T4 flecha arriba en foco NO suma', st(page)['extra'] == [], st(page))
        wait_stage(page, 1)
        page.wait_for_timeout(300)
        check('T4 +5 visible en descanso', page.is_visible('#addRest'))
        d0 = st(page)
        page.keyboard.press('ArrowUp'); page.wait_for_timeout(200)
        check('T4 flecha arriba deja intacto el descanso', st(page)['extra'] == [], st(page))
        page.focus('#addRest'); page.keyboard.press('Enter'); page.wait_for_timeout(200)
        d1 = st(page)
        check('T4 botón +5 suma 300 s al descanso', d1['extra'][0] == 300 and d1['stage']['round'] == 0, d1)
        check('T4 total sube 300', d1['total'] - d0['total'] == 300, (d0['total'], d1['total']))
        check('T4 duración del descanso sube y reloj no se reinicia', d1['stage']['duration'] == d0['stage']['duration'] + 300 and abs(d1['elapsed'] - d0['elapsed']) < 1, (d0, d1))
        page.focus('#addRest'); page.keyboard.press('Enter'); page.wait_for_timeout(200)
        d2 = st(page)
        check('T4 botón +5 suma otros 300', d2['extra'][0] == 600, d2)
        # pausar y sumar en pausa
        page.focus('#pause'); page.keyboard.press('Enter'); page.wait_for_timeout(200)
        el_p = st(page)['elapsed']
        page.focus('#addRest'); page.keyboard.press('Enter'); page.wait_for_timeout(300)
        d3 = st(page)
        check('T4 +5 en pausa funciona y no avanza el reloj', d3['extra'][0] == 900 and d3['paused'] and abs(d3['elapsed'] - el_p) < 0.3, d3)
        page.focus('#pause'); page.keyboard.press('Enter')
        # adelantar a la ronda 2 y comprobar que su descanso NO está extendido
        page.focus('#forward')
        for _ in range(120):
            d = st(page)
            if not d['running'] or (d['stage'] and d['stage']['round'] == 1): break
            page.keyboard.press('Enter')
        d = st(page)
        check('T4 llegó a ronda 2 saltando el descanso extendido', d['running'] and d['stage'] and d['stage']['round'] == 1, d)
        wait_stage(page, 1, 30000)
        d = st(page)
        check('T4 el descanso de la ronda 2 NO está extendido', d['stage']['duration'] == 3 and d['extra'][0] == 900, d)
        page.focus('#stop'); page.keyboard.press('Enter'); page.wait_for_timeout(200)
        check('T4 Terminar vuelve a setup y frena el fondo', page.is_visible('#setup') and st(page)['bgPaused'] is True and not st(page)['running'])

        # ---- T5 la sesión termina recién tras el descanso extendido (sumar en último descanso)
        setcfg(page, 0, 2, 0, 2, 1)
        start(page)
        wait_stage(page, 1)
        page.focus('#addRest'); page.keyboard.press('Enter')
        page.wait_for_timeout(2600)  # el descanso original (2 s) ya habría terminado
        d = st(page)
        check('T5 con +5 la sesión sigue viva pasado el final original', d['running'] and d['stage'] and d['stage']['side'] == 1, d)
        page.focus('#forward')
        for _ in range(35):
            page.keyboard.press('Enter')
            if not st(page)['running']: break
        page.wait_for_timeout(300)
        check('T5 al llegar al final extendido muestra "completada"', 'completada' in page.inner_text('#message') and page.is_visible('#setup'), page.inner_text('#message'))

        # ---- T6 modos de fondo en sesión
        for idx, (name, srcpart) in enumerate([('Ruido marrón', 'brown'), ('Nolan', 'fondo-nolan'), ('Oppenheimer', 'fondo-oppenheimer')]):
            page.evaluate('localStorage.setItem("pomodoroBg","%d")' % idx); page.reload(); page.wait_for_timeout(300)
            setcfg(page, 0, 20, 0, 20, 1)
            start(page, skip_countdown=False)  # el fondo suena desde la cuenta previa
            page.wait_for_timeout(1500)
            d = st(page)
            check('T6 [%s] suena desde el inicio y avanza' % name, d['running'] and srcpart in (d['bgSrc'] or '') and d['bgPaused'] is False and d['bgTime'] > 0.5, d)
            # pausa frena, continuar reanuda en la misma posición aprox
            page.focus('#pause'); page.keyboard.press('Enter'); page.wait_for_timeout(300)
            dp = st(page)
            check('T6 [%s] pausa detiene el fondo' % name, dp['bgPaused'] is True, dp)
            page.keyboard.press('Enter'); page.wait_for_timeout(800)
            dr = st(page)
            check('T6 [%s] continuar reanuda el fondo desde donde estaba' % name, dr['bgPaused'] is False and dr['bgTime'] >= dp['bgTime'], (dp['bgTime'], dr['bgTime']))
            page.focus('#stop'); page.keyboard.press('Enter')
        # cambiar de fondo en vivo con el botón del reproductor
        page.evaluate('localStorage.setItem("pomodoroBg","0")'); page.reload(); page.wait_for_timeout(300)
        setcfg(page, 0, 30, 0, 30, 1); start(page)
        seen = []
        for _ in range(3):
            page.keyboard.press('ArrowDown')   # foco al botón Fondo
            page.keyboard.press('Enter'); page.wait_for_timeout(700)
            d = st(page); seen.append((page.inner_text('#muteNoise'), (d['bgSrc'] or '').split('/')[-1], d['bgPaused']))
        okseq = (seen[0][0] == 'Fondo: Nolan (focus)' and 'nolan' in seen[0][1] and seen[0][2] is False and
                 seen[1][0] == 'Fondo: Oppenheimer' and 'oppenheimer' in seen[1][1] and seen[1][2] is False and
                 seen[2][0] == 'Fondo: Silencio' and seen[2][2] is True)
        check('T6 rotar fondos en vivo: marrón→Nolan→Oppenheimer→Silencio', okseq, seen)
        page.focus('#stop'); page.keyboard.press('Enter')
        page.evaluate('localStorage.setItem("pomodoroBg","0")'); page.reload()
        setcfg(page, 0, 30, 0, 30, 1); start(page)
        # Cambiar el fondo en pausa difiere la reproducción hasta continuar.
        page.focus('#pause'); page.keyboard.press('Enter'); page.wait_for_timeout(200)
        page.focus('#muteNoise'); page.keyboard.press('Enter'); page.wait_for_timeout(300)
        check('T6 cambiar fondo en pausa no reproduce', st(page)['bgPaused'] is True, st(page))
        page.focus('#pause'); page.keyboard.press('Enter'); page.wait_for_timeout(700)
        check('T6 continuar reproduce el fondo elegido en pausa', st(page)['bgPaused'] is False and 'nolan' in (st(page)['bgSrc'] or ''), st(page))
        page.focus('#stop'); page.keyboard.press('Enter')

        # ---- T7 tics de cuenta final y melodía al empezar el descanso
        page.evaluate('localStorage.setItem("pomodoroBg","3")'); page.reload(); page.wait_for_timeout(300)
        setcfg(page, 0, 12, 0, 12, 1)
        start(page)
        page.evaluate('window.__plays.length=0')
        wait_stage(page, 1, 20000); page.wait_for_timeout(250)
        plays = page.evaluate('window.__plays')
        cues = [src for src in plays if src.startswith('cue-')]
        check('T7 diez tics al final de foco y melodía al pasar a descanso', cues == ['cue-tick.mp3'] * 10 + ['cue-rest.mp3'], cues)
        page.focus('#stop'); page.keyboard.press('Enter')

        # ---- T8 todos los efectos/paletas/santos dibujan sin error y sin pantalla vacía
        errors.clear()
        page.evaluate('localStorage.setItem("pomodoroBg","3")'); page.reload(); page.wait_for_timeout(300)
        setcfg(page, 0, 2, 0, 2, 12)
        start(page)
        page.focus('#forward')
        stages = set(); blank = 0
        for i in range(24):
            page.keyboard.press('Enter'); page.wait_for_timeout(120)
            s = st(page)
            if s['stage']: stages.add(s['stage']['index'])
            px = page.evaluate('''(()=>{const c=document.getElementById("canvas"),x=c.getContext("2d");const d=x.getImageData(0,0,1280,720).data;let n=0;for(let i=0;i<d.length;i+=4000)if(d[i]||d[i+1]||d[i+2])n++;return n})()''')
            if px < 50: blank += 1
        check('T8 recorrió muchas etapas sin errores de JS', not [e for e in errors if 'pageerror' in e], errors)
        check('T8 el canvas nunca queda vacío', blank == 0, blank)
        page.focus('#stop'); page.keyboard.press('Enter')

        # ---- T9 reinicios consecutivos y extra se resetea
        for k in range(3):
            setcfg(page, 0, 2, 0, 2, 1); start(page); wait_stage(page, 1)
            page.focus('#addRest'); page.keyboard.press('Enter'); page.wait_for_timeout(100)
            ex = st(page)['extra']
            page.focus('#stop'); page.keyboard.press('Enter'); page.wait_for_timeout(100)
        setcfg(page, 0, 2, 0, 2, 1); start(page)
        check('T9 tras reiniciar el extra vuelve a vacío', st(page)['extra'] == [] and st(page)['total'] == 4, st(page))
        page.focus('#stop'); page.keyboard.press('Enter')

        # ---- T10 spam de interacciones
        errors.clear()
        setcfg(page, 0, 5, 0, 5, 2); start(page); wait_stage(page, 1)
        page.wait_for_function('!document.querySelector("#addRest").hidden')
        if page.is_visible('#studyRating'):
            page.click('#skipStudyRating')
        page.focus('#addRest')
        for _ in range(25): page.keyboard.press('Enter')
        page.focus('#pause')
        for _ in range(10): page.keyboard.press('Enter')
        page.focus('#muteNoise')
        for _ in range(9): page.keyboard.press('Enter')
        for _ in range(5): page.keyboard.press('ArrowLeft')
        d = st(page)
        check('T10 spam: 25 pulsaciones de +5 quedan topadas en 7200 s (2 h)', d['extra'] == [7200], d)
        check('T10 spam: sin errores de JS', not [e for e in errors if 'pageerror' in e], errors)
        page.focus('#stop'); page.keyboard.press('Enter')

        # ---- T11 layout de controles en descanso (1920x1080): nada se superpone ni se sale
        setcfg(page, 0, 3, 5, 0, 1); start(page); wait_stage(page, 1)
        page.keyboard.press('ArrowRight')  # mostrar controles
        page.evaluate('localStorage.setItem("pomodoroBg","2")')
        page.wait_for_timeout(400)
        rects = page.evaluate('''[...document.querySelectorAll("#controls button")].filter(b=>!b.hidden).map(b=>{const r=b.getBoundingClientRect();return {id:b.id,l:r.left,r:r.right,t:r.top,b:r.bottom}})''')
        overlap = [(a['id'], c['id']) for i, a in enumerate(rects) for c in rects[i+1:] if a['l'] < c['r'] and c['l'] < a['r'] and a['t'] < c['b'] and c['t'] < a['b']]
        inside = all(r['l'] >= 0 and r['r'] <= 1920 and r['b'] <= 1080 for r in rects)
        check('T11 controles del descanso sin superposición', not overlap, (overlap, rects))
        check('T11 controles dentro de la pantalla', inside, rects)
        page.screenshot(path=os.path.join(ROOT, 'e2e', 'controles-descanso.png'))
        page.focus('#stop'); page.keyboard.press('Enter')
        page.screenshot(path=os.path.join(ROOT, 'e2e', 'setup.png'))
        rects = page.evaluate('''[...document.querySelectorAll("#setup .actions button")].map(b=>{const r=b.getBoundingClientRect();return {id:b.id,l:r.left,r:r.right}})''')
        check('T11 botones del setup dentro de la pantalla', all(r['r'] <= 1920 and r['l'] >= 0 for r in rects), rects)

        # ---- T12 Atrás (tecla 10009) sale de sesión, y con cuenta previa la salta
        setcfg(page, 0, 20, 0, 20, 1); start(page, skip_countdown=False)
        page.keyboard.press('Escape'); page.wait_for_timeout(200)
        check('T12 Back durante la cuenta previa la salta', st(page)['running'] and not st(page)['countdown'])
        page.keyboard.press('Escape'); page.wait_for_timeout(200)
        check('T12 Back en sesión la termina', not st(page)['running'] and page.is_visible('#setup'))


        # ---- T13 pausa durante la cuenta previa la congela; +10 la acorta; etapa corta sin doble beep
        setcfg(page, 0, 5, 0, 5, 1)
        start(page, skip_countdown=False)
        page.wait_for_timeout(2200)
        page.focus('#pause'); page.keyboard.press('Enter'); page.wait_for_timeout(9000)
        check('T13 en pausa la cuenta previa no vence', st(page)['countdown'] and st(page)['paused'], st(page))
        page.keyboard.press('Enter'); page.wait_for_timeout(500)
        check('T13 al continuar la cuenta sigue (no arranca de golpe)', st(page)['countdown'], st(page))
        page.focus('#forward'); page.keyboard.press('Enter'); page.wait_for_timeout(1500)
        check('T13 +10 s en cuenta previa la acorta', not st(page)['countdown'], st(page))
        page.evaluate('window.__plays.length=0')
        wait_stage(page, 1, 8000); page.wait_for_timeout(150)
        plays = page.evaluate('window.__plays')
        check('T13 etapa de 5 s: sin beeps simultáneos al cambiar', plays.count('cue-rest.mp3') == 1 and 'cue-focus.mp3' not in plays, plays)
        page.focus('#stop'); page.keyboard.press('Enter')


        # ---- T14 motores de audio
        errors.clear()
        page.evaluate('localStorage.setItem("pomodoroBg","0")'); page.reload(); page.wait_for_timeout(600)
        labels = []
        for _ in range(3):
            labels.append(page.inner_text('#engineSetup')); page.click('#engineSetup')
        check('T14 el selector de motor rota html5→webaudio→avplay→html5', labels == ['Motor: HTML5 <audio>', 'Motor: WebAudio', 'Motor: AVPlay (Samsung)'] and page.inner_text('#engineSetup') == 'Motor: HTML5 <audio>', labels)
        page.click('#engineSetup')  # webaudio
        setcfg(page, 0, 20, 0, 20, 1); start(page)
        page.wait_for_timeout(1200)
        d = st(page)
        check('T14 WebAudio: ruido marrón suena por buffer, no por <audio>', d['engine'] == 'webaudio' and d['bufActive'] and d['bgPaused'] in (None, True), d)
        page.focus('#pause'); page.keyboard.press('Enter'); page.wait_for_timeout(200)
        check('T14 WebAudio: pausa lo detiene', not st(page)['bufActive'], st(page))
        page.keyboard.press('Enter'); page.wait_for_timeout(300)
        check('T14 WebAudio: continuar lo reanuda', st(page)['bufActive'], st(page))
        page.keyboard.press('ArrowDown'); page.keyboard.press('Enter'); page.wait_for_timeout(700)
        d = st(page)
        check('T14 WebAudio: música larga cae a <audio> sin romper', d['bgIndex'] == 1 and d['bgPaused'] is False and not d['bufActive'], d)
        page.focus('#stop'); page.keyboard.press('Enter'); page.wait_for_timeout(200)
        check('T14 WebAudio: Terminar frena todo', not st(page)['bufActive'] and st(page)['bgPaused'] is True, st(page))
        page.click('#engineSetup')  # avplay (no existe en Chrome: debe avisar y no romper)
        setcfg(page, 0, 5, 0, 5, 1); start(page); page.wait_for_timeout(1000)
        page.focus('#pause'); page.keyboard.press('Enter'); page.keyboard.press('Enter'); page.wait_for_timeout(300)
        page.focus('#stop'); page.keyboard.press('Enter'); page.wait_for_timeout(200)
        d = st(page)
        check('T14 AVPlay sin API: avisa en pantalla y no hay errores de JS', 'AVPlay' in (d['diag'] or '') and not [e for e in errors if 'pageerror' in e], (d['diag'], errors))
        page.click('#engineSetup')  # html5 de nuevo
        page.evaluate('localStorage.removeItem("pomodoroEngine")')


        # ---- T15 el descanso final empieza con melodía y termina en silencio
        setcfg(page, 0, 3, 0, 2, 1); start(page)
        page.evaluate('window.__plays.length=0')
        page.wait_for_function('document.getElementById("setup").hidden===false', timeout=12000); page.wait_for_timeout(300)
        plays = page.evaluate('window.__plays')
        cues = [src for src in plays if src.startswith('cue-')]
        check('T15 descanso final: una melodía y cierre silencioso', cues == ['cue-tick.mp3', 'cue-tick.mp3', 'cue-rest.mp3'], cues)

        b.close()

    fails = [r for r in results if not r[1]]
    print('\n%d pruebas, %d fallas' % (len(results), len(fails)))
    sys.exit(1 if fails else 0)

main()
