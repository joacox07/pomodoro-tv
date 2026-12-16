import json
import os
import importlib
import sys
import types
from unittest.mock import MagicMock
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest.mock import patch

import pomodoro
import frases


class Renderer:
    def __init__(self):
        self.procs = []
        self.cancelled = False

    def cancel(self):
        self.cancelled = True
        for process in self.procs:
            if process.poll() is None:
                process.terminate()



class SettingsStartupTests(unittest.TestCase):
    def test_sound_controls_are_created_before_use(self):
        # Exercise GTK settings construction without requiring a display or PyGObject.
        class Widget:
            def __init__(self, *args, **kwargs):
                pass
            @classmethod
            def new_with_range(cls, *args):
                return cls()
            @classmethod
            def new_with_rgba(cls, *args):
                return cls()
            def __getattr__(self, name):
                return lambda *args, **kwargs: None

        gtk = MagicMock()
        for name in ('Window', 'ScrolledWindow', 'Box', 'Label', 'ComboBoxText', 'SpinButton',
                     'FlowBox', 'Button', 'Entry', 'Scale', 'ColorButton', 'Switch'):
            setattr(gtk, name, Widget)
        repository = types.ModuleType('gi.repository')
        repository.Gtk, repository.Gdk, repository.GLib, repository.GdkPixbuf = gtk, MagicMock(), MagicMock(), MagicMock()
        gi = types.ModuleType('gi')
        gi.require_version = lambda *args: None
        gi.repository = repository
        with patch.dict(sys.modules, {'gi': gi, 'gi.repository': repository}):
            sys.modules.pop('timer_tv', None)
            module = importlib.import_module('timer_tv')
            app = module.App.__new__(module.App)
            app.cfg = dict(module.DEFAULTS)
            app.loading = True
            app.build_settings()
            self.assertIsInstance(app.sw_brown, Widget)
            self.assertIsInstance(app.sw_countdown, Widget)
            if shutil.which('ffmpeg') and shutil.which('ffprobe'):
                font = Path(module.APP_DIR) / 'assets' / 'PressStart2P-Regular.ttf'
                previous = Path.cwd()
                with tempfile.TemporaryDirectory() as tmp:
                    try:
                        shutil.copyfile(font, Path(tmp) / 'font.ttf')
                        os.chdir(tmp)
                        cfg = dict(module.DEFAULTS, h=0, m=0, s=3, title='', end_msg='FIN', bar=False)
                        with patch.object(module, 'font_file', return_value='font.ttf'):
                            command = module.segment_cmd(cfg, 0, 33, Path('.'), Path('classic.mp4'))
                        subprocess.run(command, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
                        data = json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
                            '-count_frames','-show_entries','stream=duration,nb_read_frames','-of','json','classic.mp4']))['streams'][0]
                        self.assertEqual(int(data['nb_read_frames']), 33)
                        self.assertAlmostEqual(float(data['duration']), 33.0)
                        hashes = subprocess.check_output(['ffmpeg','-v','error','-i','classic.mp4','-vf',
                            "select='eq(n,0)+eq(n,2)+eq(n,3)+eq(n,32)'",'-fps_mode','passthrough',
                            '-f','framemd5','-'], text=True)
                        digests = [line.split(',')[-1].strip() for line in hashes.splitlines() if line and not line.startswith('#')]
                        self.assertEqual(len(digests), 4)
                        self.assertNotEqual(digests[0], digests[1])
                        self.assertNotEqual(digests[1], digests[2])
                        self.assertEqual(digests[2], digests[3])
                    finally:
                        os.chdir(previous)
            sys.modules.pop('timer_tv', None)

