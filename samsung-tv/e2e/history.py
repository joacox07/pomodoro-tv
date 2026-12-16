"""Verify the TV study journal in Chrome, without waiting for a timer session."""

from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from playwright.sync_api import expect, sync_playwright


class SilentHandler(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def verify(page, url):
    page.goto(url)
    history = page.locator("#studyHistory")
    rating = page.locator("#studyRating")
    open_history = page.get_by_role("button", name="Historial y estadísticas")
    expect(open_history).to_be_visible(timeout=1500)
    expect(rating).to_be_hidden()

    open_history.focus()
    page.keyboard.press("Enter")
    expect(history).to_be_visible()
    expect(history).to_contain_text("Todavía no hay sesiones guardadas")
    page.keyboard.press("Escape")
    expect(open_history).to_be_focused()

    page.evaluate("""() => {
      document.getElementById('setup').hidden = true;
      document.getElementById('player').hidden = false;
      document.getElementById('pause').focus();
      const journal = window.PomodoroHistory;
      journal.beginSession();
      journal.record({
        focus: 1500, rest: 300, rounds: 4, focusSeconds: 1400, completedRounds: 1,
        startedAt: new Date(2026, 11, 7, 17).getTime(), completed: false,
        inProgress: true, background: 'Lluvia'
      });
      journal.offerRating(1);
    }""")
    expect(rating).to_be_visible()
    expect(page.locator("#player")).to_be_visible()
    expect(page.get_by_role("button", name="3 de 5")).to_be_focused()
    page.keyboard.press("ArrowRight")
    expect(page.get_by_role("button", name="4 de 5")).to_be_focused()
    page.keyboard.press("Enter")
    expect(rating.get_by_role("button", name="Silencio")).to_be_visible()
    expect(rating.get_by_role("button", name="Ruido", exact=True)).to_be_visible()
    assert page.evaluate("JSON.parse(localStorage.pomodoroStudyHistory)[0].ratings[1]") == 4
    expect(rating.get_by_role("button", name="Ruido", exact=True)).to_be_focused()
    page.keyboard.press("ArrowRight")
    expect(rating.get_by_role("button", name="Mucha charla")).to_be_focused()
    rating.get_by_role("button", name="Buena concentración").click()
    expect(rating.get_by_role("button", name="Buena concentración")).to_have_attribute("aria-pressed", "true")
    for reason in ["Ruido", "Silencio", "Ruido"]:
        rating.locator(f'[data-reason="{reason}"]').click()
    assert page.evaluate("JSON.parse(localStorage.pomodoroStudyHistory)[0].reasons[1]") == ["Buena concentración", "Silencio"]
    rating.locator("#skipStudyReason").click()
    expect(rating).to_be_hidden()
    expect(page.locator("#pause")).to_be_focused()

    page.evaluate("window.PomodoroHistory.offerRating(1)")
    expect(rating).to_be_hidden()
    page.evaluate("window.PomodoroHistory.offerRating(2)")
    page.keyboard.press("ArrowLeft")
    page.keyboard.press("Enter")
    expect(rating.get_by_role("button", name="Ruido", exact=True)).to_be_visible()
    rating.locator("#skipStudyReason").click()
    expect(rating).to_be_hidden()

    page.reload()
    open_history.click()
    expect(history).to_contain_text("Parcial")
    expect(history).to_contain_text("Ronda 1 4/5 (Buena concentración, Silencio)")
    expect(history).to_contain_text("Ronda 2 2/5")
    expect(history).to_contain_text("Motivos más frecuentes · Buena concentración (1)")
    page.keyboard.press("Escape")

    page.evaluate("""window.PomodoroHistory.record({
      focus: 1500, rest: 300, rounds: 4, focusSeconds: 5400, completedRounds: 4,
      startedAt: new Date(2026, 11, 7, 17).getTime(), completed: true, background: 'Lluvia'
    })""")
    page.evaluate("""window.PomodoroHistory.record({
      focus: 900, rest: 300, rounds: 2, focusSeconds: 35, completedRounds: 0,
      startedAt: new Date(2026, 11, 7, 19).getTime(), completed: false, background: 'Silencio'
    })""")
    expect(rating).to_be_hidden()
    page.reload()

    open_history.focus()
    page.keyboard.press("Enter")
    expect(history).to_contain_text("2 sesiones")
    expect(history).to_contain_text("1 h 30 min 35 s de foco")
    expect(history).to_contain_text("4 bloques")
    expect(history).to_contain_text("3/5 promedio")
    expect(history).to_contain_text("35 s de foco")
    expect(history).to_contain_text("Interrumpida")
    expect(history).to_contain_text("Completada")
    expect(history).to_contain_text("Ronda 1 4/5 (Buena concentración, Silencio)")
    expect(history).to_contain_text("Lluvia")
    page.keyboard.press("Escape")
    expect(open_history).to_be_focused()


def verify_attendees(page, url):
    page.add_init_script("""(() => {
      let t=100;
      Object.defineProperty(performance, 'now', {value: () => t});
      window.requestAnimationFrame = callback => { window.frame = callback; };
      window.advance = clock => { t=clock; window.frame(); };
      if (!localStorage.getItem('pomodoroBg')) localStorage.setItem('pomodoroBg', '3');
    })()""")
    page.goto(url)
    page.locator('#openAttendance').click()
    people=page.locator('#attendanceOptions button')
    people.get_by_text('Camscaner', exact=True).click()
    people.get_by_text('Alvi', exact=True).click()
    page.locator('#closeAttendance').click()
    page.evaluate("""() => {
      const cfg={focusMin:'0',focusSec:'3',restMin:'0',restSec:'5',rounds:'1'};
      for(const id in cfg) document.getElementById(id).value=cfg[id];
      document.getElementById('start').click();
      advance(10100);
      advance(13100);
    }""")
    expect(page.locator('#studyRating')).to_be_visible()
    assert page.evaluate('JSON.parse(localStorage.pomodoroStudyHistory)[0].attendees') == [5, 2]
    expect(page.locator('#studyRatingGroup')).to_contain_text('Camscaner, Alvi')
    page.get_by_role('button', name='4 de 5').click()
    page.get_by_role('button', name='Buena concentración').click()
    page.locator('#skipStudyReason').click()
    page.evaluate('advance(18100)')
    expect(page.locator('#player')).to_be_visible()
    page.evaluate('advance(18300)')
    expect(page.locator('#setup')).to_be_visible()
    page.locator('#openAttendance').click()
    people.get_by_text('Camscaner', exact=True).click()
    people.get_by_text('Alvi', exact=True).click()
    people.get_by_text('Juanpe', exact=True).click()
    page.locator('#closeAttendance').click()
    page.evaluate("""() => {
      document.getElementById('start').click();
      advance(28300);
      advance(31300);
    }""")
    page.get_by_role('button', name='2 de 5').click()
    page.get_by_role('button', name='Mucha charla').click()
    page.locator('#skipStudyReason').click()
    page.evaluate('advance(36500)')
    page.reload()
    expect(page.locator('#focusSec')).to_have_attribute('value', '3')
    expect(page.locator('#restSec')).to_have_attribute('value', '5')
    expect(page.locator('#rounds')).to_have_attribute('value', '1')
    expect(page.locator('#bgSetup')).to_contain_text('Silencio')
    page.locator('#restSec').click()
    page.keyboard.press('ArrowRight')
    page.reload()
    expect(page.locator('#restSec')).to_have_attribute('value', '6')
    page.locator('#openHistory').click()
    history=page.locator('#studyHistory')
    expect(history).to_contain_text('2 sesiones')
    expect(history).to_contain_text('3/5 promedio')
    page.locator('[data-study-person="5"]').click()
    expect(history).to_contain_text('1 sesión')
    expect(history).to_contain_text('4/5 promedio')
    assert page.locator('#studySessions li').count() == 1
    expect(page.locator('#studySessions .study-entry-people')).to_contain_text('Camscaner')
    expect(page.locator('#studySessions .study-entry-people')).to_contain_text('Alvi')
    expect(page.locator('#studySessions li')).to_contain_text('Buena concentración')
    page.keyboard.press('ArrowLeft')
    expect(page.locator('[data-study-person="4"]')).to_be_focused()
    history.get_by_role('button', name='Juanpe').click()
    expect(page.locator('#studySessions .study-entry-people')).to_contain_text('Juanpe')
    expect(history).to_contain_text('2/5 promedio')
    expect(page.locator('#studySessions li')).to_contain_text('Mucha charla')
    expect(page.locator('#studySessions .study-entry-people')).not_to_contain_text('Camscaner')


def verify_resume(page, url):
    page.add_init_script("""(() => {
      let t=100;
      Object.defineProperty(performance, 'now', {value: () => t});
      window.requestAnimationFrame = callback => { window.frame = callback; };
      window.advance = clock => { t=clock; window.frame(); };
      if (!localStorage.getItem('pomodoroBg')) localStorage.setItem('pomodoroBg', '3');
    })()""")
    page.goto(url)
    page.evaluate("""() => {
      const values={focusMin:0,focusSec:30,restMin:0,restSec:15,rounds:1};
      for (const id in values) document.getElementById(id).value=String(values[id]);
      localStorage.pomodoroPresentes='[2]';
      document.getElementById('start').click();
      advance(10100);
      advance(12100);
      document.getElementById('pause').click();
      document.getElementById('forward').click();
    }""")
    page.reload()
    expect(page.locator('#resumeSaved')).to_be_focused()
    page.keyboard.press('ArrowRight')
    expect(page.locator('#discardSaved')).to_be_focused()
    page.keyboard.press('ArrowLeft')
    page.keyboard.press('Enter')
    assert page.evaluate('PomodoroDebug.state().elapsed') == 12
    page.locator('#editAttendance').click()
    expect(page.locator('#attendanceOptions button[aria-pressed=true]')).to_have_count(0)
    page.locator('#attendanceOptions').get_by_text('Alvi', exact=True).click()
    page.locator('#closeAttendance').click()
    page.locator('#stop').click()
    assert page.evaluate('JSON.parse(localStorage.pomodoroStudyHistory)[0].focusSeconds') == 2
    assert page.evaluate('localStorage.getItem("pomodoroResumeSnapshot")') is None
    page.evaluate("""() => {
      document.getElementById('start').click();
      advance(10100);
      advance(30100);
      document.getElementById('forward').click();
    }""")
    assert page.evaluate('PomodoroCathedral.progress().blocks') == 0
    page.evaluate("""() => {
      document.getElementById('stop').click();
      document.getElementById('start').click();
      advance(40100);
      advance(70100);
    }""")
    assert page.evaluate('PomodoroCathedral.progress().blocks') == 1
    page.evaluate("""() => {
      document.getElementById('skipStudyRating').click();
      document.getElementById('rewind').click();
      advance(80100);
    }""")
    assert page.evaluate('PomodoroCathedral.progress().blocks') == 1

    page.evaluate("for (let i=1;i<20;i++) PomodoroCathedral.recordFocusBlock('test:'+i)")
    page.locator('#stop').click()
    page.locator('#openHistory').click()
    expect(page.locator('#cathedralImage')).to_have_attribute('src', 'assets/catedral/gotica/e9.webp')
    expect(page.locator('#cathedralStatus')).to_contain_text('Completa')
    expect(page.locator('#basilicaStatus')).to_have_text('0 de 20 bloques de foco')
    page.evaluate("for (let i=20;i<=42;i++) PomodoroCathedral.recordFocusBlock('test:'+i)")
    page.reload()
    page.locator('#openHistory').click()
    assert page.evaluate('PomodoroCathedral.progress()') == {'blocks': 40, 'done': 1}
    expect(page.locator('#cathedralImage')).to_have_attribute('src', 'assets/catedral/gotica/e9.webp')
    expect(page.locator('#basilicaImage')).to_have_attribute('src', 'assets/catedral/basilica/e8.webp')
    expect(page.locator('#basilicaStatus')).to_contain_text('Completa')



def verify_statistics_navigation(page, url):
    page.goto(url)
    page.locator('#openHistory').click()
    page.keyboard.press('ArrowRight')
    expect(page.locator('#studyTab')).to_be_focused()
    page.keyboard.press('ArrowRight')
    expect(page.locator('#activitiesTab')).to_be_focused()
    page.keyboard.press('Enter')
    expect(page.locator('#lunchStatistics')).to_be_visible()
    expect(page.locator('#studySessions')).to_be_hidden()
    page.keyboard.press('ArrowRight')
    expect(page.locator('#cathedralTab')).to_be_focused()
    page.keyboard.press('Enter')
    page.keyboard.press('ArrowDown')
    expect(page.locator('#watchGothic')).to_be_focused()
    page.keyboard.press('Enter')
    expect(page.locator('#constructionCanvas')).to_be_visible()
    expect(page.locator('#constructionAction')).to_have_text('Saltar')
    page.wait_for_function('document.getElementById("constructionMeter").value > 0.05')
    page.keyboard.press('Enter')
    expect(page.locator('#constructionAction')).to_have_text('Repetir')
    assert page.evaluate('PomodoroCathedral.progress().blocks') == 0
    page.keyboard.press('Escape')
    expect(page.locator('#watchGothic')).to_be_focused()
    page.keyboard.press('ArrowRight')
    expect(page.locator('#watchBasilica')).to_be_focused()
    page.keyboard.press('Enter')
    expect(page.locator('#constructionTitle')).to_have_text('Basílica')
    page.keyboard.press('ArrowRight')
    expect(page.locator('#constructionBack')).to_be_focused()
    page.keyboard.press('Enter')
    expect(page.locator('#watchBasilica')).to_be_focused()
    page.keyboard.press('ArrowUp')
    expect(page.locator('#cathedralTab')).to_be_focused()
    page.keyboard.press('ArrowRight')
    page.keyboard.press('Enter')
    page.keyboard.press('ArrowDown')
    expect(page.locator('#dailyOptions input[value=focus]')).to_be_focused()
    page.keyboard.press('ArrowDown')
    expect(page.locator('#dailyOptions input[value=cathedral]')).to_be_focused()
    page.keyboard.press('ArrowDown')
    expect(page.locator('#downloadDaily')).to_be_focused()
    page.keyboard.press('Escape')
    expect(page.locator('#openHistory')).to_be_focused()


def main():
    root = Path(__file__).resolve().parents[1]
    with ThreadingHTTPServer(("127.0.0.1", 0), partial(SilentHandler, directory=root)) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(
                    executable_path="/usr/bin/google-chrome", args=["--no-sandbox"]
                )
                page = browser.new_page(viewport={"width": 1920, "height": 1080})
                url=f"http://127.0.0.1:{server.server_port}/index.html"
                verify(page, url)
                verify_attendees(browser.new_page(viewport={'width': 1280, 'height': 720}), url)
                verify_resume(browser.new_page(viewport={'width': 1280, 'height': 720}), url)
                verify_statistics_navigation(browser.new_page(viewport={'width': 1280, 'height': 720}), url)
                browser.close()
        finally:
            server.shutdown()
    print("OK: historial, calificación por control remoto y persistencia")


if __name__ == "__main__":
    main()
