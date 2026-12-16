from os import environ
import re
from urllib.parse import urlsplit
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

url=environ.get('POMODORO_TEST_URL','http://127.0.0.1:8798')
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/google-chrome')
    tv=browser.new_page(viewport={'width':1280,'height':720})
    tv.set_default_timeout(9000)
    errors=[]
    tv.on('pageerror',lambda err:errors.append(str(err)))
    tv.add_init_script("""window.demoTime=100;
      Object.defineProperty(performance,'now',{value:()=>demoTime});
      const native=CanvasRenderingContext2D.prototype.drawImage;
      window.lunchSeats=new Set();
      CanvasRenderingContext2D.prototype.drawImage=function(im,...args){
        if(this.canvas.id==='canvas'&&im.src?.endsWith('/almuerzo.png')&&args[3]===96)lunchSeats.add(args[0]/96);
        return native.call(this,im,...args);
      };""")
    tv.goto(url+'/tv')
    qr=tv.locator('#musicHud img')
    expect(qr).to_be_visible()
    data=qr.get_attribute('src')
    import base64
    from PIL import Image
    from io import BytesIO
    import shutil
    import subprocess
    import tempfile
    with tempfile.TemporaryDirectory() as work:
        code=Path(work)/'qr.png'
        code.write_bytes(base64.b64decode(data.split(',')[1]))
        if shutil.which('zbarimg'):
            phone_url=subprocess.check_output(['zbarimg','--quiet','--raw',str(code)],stderr=subprocess.DEVNULL,text=True).strip()
        else:
            # In demo mode, inspect the link used to generate the image.
            phone_url=tv.frames[-1].evaluate('window.demoPhoneUrl')
        assert urlsplit(phone_url).path=='/phone' and urlsplit(phone_url).port==urlsplit(url).port
        assert Image.open(code).size==(288,288)
    phones=[browser.new_page(viewport={'width':390,'height':800}) for _ in range(2)]
    for phone in phones:phone.goto(phone_url)
    def search(phone,query):
        phone.get_by_role('searchbox').fill(query)
        phone.get_by_role('button',name='Buscar',exact=True).click()
        expect(phone.get_by_role('button',name='Agregar a la cola').first).to_be_visible()
    search(phones[0],'Soda Stereo')
    phones[0].get_by_role('button',name='Agregar a la cola').first.click()
    expect(tv.locator('#musicTitle')).to_contain_text('Soda Stereo')
    tv.locator('#openAttendance').click()
    for name in ('Gonza','Juanpe'): tv.get_by_role('button',name=name,exact=True).click()
    tv.locator('#closeAttendance').click()
    tv.locator('#start').focus()
    tv.keyboard.press('ArrowDown')
    tv.keyboard.press('ArrowDown')
    expect(tv.locator('#startLunch')).to_be_focused()
    tv.keyboard.press('Enter')
    expect(tv.locator('#finishLunch')).to_be_focused()
    tv.wait_for_function('lunchSeats.size===2')
    bridge=tv.frames[-1]
    bridge.evaluate('window.__ignoreAutoplay=true')
    phones[0].get_by_role('button',name='Continuar escuchando').click(timeout=7000)
    confirm=tv.frame_locator('#musicPlayer').get_by_role('button',name='Reproducir')
    expect(confirm).to_be_visible()
    bridge.evaluate('window.__ignoreAutoplay=false')
    tv.keyboard.press('ArrowUp')
    expect(tv.locator('#musicTransport').get_by_role('button',name='Reproducir')).to_be_focused()
    tv.keyboard.press('Enter')
    expect(confirm).to_be_focused()
    tv.keyboard.press('Enter')
    tv.wait_for_function('RestMusic.active()')
    assert tv.locator('#musicPlayer').bounding_box()['width']==200
    tv.screenshot(path=Path.home()/'Downloads'/'Pomodoro - Música compacta.png')
    expect(qr).to_be_visible()
    search(phones[1],'Cerati')
    phones[1].get_by_role('button',name='Agregar a la cola').last.click()
    expect(phones[0].locator('#queue')).to_contain_text('Cerati')
    expect(tv.locator('#musicTitle')).to_contain_text('Soda Stereo')
    tv.locator('#finishLunch').focus()
    tv.keyboard.press('ArrowUp')
    expect(tv.locator('#musicTransport').get_by_role('button',name='Pausar')).to_be_focused()
    tv.keyboard.press('Enter')
    tv.wait_for_function('!RestMusic.active()')
    tv.keyboard.press('ArrowRight')
    expect(tv.locator('#musicTransport').get_by_role('button',name='Siguiente')).to_be_focused()
    tv.keyboard.press('Enter')
    expect(tv.locator('#musicTitle')).to_contain_text('Cerati')
    assert not tv.evaluate('RestMusic.active()')
    tv.keyboard.press('ArrowDown')
    expect(tv.locator('#finishLunch')).to_be_focused()
    tv.evaluate('demoTime+=12100')
    tv.locator('#finishLunch').focus()
    tv.keyboard.press('Enter')
    expect(tv.locator('#message')).to_have_text('Almuerzo · 00:12')
    expect(qr).to_be_visible()
    assert qr.get_attribute('src')==data
    tv.wait_for_function('!RestMusic.active()')
    tv.locator('#openAttendance').click()
    for name in ('Gonza','Juanpe'):
        tv.get_by_role('button',name=re.compile(f'^{name}, lugar')).click()
    tv.locator('#closeAttendance').click()
    tv.evaluate('PomodoroDebug.startRest(2,600);demoTime+=14000;lunchSeats.clear()')
    before=tv.evaluate('PomodoroDebug.state().stage')
    assert tv.evaluate('PomodoroDebug.state().bgPaused!==false && !PomodoroDebug.state().bufActive')
    tv.locator('#pause').focus()
    assert tv.locator('#controls #musicTransport').count()==0
    tv.keyboard.press('ArrowUp')
    expect(tv.locator('#musicTransport').get_by_role('button',name='Reproducir')).to_be_focused()
    assert tv.evaluate('PomodoroDebug.state().stage.remaining')==before['remaining']
    expect(tv.locator('#musicTransport')).to_be_hidden(timeout=6500)
    expect(tv.locator('#pause')).to_be_focused()
    for _ in range(2):tv.keyboard.press('ArrowRight')
    expect(tv.locator('#editAttendance')).to_be_focused()
    tv.keyboard.press('ArrowRight')
    expect(tv.locator('#addRest')).to_be_focused()
    tv.keyboard.press('Enter')
    assert tv.evaluate('PomodoroDebug.state().stage.remaining')==before['remaining']+300
    before=tv.evaluate('PomodoroDebug.state().stage')
    tv.keyboard.press('ArrowRight')
    expect(tv.locator('#lunchFromPlayer')).to_be_focused()
    tv.keyboard.press('Enter')
    tv.wait_for_function('lunchSeats.size===8')
    tv.evaluate('demoTime+=14000')
    tv.keyboard.press('Enter')
    after=tv.evaluate('PomodoroDebug.state().stage')
    assert after['round']==1 and after['remaining']==before['remaining']
    assert not tv.evaluate('PomodoroDebug.state().paused')
    expect(tv.locator('#lunchResult')).to_have_text('Almuerzo · 00:14')
    tv.locator('#pause').click()
    tv.evaluate("document.getElementById('lunchFromPlayer').click()")
    tv.evaluate('demoTime+=5000')
    tv.keyboard.press('Enter')
    assert tv.evaluate('PomodoroDebug.state().paused')
    assert not errors,errors
    browser.close()
    print('Almuerzo, focos del control, 2 y 8 presentes, QR, cola y reanudación verificados.')