class PomodoroTests(unittest.TestCase):
    def setUp(self):
        self.cfg = dict(focus=3, rest=2, rounds=2, res='720', brown_noise=True, countdown_sound=True)
        self.variants = [('water', 0, 'jose'), ('rain', 1, 'francisco'), ('ring', 2, 'maria'), ('orbit', 3, 'miguel')]

    def test_frame_boundaries(self):
        for frame, expected in [(0,(0,0,3)), (71,(0,71,3)), (72,(1,0,2)),
                                (119,(1,47,2)), (120,(2,0,3)), (191,(2,71,3)),
                                (192,(3,0,2)), (239,(3,47,2))]:
            self.assertEqual(pomodoro.stage_at(self.cfg, frame), expected)
        with self.assertRaises(ValueError):
            pomodoro.stage_at(self.cfg, 240)
        self.assertEqual((25*60 + 5*60)*4, 7200)

    def test_additional_user_points_have_verified_reference_metadata(self):
        supplied = frases.validar_puntos({'Camino, 340': 'Texto aportado por el usuario.',
                                          'Surco, 483': 'Otro texto aportado por el usuario.',
                                          'Forja, 1055': 'Un tercer texto aportado.'})
        seen = {}
        for seed in range(200):
            for _, _, quote in frases.agenda(1500, 0, ('water', 0, 'jose', seed), supplied):
                if quote.referencia in supplied:
                    seen[quote.referencia] = quote
        self.assertEqual(set(seen), set(supplied))
        for reference, quote in seen.items():
            self.assertEqual(quote.texto, supplied[reference])
            self.assertEqual(quote.autor, 'San Josemaría Escrivá')
            self.assertEqual(quote.url, frases.referencia_adicional(reference))
        for reference in ('Camino, 360', 'Surco, 481', 'Forja, 1056'):
            with self.assertRaises(ValueError):
                frases.validar_puntos({reference: 'texto'})

    def test_page_pruning_keeps_every_visible_page(self):
        import random
        rng=random.Random(928)
        for _ in range(150):
            count=rng.randint(2,90)
            start=rng.randint(-500,500)
            end=start+rng.randint(count*2,count*500)
            offset=rng.randint(0,max(1,end+300))
            frames=rng.randint(1,500)
            visible=pomodoro._visible_pages(count,start,end,offset,frames)
            period=max(1,min(12*pomodoro.FPS,(end-start)//count))
            fade=min(pomodoro.FPS//2,period//4)
            for frame in range(offset,offset+frames):
                elapsed=max(0,frame-start)
                if not fade:
                    actual={int(elapsed//period)%count}
                elif elapsed<fade:
                    actual={0}
                else:
                    actual=set()
                    for i in range(count):
                        position=(elapsed-i*period+fade+period*count)%(period*count)
                        if 0<position<period+2*fade:actual.add(i)
                self.assertTrue(actual<=visible,(count,start,end,offset,frames,frame,actual-visible))

    def test_sprite_action_uses_frame_index(self):
        item = ('water', 0, 'francisco', 0)
        period,_ = pomodoro.sprite_timing(item)
        self.assertEqual([pomodoro.sprite_pose(item, frame) for frame in (0, 7, 8, 19, 20, 27, 28, period)],
                         [1, 1, 2, 2, 3, 3, 0, 1])
        self.assertEqual(pomodoro.sprite_pose(item, period+8), pomodoro.sprite_pose(item, 8))
        self.assertNotEqual(pomodoro.sprite_timing(item),pomodoro.sprite_timing(('water',0,'francisco',1)))

    def test_variants(self):
        seen = set()
        for _ in range(50):
            variants = pomodoro.variant(18)
            self.assertEqual(len(set(variants)), 36)
            seen.add(tuple(variants))
        self.assertGreater(len(seen), 1)

    def test_quotes_schedule(self):
        variant = ('ring', 0, 'jose', 123)
        schedule = frases.agenda(50 * 60, 0, variant)
        self.assertEqual(len(schedule), 4)
        self.assertEqual(len({item[2] for item in schedule}), 4)
        self.assertGreaterEqual(sum(item[2] in (frases.FOCO[0], frases.FOCO[3], frases.FOCO[4]) for item in schedule), 2)
        self.assertEqual(schedule, frases.agenda(50 * 60, 0, variant))
        self.assertEqual(schedule[0][0], 0)
        self.assertEqual(schedule[-1][1], 50 * 60 * 24)
        self.assertTrue(all(start < end for start, end, _ in schedule))
        self.assertTrue(all(schedule[i][1] == schedule[i+1][0] for i in range(3)))
        self.assertEqual(len(frases.agenda(5 * 60, 1, variant)), 1)
        self.assertEqual([pomodoro.quote_phase(dict(focus=3000, rest=300), variant, i) for i in range(4)], [0, 0, 1, 1])
        self.assertEqual([pomodoro.quote_phase(dict(focus=1500, rest=300), variant, i) for i in range(4)], [0, 1, 0, 1])
        self.assertTrue(set(frases.FOCO).isdisjoint(frases.DESCANSO))
        self.assertEqual(len(frases.agenda(3, 0, variant)), 1)
        self.assertEqual(frases.agenda(3, 0, variant)[0][:2], (0, 72))
        self.assertTrue(all(cita.url.startswith('https://') for cita in frases.FOCO + frases.DESCANSO))
        command = pomodoro._command(dict(self.cfg, quotes_enabled=True, focus=3000), variant, 0, 0, 1, Path('out.png'), True)
        enabled = command[command.index('-filter_complex') + 1]
        command = pomodoro._command(dict(self.cfg, quotes_enabled=False, focus=3000), variant, 0, 0, 1, Path('out.png'), True)
        disabled = command[command.index('-filter_complex') + 1]
        self.assertIn(schedule[0][2].referencia.replace(',', '\\,'), enabled)
        self.assertNotIn(schedule[0][2].autor, disabled)
        self.assertIn("alpha='", enabled)
        self.assertNotIn("alpha='", disabled)
        timeline = pomodoro.quote_timeline(dict(focus=3000, rest=300), [variant, variant])
        self.assertEqual(timeline[0][0], 0)
        self.assertEqual(timeline[-1][1], 3300 * 24)
        for left, right in zip(timeline, timeline[1:]):
            self.assertEqual(left[1], right[0])
            self.assertEqual(left[5], right[4])
            self.assertGreater(left[5], 0)
            self.assertNotEqual(left[3], right[3])
        # The same two quotes overlap on both sides of a focus/rest boundary.
        cfg = dict(focus=3, rest=2, quotes_enabled=True)
        variants = [('ring', 0, 'jose', 42), ('water', 1, 'maria', 43)]
        first = pomodoro._quote_plan(cfg, variants[0], 0, 3, 0, variants)
        second = pomodoro._quote_plan(cfg, variants[1], 1, 2, 1, variants)
        def visible(plan, frame):
            return {(q, position) for start, end, q, position, fade_in, fade_out in plan
                    if start-fade_in <= frame < end+fade_out}
        self.assertEqual(visible(first, 71), visible(second, 0))
        self.assertEqual(len(visible(second, 0)), 2)


    def test_full_point_import_and_pages(self):
        text = ("Este ejemplo: tiene apostrofes como user's, signos al 100%, acentos y frases largas. "
                "El contenido es de prueba y permite comprobar que nada queda recortado. ") * 5
        variant = ('ring', 0, 'jose', 42)
        reference = frases.agenda(3000, 0, variant)[0][2].referencia
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'puntos.json'
            source.write_text(json.dumps({reference: text}, ensure_ascii=False), encoding='utf8')
            loaded = frases.cargar_puntos(source)
            self.assertEqual(loaded[reference], text.strip())
            empty_reference = next(c.referencia for c in frases.FOCO if c.referencia != reference)
            source.write_text(json.dumps({reference: text, empty_reference: ''}, ensure_ascii=False), encoding='utf8')
            self.assertEqual(frases.cargar_puntos(source), {reference: text.strip()})
            cita = frases.agenda(3000, 0, variant, loaded)[0][2]
            self.assertEqual(cita.texto, text.strip())
            pages = pomodoro.quote_pages(cita.texto)
            self.assertGreater(len(pages), 1)
            self.assertTrue(all(len(page) <= 3 for page in pages))
            self.assertEqual(' '.join(' '.join(page) for page in pages), ' '.join(text.split()))
            source.write_text(json.dumps({'Referencia desconocida': 'texto'}), encoding='utf8')
            with self.assertRaises(ValueError):
                frases.cargar_puntos(source)

    @unittest.skipUnless(shutil.which('ffmpeg'), 'FFmpeg no disponible')
    def test_full_point_renders_multiple_pages(self):
        variant = ('ring', 0, 'jose', 42)
        other = ('water', 1, 'maria', 43)
        reference = frases.agenda(3000, 0, variant)[0][2].referencia
        text = ("Prueba literal: user's dice 100% y escribe sin recortes. "
                "Cada pagina debe conservar la cita y su referencia. ") * 5
        cfg = dict(focus=3000, rest=300, rounds=1, res='720', quotes_enabled=True,
                   quote_texts={reference: text})
        pages = pomodoro.quote_pages(text)
        self.assertGreater(len(pages), 1)
        with tempfile.TemporaryDirectory() as tmp, patch.object(Path, 'home', return_value=Path(tmp)):
            first = pomodoro.preview(cfg, [variant, other], 24)
            second = pomodoro.preview(cfg, [variant, other], 13*24)
            self.assertTrue(first.is_file())
            self.assertTrue(second.is_file())
            self.assertNotEqual(first.read_bytes(), second.read_bytes())

    def test_effect_deck(self):
        pomodoro._effect_queue.clear()
        items = pomodoro.variant(5)
        self.assertEqual(len(pomodoro.EFFECTS), 10)
        self.assertEqual(len(pomodoro.PALETTES), 10)
        self.assertEqual({item[0] for item in items}, set(pomodoro.EFFECTS))
        self.assertEqual(len({item[:2] for item in items}), 10)

    @unittest.skipUnless(shutil.which('ffmpeg'), 'FFmpeg no disponible')
    def test_all_effects_at_three_times(self):
        cfg = dict(focus=3, rest=2, rounds=1, res='720', quotes_enabled=True)
        with tempfile.TemporaryDirectory() as tmp, patch.object(Path, 'home', return_value=Path(tmp)):
            for i, effect in enumerate(pomodoro.EFFECTS):
                variants = [(effect, i, 'jose', 42), ('ring', 0, 'maria', 43)]
                for frame in (0, 36, 71):
                    with self.subTest(effect=effect, frame=frame):
                        self.assertGreater(pomodoro.preview(cfg, variants, frame).stat().st_size, 100)

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg no disponible')
    def test_animated_preview_matches_encoded_video(self):
        cfg=dict(focus=3,rest=2,rounds=1,res='720',quotes_enabled=False,
                 brown_noise=False,countdown_sound=False)
        variants=[('ring',0,'jose',0),('water',1,'francisco',0)]
        with tempfile.TemporaryDirectory() as tmp, patch.object(Path,'home',return_value=Path(tmp)), patch.object(pomodoro,'CHUNK_SECONDS',2):
            output=pomodoro.render(cfg,variants,lambda _:None,Renderer())
            images=[]
            for frame in (0,8,20,28,47,48,71,72):
                preview=pomodoro.preview(cfg,variants,frame)
                pv=subprocess.check_output(['ffmpeg','-v','error','-i',str(preview),'-vf',
                    'scale=320:180:flags=neighbor','-frames:v','1','-pix_fmt','rgb24','-f','rawvideo','-'])
                vd=subprocess.check_output(['ffmpeg','-v','error','-i',str(output),'-vf',
                    f"select=eq(n\\,{frame}),scale=320:180:flags=neighbor",'-frames:v','1',
                    '-pix_fmt','rgb24','-f','rawvideo','-'])
                self.assertEqual(len(pv),len(vd))
                self.assertLess(sum(abs(a-b) for a,b in zip(pv,vd))/len(pv),8.0,frame)
                images.append(pv)
            # Pose changes alter the scene even though the same character remains.
            self.assertNotEqual(images[1],images[2])

    def test_saints_deck(self):
        pomodoro._saint_queue.clear()
        variants = pomodoro.variant((len(pomodoro.SAINTS)+1)//2)
        self.assertEqual({item[2] for item in variants[:len(pomodoro.SAINTS)]}, set(pomodoro.SAINTS))
        self.assertEqual(len({item[:2] for item in variants}), len(variants))
        self.assertTrue(all((Path(pomodoro.__file__).parent / 'assets' / 'santos' / (item[2] + '-focus.png')).exists() for item in variants))
        for character in pomodoro.SAINTS:
            for side in ('focus','rest'):
                self.assertTrue((Path(pomodoro.__file__).parent/'assets'/'sprites'/(character+'-'+side+'-v1.png')).exists())

    @unittest.skipUnless(shutil.which('ffmpeg') and shutil.which('ffprobe'), 'FFmpeg no disponible')
    def test_render_and_pts(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(Path, 'home', return_value=Path(tmp)):
            output = pomodoro.render(self.cfg, self.variants, lambda _: None, Renderer())
            data = json.loads(subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
                '-count_frames','-show_entries','stream=codec_name,avg_frame_rate,duration,nb_read_frames',
                '-of','json',str(output)]))['streams'][0]
            self.assertEqual(data['codec_name'], 'h264')
            self.assertEqual(data['avg_frame_rate'], '24/1')
            self.assertEqual(int(data['nb_read_frames']), 240)
            self.assertAlmostEqual(float(data['duration']), 10.0)
            lines = subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0',
                '-show_entries','frame=best_effort_timestamp_time','-of','csv=p=0',str(output)], text=True).splitlines()
            stamps = [float(line.split(',')[0]) for line in lines if line.strip()]
            self.assertEqual(len(stamps), 240)
            self.assertTrue(all(abs(value-i/24) < 0.000002 for i,value in enumerate(stamps)))
            streams = json.loads(subprocess.check_output(['ffprobe','-v','error','-show_entries',
                'stream=codec_type','-of','json',str(output)]))['streams']
            self.assertIn('audio', [stream['codec_type'] for stream in streams])

    @unittest.skipUnless(shutil.which('ffmpeg'), 'FFmpeg no disponible')
    def test_cancellation(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(Path, 'home', return_value=Path(tmp)):
            renderer = Renderer()
            errors = []
            cfg = dict(self.cfg, focus=100, rest=100)
            def work():
                try:
                    pomodoro.render(cfg, self.variants, lambda _: None, renderer)
                except RuntimeError as error:
                    errors.append(str(error))
            thread = threading.Thread(target=work)
            thread.start()
            deadline = time.monotonic() + 10
            while not renderer.procs and time.monotonic() < deadline:
                time.sleep(.01)
            self.assertTrue(renderer.procs, 'FFmpeg no arrancó')
            renderer.cancel()
            thread.join(15)
            self.assertFalse(thread.is_alive())
            self.assertEqual(errors, ['Cancelado'])


if __name__ == '__main__':
    unittest.main()
