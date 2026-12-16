import os
import time
import unittest
from unittest.mock import patch

import portable_app
import native_ui


class DesktopTests(unittest.TestCase):
    def test_preview_changes_are_coalesced(self):
        try:
            root = native_ui.tk.Tk()
        except native_ui.tk.TclError:
            self.skipTest('No hay pantalla disponible para Tk')
        root.withdraw()
        calls=[]
        def submit(ui, path, payload, callback, error_callback=None):
            if path == '/api/preview': calls.append((payload, callback))
        try:
            with patch.object(native_ui.Desktop, 'submit', submit):
                ui=native_ui.Desktop(root,portable_app)
                for i in range(50):
                    ui.v['focusM'].set(str(i+1))
                    ui.refresh_preview()
                end=time.monotonic()+.7
                while time.monotonic()<end:root.update();time.sleep(.01)
                self.assertEqual(len(calls),1)
                self.assertEqual(calls[0][0]['focus'],50*60)
                for i in range(50,70):
                    ui.v['focusM'].set(str(i+1));ui.refresh_preview()
                end=time.monotonic()+.6
                while time.monotonic()<end:root.update();time.sleep(.01)
                self.assertEqual(len(calls),1,'No debe iniciar otra vista mientras una está en curso')
                calls[0][1](b'not used for an obsolete preview')
                end=time.monotonic()+.3
                while time.monotonic()<end:root.update();time.sleep(.01)
                self.assertEqual(len(calls),2)
                self.assertEqual(calls[1][0]['focus'],70*60)
        finally:
            for timer in root.tk.call("after", "info"):
                root.after_cancel(timer)
            root.destroy()

    def test_native_window_preview_and_render(self):
        try:
            root = native_ui.tk.Tk()
        except native_ui.tk.TclError:
            self.skipTest('No hay pantalla disponible para Tk')
        root.withdraw()
        with portable_app.lock:
            portable_app.state.update(status='idle',video=None,variants=[],devices={},renderer=None,cast=None,port=12345,media_token=None,media_files={})
        try:
            ui = native_ui.Desktop(root, portable_app)
            ui.v['focusM'].set('0'); ui.v['focusS'].set('2')
            ui.v['restM'].set('0'); ui.v['restS'].set('1'); ui.v['rounds'].set('1')
            ui.v['quotes'].set(False); ui.v['countdown'].set(False)
            ui.preview_at('start')
            limit=time.monotonic()+30
            while ui.photo is None and time.monotonic()<limit:
                root.update();time.sleep(.03)
            self.assertIsNotNone(ui.photo,ui.status.get())
            ui.v['mode'].set('classic');ui.switch_mode();root.update()
            ui.v['mode'].set('pomodoro');ui.switch_mode();root.update()
            ui.render(False)
            limit=time.monotonic()+60
            seen=False
            while time.monotonic()<limit:
                root.update();time.sleep(.05)
                with portable_app.lock: status=portable_app.state['status'];msg=portable_app.state['message']
                if status in ('rendering','casting'):seen=True
                if seen and status not in ('rendering','casting'):break
            self.assertTrue(seen)
            self.assertEqual(status,'ready',msg)
            with portable_app.lock: self.assertTrue(portable_app.state['video'].is_file())
            # Let asynchronous preview workers release their temporary folders.
            end=time.monotonic()+3
            while time.monotonic()<end: root.update();time.sleep(.03)
        finally:
            for timer in root.tk.call("after", "info"):
                root.after_cancel(timer)
            root.destroy()
