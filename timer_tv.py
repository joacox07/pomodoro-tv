#!/usr/bin/env python3
"""Timer TV: arma una cuenta regresiva en video y la transmite a un Chromecast / Google TV."""
import hashlib
import json
import math
import os
import re
import signal
import shutil
import tempfile
import subprocess
import threading
import pomodoro
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("GdkPixbuf", "2.0")
from gi.repository import GdkPixbuf, GLib, Gtk, Gdk  # noqa: E402

APP_DIR = Path(__file__).resolve().parent
CATT = str(APP_DIR / "venv/bin/catt")
CONF = Path.home() / ".config/timer-tv/config.json"
CACHE = Path.home() / ".cache/timer-tv"
PIDFILE = CACHE / "catt.pid"

RES = {"720": (1280, 720), "1080": (1920, 1080)}
HOLD = 30          # segundos que queda el mensaje final
KEEP_VIDEOS = 6    # videos cacheados que se conservan

FONTS = {
    "DejaVu Sans Mono": "DejaVu Sans Mono:bold",
    "Hack": "Hack:bold",
    "Liberation Mono": "Liberation Mono:bold",
    "Ubuntu Sans Mono": "Ubuntu Sans Mono",
}
SOUNDS = {"none": "Sin sonido", "end": "Bip al terminar", "end_warn": "Bip a 1 min y al terminar"}
PRESETS = [5, 10, 15, 20, 30, 40, 45, 60, 90]

DEFAULTS = dict(
    h=0, m=40, s=0, mode="classic", focus=1500, rest=300, rounds=4, brown_noise=False, countdown_sound=False, quotes_enabled=True, quote_file="",
    device_ip="", devices=[],
    title="", end_msg="¡TIEMPO!",
    font="DejaVu Sans Mono", size=40,
    fg="#FFFFFF", bg="#000000",
    alert_on=False, alert_min=5, alert_color="#FF453A",
    bar=False, bar_color="#0A84FF",
    sound="none", res="720",
)

# Opciones que cambian el video (para el caché)
RENDER_KEYS = ["h", "m", "s", "title", "end_msg", "font", "size", "fg", "bg",
               "alert_on", "alert_min", "alert_color", "bar", "bar_color", "sound", "res"]


# ---------------------------------------------------------------- config

def load_conf():
    cfg = dict(DEFAULTS)
    try:
        cfg.update(json.loads(CONF.read_text(encoding="utf-8")))
    except (OSError, ValueError):
        pass
    return cfg


def save_conf(cfg):
    CONF.parent.mkdir(parents=True, exist_ok=True)
    CONF.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")


def total_secs(cfg):
    return int(cfg["h"]) * 3600 + int(cfg["m"]) * 60 + int(cfg["s"])


def fmt(secs):
    h, r = divmod(int(secs), 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


# ---------------------------------------------------------------- ffmpeg

def font_file(name):
    """Resuelve la fuente y la enlaza con un nombre sin caracteres raros (ffmpeg y los [ , ])."""
    path = subprocess.run(["fc-match", "-f", "%{file}", FONTS.get(name, name)],
                          capture_output=True, text=True).stdout.strip()
    link = CACHE / "fonts" / (re.sub(r"\W+", "_", name) + Path(path).suffix)
    link.parent.mkdir(parents=True, exist_ok=True)
    if not link.exists() or os.path.realpath(link) != path:
        link.unlink(missing_ok=True)
        link.symlink_to(path)
    return str(link)


def col(hexcolor, alpha=None):
    c = "0x" + hexcolor.lstrip("#")
    return f"{c}@{alpha}" if alpha is not None else c


def q(expr):
    """Escapa : y , para usarlo dentro de '...' en una opción de filtro."""
    return expr.replace(":", "\\:").replace(",", "\\,")


def build_graph(cfg, start, workdir):
    """Grafo de filtros para un tramo que arranca en el segundo `start` del timer."""
    T = total_secs(cfg)
    W, H = RES[cfg["res"]]
    BAR_H = bar_h(cfg)
    font = font_file(cfg["font"])
    now = f"(t+{start})"
    R = f"max({T}-trunc({now}),0)"

    def d2(e):
        return "%{eif:" + e + ":d:2}"

    if T >= 3600:
        text = ":".join([d2(f"trunc({R}/3600)"), d2(f"mod(trunc({R}/60),60)"), d2(f"mod({R},60)")])
        chars = 8
    else:
        text = ":".join([d2(f"trunc({R}/60)"), d2(f"mod({R},60)")])
        chars = 5
    size = H * int(cfg["size"]) / 100
    nfs = int(min(size, W * 0.92 / (chars * 0.6)))

    msg = cfg["end_msg"].strip()
    end = T if msg else 10 ** 9
    filters = []
    if cfg["bar"]:
        filters.append(f"drawbox=x=0:y=ih-{BAR_H}:w=iw:h={BAR_H}:color={col(cfg['fg'], 0.15)}:t=fill")
    if cfg["title"].strip():
        (workdir / "title.txt").write_text(cfg["title"].strip())
        filters.append(f"drawtext=fontfile={font}:textfile={workdir / 'title.txt'}:expansion=none"
                       f":fontsize={int(H * 0.075)}:fontcolor={col(cfg['fg'], 0.85)}"
                       f":x=(w-text_w)/2:y={int(H * 0.09)}")

    number = (f"drawtext=fontfile={font}:fontsize={nfs}:x=(w-text_w)/2:y=(h-text_h)/2"
              f":text='{q(text)}'")
    A = int(cfg["alert_min"]) * 60 if cfg["alert_on"] else 0
    if 0 < A < T:
        filters.append(number + f":fontcolor={col(cfg['fg'])}:enable='{q(f'lt({now},{T - A})')}'")
        filters.append(number + f":fontcolor={col(cfg['alert_color'])}"
                                f":enable='{q(f'gte({now},{T - A})*lt({now},{end})')}'")
    else:
        filters.append(number + f":fontcolor={col(cfg['fg'])}:enable='{q(f'lt({now},{end})')}'")

    if msg:
        (workdir / "msg.txt").write_text(msg)
        mfs = int(min(size, W * 0.9 / (len(msg) * 0.62)))
        mcol = cfg["alert_color"] if cfg["alert_on"] else cfg["fg"]
        filters.append(f"drawtext=fontfile={font}:textfile={workdir / 'msg.txt'}:expansion=none"
                       f":fontsize={mfs}:fontcolor={col(mcol)}:x=(w-text_w)/2:y=(h-text_h)/2"
                       f":enable='{q(f'gte({now},{T})')}'")

    chain = ",".join(filters)
    if cfg["bar"]:
        ox = q(f"W*min({now}/{T},1)-w")
        return f"[0:v]{chain}[b];[b][1:v]overlay=x='{ox}':y=H-{BAR_H}:eval=frame[v]"
    return f"[0:v]{chain}[v]"


def bar_h(cfg):
    return round(RES[cfg["res"]][1] * 0.026)


def segment_cmd(cfg, start, dur, workdir, out, png=False):
    W, H = RES[cfg["res"]]
    cmd = ["ffmpeg", "-y", "-nostats", "-loglevel", "error",
           "-f", "lavfi", "-i", f"color=c={col(cfg['bg'])}:s={W}x{H}:r=1:d={dur}"]
    if cfg["bar"]:
        cmd += ["-f", "lavfi", "-i", f"color=c={col(cfg['bar_color'])}:s={W}x{bar_h(cfg)}:r=1:d={dur}"]
    cmd += ["-filter_complex", build_graph(cfg, start, workdir), "-map", "[v]", "-an"]
    if png:
        return cmd + ["-frames:v", "1", str(out)]
    return cmd + ["-progress", "pipe:1", "-c:v", "libx264", "-preset", "veryfast",
                  "-tune", "stillimage", "-g", "120", "-pix_fmt", "yuv420p", "-r", "1", str(out)]


def render_hash(cfg):
    data = json.dumps({k: cfg[k] for k in RENDER_KEYS}, sort_keys=True)
    return hashlib.sha1(data.encode()).hexdigest()[:12]


class Renderer:
    """Genera el video en tramos paralelos y los une sin recodificar."""

    def __init__(self):
        self.procs = []
        self.cancelled = False

    def cancel(self):
        self.cancelled = True
        for p in self.procs:
            if p.poll() is None:
                p.terminate()

    def render(self, cfg, on_progress):
        out = CACHE / f"timer-{render_hash(cfg)}.mp4"
        if out.exists():
            out.touch()
            return out
        T = total_secs(cfg)
        D = T + HOLD
        CACHE.mkdir(parents=True, exist_ok=True)
        work = Path(tempfile.mkdtemp(prefix="classic-", dir=CACHE))

        try:
            n = max(1, min(4, math.ceil(D / 120)))
            bounds = [round(i * D / n) for i in range(n + 1)]
            done = [0] * n
            parts = []
            readers = []
            for i in range(n):
                if self.cancelled:
                    raise RuntimeError("Cancelado")
                part = work / f"part{i}.mp4"
                parts.append(part)
                cmd = segment_cmd(cfg, bounds[i], bounds[i + 1] - bounds[i], work, part)
                p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
                self.procs.append(p)
                if self.cancelled and p.poll() is None:
                    p.terminate()

                def read(p=p, i=i):
                    for line in p.stdout:
                        if line.startswith("frame="):
                            done[i] = int(line.split("=")[1])
                            on_progress(sum(done) / D)

                t = threading.Thread(target=read, daemon=True)
                t.start()
                readers.append(t)

            errors = []
            for p, t in zip(self.procs, readers):
                p.wait()
                t.join()
                if p.returncode:
                    errors.append(p.stderr.read()[-600:])
            if self.cancelled:
                raise RuntimeError("Cancelado")
            if errors:
                raise RuntimeError(errors[0] or "ffmpeg falló")

            lst = work / "list.txt"
            lst.write_text("".join(f"file '{p}'\n" for p in parts))
            video = work / "video.mp4"
            cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", str(lst)]
            if cfg["sound"] != "none":
                beeps = f"gte(t,{T})*lt(t,{T + 2.4})*lt(mod(t-{T},0.6),0.3)"
                if cfg["sound"] == "end_warn" and T > 60:
                    beeps += f"+gte(t,{T - 60})*lt(t,{T - 59.7})"
                expr = q(f"0.4*sin(2*PI*880*t)*({beeps})")
                cmd += ["-f", "lavfi", "-i", f"aevalsrc=exprs='{expr}':s=48000:d={D}",
                        "-c:a", "aac", "-b:a", "96k"]
            cmd += ["-c:v", "copy", "-movflags", "+faststart", str(video)]
            p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
            self.procs.append(p)
            if self.cancelled and p.poll() is None:
                p.terminate()
            _, err = p.communicate()
            if self.cancelled:
                raise RuntimeError("Cancelado")
            if p.returncode:
                raise RuntimeError(err[-600:])
            video.rename(out)
            self.prune()
            return out
        finally:
            shutil.rmtree(work, ignore_errors=True)

    @staticmethod
    def prune():
        vids = sorted(CACHE.glob("timer-*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
        for v in vids[KEEP_VIDEOS:]:
            v.unlink(missing_ok=True)


def render_preview(cfg, second):
    pdir = CACHE / "preview"
    pdir.mkdir(parents=True, exist_ok=True)
    out = pdir / "preview.png"
    r = subprocess.run(segment_cmd(cfg, second, 1, pdir, out, png=True), capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(r.stderr[-400:])
    return out


# ---------------------------------------------------------------- catt

def catt(*args, timeout=25):
    r = subprocess.run([CATT, *args], capture_output=True, text=True, timeout=timeout)
    return r.returncode, r.stdout + r.stderr


def scan_devices():
    _, out = catt("scan", timeout=40)
    devs = []
    for line in out.splitlines():
        m = re.match(r"^(\d+\.\d+\.\d+\.\d+) - (.+?)(?: - (.*))?$", line.strip())
        if m:
            devs.append({"ip": m.group(1), "name": m.group(2)})
    return devs


def kill_previous():
    """Corta el servidor de catt del cast anterior (el que sirve el archivo al TV)."""
    try:
        pid = int(PIDFILE.read_text())
        if "catt" in Path(f"/proc/{pid}/cmdline").read_text():
            os.killpg(pid, signal.SIGTERM)
    except (OSError, ValueError):
        pass
    PIDFILE.unlink(missing_ok=True)


def start_cast(ip, path):
    kill_previous()
    log = open(CACHE / "catt.log", "w")
    p = subprocess.Popen([CATT, "-d", ip, "cast", str(path)], stdout=log, stderr=subprocess.STDOUT,
                         stdin=subprocess.DEVNULL, start_new_session=True)
    PIDFILE.write_text(str(p.pid))


def parse_status(out):
    st = {}
    for line in out.splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            st[k.strip()] = v.strip()
    return st


# ---------------------------------------------------------------- UI

def in_bg(fn, done=None):
    def run():
        try:
            res, err = fn(), None
        except Exception as e:  # noqa: BLE001
            res, err = None, e
        if done:
            GLib.idle_add(done, res, err)
    threading.Thread(target=run, daemon=True).start()


def rgba(hexcolor):
    c = Gdk.RGBA()
    c.parse(hexcolor)
    return c


def to_hex(color_button):
    c = color_button.get_rgba()
    return "#{:02X}{:02X}{:02X}".format(*(round(x * 255) for x in (c.red, c.green, c.blue)))


class App(Gtk.Window):
    def __init__(self):
        super().__init__(title="Timer TV")
        # The controls remain native GTK, with a restrained arcade palette.
        self.get_style_context().add_class("timer-tv")
        css = Gtk.CssProvider()
        css.load_from_data(b"""
            .timer-tv { background-color: #101b30; color: #edf6ff; font-family: monospace; }
            .timer-tv label { color: #edf6ff; }
            .timer-tv button, .timer-tv entry, .timer-tv spinbutton {
                background-image: none; background-color: #243753; color: #edf6ff;
                border: 2px solid #577a9b; border-radius: 0; text-shadow: none;
            }
            .timer-tv button:hover { background-color: #365879; }
            .timer-tv button.suggested-action { background-color: #27677e; border-color: #76dfff; }
            .timer-tv frame { border: 2px solid #577a9b; border-radius: 0; }
            .timer-tv progressbar progress { background-image: none; background-color: #56d9ff; }
        """)
        Gtk.StyleContext.add_provider_for_screen(Gdk.Screen.get_default(), css, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        self.cfg = load_conf()
        self.renderer = None
        self.variants = pomodoro.variant(self.cfg["rounds"])
        self.preview_serial = 0
        self.preview_at = "start"
        self.preview_timer = None
        self.vol_timer = None
        self.poll_id = None
        self.loading = True

        self.set_default_size(980, 640)
        self.set_icon_from_file(str(APP_DIR / "icon.svg"))
        hb = Gtk.HeaderBar(title="Timer TV", subtitle="Cuenta regresiva al televisor", show_close_button=True)
        self.set_titlebar(hb)

        root = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=18, margin=18)
        self.add(root)
        root.pack_start(self.build_settings(), False, False, 0)
        root.pack_start(self.build_right(), True, True, 0)

        self.connect("destroy", self.on_quit)
        self.loading = False
        self.refresh_preview()
        if self.cfg["device_ip"]:
            self.start_polling()

    # -- columna izquierda
    def build_settings(self):
        c = self.cfg
        scroll = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER)
        scroll.set_size_request(400, -1)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        scroll.add(box)

        def section(text):
            lbl = Gtk.Label(xalign=0, margin_top=10)
            lbl.set_markup(f"<b>{text}</b>")
            box.pack_start(lbl, False, False, 0)

        def row(label, widget):
            r = Gtk.Box(spacing=8)
            r.pack_start(Gtk.Label(label=label, xalign=0), True, True, 0)
            r.pack_end(widget, False, False, 0)
            box.pack_start(r, False, False, 0)

        section("Modo")
        self.cb_mode = Gtk.ComboBoxText()
        self.cb_mode.append("classic", "Cuenta regresiva clásica")
        self.cb_mode.append("pomodoro", "Pomodoro")
        self.cb_mode.set_active_id(c["mode"])
        self.cb_mode.connect("changed", self.on_change)
        row("Modo", self.cb_mode)
        section("Pomodoro")
        def duration_row(label, value):
            controls = Gtk.Box(spacing=4)
            minutes = Gtk.SpinButton.new_with_range(0, 999, 1)
            seconds = Gtk.SpinButton.new_with_range(0, 59, 1)
            minutes.set_value(int(value) // 60)
            seconds.set_value(int(value) % 60)
            for spin, unit in ((minutes, "min"), (seconds, "s")):
                controls.pack_start(spin, False, False, 0)
                controls.pack_start(Gtk.Label(label=unit), False, False, 0)
                spin.connect("value-changed", self.on_change)
            row(label, controls)
            return minutes, seconds
        self.focus_m, self.focus_s = duration_row("Foco", c["focus"])
        self.rest_m, self.rest_s = duration_row("Descanso", c["rest"])
        self.sp_rounds = Gtk.SpinButton.new_with_range(1, 18, 1)
        self.sp_rounds.set_value(c["rounds"])
        self.sp_rounds.connect("value-changed", self.on_change)
        row("Rondas", self.sp_rounds)
        self.sw_quotes = Gtk.Switch(active=c["quotes_enabled"], valign=Gtk.Align.CENTER)
        self.sw_quotes.connect("notify::active", self.on_change)
        row("Frases espirituales", self.sw_quotes)
        self.lbl_quote_file = Gtk.Label(label="Puntos completos: " + ("archivo cargado" if c.get("quote_file") else "sin archivo"), xalign=0)
        box.pack_start(self.lbl_quote_file, False, False, 0)
        points = Gtk.Box(spacing=6)
        load_points = Gtk.Button(label="Cargar puntos completos..." )
        load_points.connect("clicked", self.on_quote_file)
        points.pack_start(load_points, True, True, 0)
        clear_points = Gtk.Button(label="Quitar")
        clear_points.connect("clicked", self.on_clear_quote_file)
        points.pack_start(clear_points, False, False, 0)
        box.pack_start(points, False, False, 0)
        variant_button = Gtk.Button(label="Otra variante")
        variant_button.connect("clicked", self.on_variant)
        box.pack_start(variant_button, False, False, 0)

        # Tiempo
        section("Cuenta clásica")
        t = Gtk.Box(spacing=6)
        self.sp_h = Gtk.SpinButton.new_with_range(0, 9, 1)
        self.sp_m = Gtk.SpinButton.new_with_range(0, 59, 1)
        self.sp_s = Gtk.SpinButton.new_with_range(0, 59, 1)
        for sp, val, unit in ((self.sp_h, c["h"], "h"), (self.sp_m, c["m"], "min"), (self.sp_s, c["s"], "s")):
            sp.set_value(int(val))
            sp.connect("value-changed", self.on_change)
            t.pack_start(sp, False, False, 0)
            t.pack_start(Gtk.Label(label=unit), False, False, 0)
        box.pack_start(t, False, False, 0)
        fl = Gtk.FlowBox(selection_mode=Gtk.SelectionMode.NONE, max_children_per_line=9, column_spacing=4)
        for mins in PRESETS:
            b = Gtk.Button(label=f"{mins}′")
            b.connect("clicked", self.on_preset, mins)
            fl.add(b)
        box.pack_start(fl, False, False, 0)

        # Televisor
        section("Televisor")
        tv = Gtk.Box(spacing=6)
        self.cb_tv = Gtk.ComboBoxText()
        self.fill_devices(c["devices"], c["device_ip"])
        self.cb_tv.connect("changed", self.on_change)
        tv.pack_start(self.cb_tv, True, True, 0)
        self.bt_scan = Gtk.Button(label="Buscar")
        self.bt_scan.connect("clicked", self.on_scan)
        tv.pack_start(self.bt_scan, False, False, 0)
        box.pack_start(tv, False, False, 0)

        # Pantalla
        section("Pantalla")
        self.en_title = Gtk.Entry(text=c["title"], placeholder_text="(ninguno)")
        self.en_title.connect("changed", self.on_change)
        row("Título arriba", self.en_title)
        self.en_msg = Gtk.Entry(text=c["end_msg"], placeholder_text="(muestra 00:00)")
        self.en_msg.connect("changed", self.on_change)
        row("Mensaje al terminar", self.en_msg)
        self.cb_font = Gtk.ComboBoxText()
        for name in FONTS:
            self.cb_font.append(name, name)
        self.cb_font.set_active_id(c["font"] if c["font"] in FONTS else "DejaVu Sans Mono")
        self.cb_font.connect("changed", self.on_change)
        row("Fuente", self.cb_font)
        self.sc_size = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 15, 60, 1)
        self.sc_size.set_value(int(c["size"]))
        self.sc_size.set_size_request(170, -1)
        self.sc_size.connect("value-changed", self.on_change)
        row("Tamaño (% alto)", self.sc_size)
        self.cl_fg = Gtk.ColorButton.new_with_rgba(rgba(c["fg"]))
        self.cl_fg.connect("color-set", self.on_change)
        row("Color números", self.cl_fg)
        self.cl_bg = Gtk.ColorButton.new_with_rgba(rgba(c["bg"]))
        self.cl_bg.connect("color-set", self.on_change)
        row("Color fondo", self.cl_bg)

        # Alerta y barra
        section("Avisos visuales")
        al = Gtk.Box(spacing=6)
        self.sw_alert = Gtk.Switch(active=c["alert_on"], valign=Gtk.Align.CENTER)
        self.sw_alert.connect("notify::active", self.on_change)
        self.sp_alert = Gtk.SpinButton.new_with_range(1, 60, 1)
        self.sp_alert.set_value(int(c["alert_min"]))
        self.sp_alert.connect("value-changed", self.on_change)
        self.cl_alert = Gtk.ColorButton.new_with_rgba(rgba(c["alert_color"]))
        self.cl_alert.connect("color-set", self.on_change)
        for w in (self.sp_alert, Gtk.Label(label="min"), self.cl_alert, self.sw_alert):
            al.pack_start(w, False, False, 0)
        row("Cambiar color al final", al)
        bar = Gtk.Box(spacing=6)
        self.cl_bar = Gtk.ColorButton.new_with_rgba(rgba(c["bar_color"]))
        self.cl_bar.connect("color-set", self.on_change)
        self.sw_bar = Gtk.Switch(active=c["bar"], valign=Gtk.Align.CENTER)
        self.sw_bar.connect("notify::active", self.on_change)
        bar.pack_start(self.cl_bar, False, False, 0)
        bar.pack_start(self.sw_bar, False, False, 0)
        row("Barra de progreso", bar)

        # Sonido
        section("Sonido")
        self.cb_sound = Gtk.ComboBoxText()
        for k, v in SOUNDS.items():
            self.cb_sound.append(k, v)
        self.cb_sound.set_active_id(c["sound"])
        self.cb_sound.connect("changed", self.on_change)
        row("Del video clásico", self.cb_sound)
        self.sw_brown = Gtk.Switch(active=c["brown_noise"], valign=Gtk.Align.CENTER)
        self.sw_brown.connect("notify::active", self.on_change)
        row("Pomodoro: ruido marrón", self.sw_brown)
        self.sw_countdown = Gtk.Switch(active=c["countdown_sound"], valign=Gtk.Align.CENTER)
        self.sw_countdown.connect("notify::active", self.on_change)
        row("Pomodoro: cuenta sonora", self.sw_countdown)

        section("Video")
        self.cb_res = Gtk.ComboBoxText()
        self.cb_res.append("720", "720p (genera rápido)")
        self.cb_res.append("1080", "1080p (más nítido, tarda ~2×)")
        self.cb_res.set_active_id(c["res"])
        self.cb_res.connect("changed", self.on_change)
        row("Calidad", self.cb_res)

        reset = Gtk.Button(label="Restaurar valores", margin_top=14, halign=Gtk.Align.START)
        reset.connect("clicked", self.on_reset)
        box.pack_start(reset, False, False, 0)
        return scroll

    # -- columna derecha
    def build_right(self):
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)

        sw = Gtk.StackSwitcher(halign=Gtk.Align.CENTER)
        self.pv_stack = Gtk.Stack()
        for key, label in (("start", "Inicio"), ("alert", "Aviso"), ("quote", "Frase foco"), ("quote_rest", "Frase descanso"), ("end", "Final")):
            self.pv_stack.add_titled(Gtk.Box(), key, label)
        sw.set_stack(self.pv_stack)
        self.pv_stack.connect("notify::visible-child-name", self.on_preview_tab)
        box.pack_start(sw, False, False, 0)

        frame = Gtk.Frame()
        self.img = Gtk.Image()
        self.img.set_size_request(560, 315)
        frame.add(self.img)
        box.pack_start(frame, False, False, 0)

        self.progress = Gtk.ProgressBar(show_text=True, no_show_all=True)
        box.pack_start(self.progress, False, False, 0)
        self.lbl_status = Gtk.Label(xalign=0, wrap=True, selectable=True)
        box.pack_start(self.lbl_status, False, False, 0)

        btns = Gtk.Box(spacing=6)
        self.bt_cast = Gtk.Button(label="▶  Transmitir")
        self.bt_cast.get_style_context().add_class("suggested-action")
        self.bt_cast.connect("clicked", self.on_cast)
        btns.pack_start(self.bt_cast, True, True, 0)
        for label, cmd in (("⏸ Pausa", "pause"), ("⏵ Seguir", "play"), ("⏹ Detener", "stop")):
            b = Gtk.Button(label=label)
            b.connect("clicked", self.on_control, cmd)
            btns.pack_start(b, True, True, 0)
        box.pack_start(btns, False, False, 0)

        vol = Gtk.Box(spacing=8)
        vol.pack_start(Gtk.Label(label="Volumen TV"), False, False, 0)
        self.sc_vol = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 1)
        self.sc_vol.connect("value-changed", self.on_volume)
        vol.pack_start(self.sc_vol, True, True, 0)
        box.pack_start(vol, False, False, 0)

        self.lbl_tv = Gtk.Label(xalign=0)
        self.lbl_tv.get_style_context().add_class("dim-label")
        box.pack_start(self.lbl_tv, False, False, 0)
        return box

    # -- helpers
    def fill_devices(self, devices, selected):
        self.cb_tv.remove_all()
        for d in devices:
            self.cb_tv.append(d["ip"], f"{d['name']}  ({d['ip']})")
        if selected and not any(d["ip"] == selected for d in devices):
            self.cb_tv.append(selected, selected)
        if selected:
            self.cb_tv.set_active_id(selected)

    def read_ui(self):
        c = self.cfg
        c.update(
            h=self.sp_h.get_value_as_int(), m=self.sp_m.get_value_as_int(), s=self.sp_s.get_value_as_int(),
            mode=self.cb_mode.get_active_id(), focus=self.focus_m.get_value_as_int()*60+self.focus_s.get_value_as_int(),
            rest=self.rest_m.get_value_as_int()*60+self.rest_s.get_value_as_int(), rounds=self.sp_rounds.get_value_as_int(),
            device_ip=self.cb_tv.get_active_id() or "",
            title=self.en_title.get_text(), end_msg=self.en_msg.get_text(),
            font=self.cb_font.get_active_id(), size=int(self.sc_size.get_value()),
            fg=to_hex(self.cl_fg), bg=to_hex(self.cl_bg),
            alert_on=self.sw_alert.get_active(), alert_min=self.sp_alert.get_value_as_int(),
            alert_color=to_hex(self.cl_alert),
            bar=self.sw_bar.get_active(), bar_color=to_hex(self.cl_bar),
            sound=self.cb_sound.get_active_id(), res=self.cb_res.get_active_id(),
            brown_noise=self.sw_brown.get_active(), countdown_sound=self.sw_countdown.get_active(),
            quotes_enabled=self.sw_quotes.get_active(),
        )
        return c

    def snapshot_config(self):
        """Freeze user-supplied points along with the settings for preview/export."""
        cfg = dict(self.read_ui())
        if cfg.get("mode") == "pomodoro" and cfg.get("quotes_enabled") and cfg.get("quote_file"):
            import frases
            cfg["quote_texts"] = frases.cargar_puntos(cfg["quote_file"])
        return cfg

    def status(self, text):
        self.lbl_status.set_text(text)

    def on_quote_file(self, _button):
        dialog = Gtk.FileChooserDialog(title="Cargar puntos completos", parent=self, action=Gtk.FileChooserAction.OPEN)
        dialog.add_buttons(Gtk.STOCK_CANCEL, Gtk.ResponseType.CANCEL, Gtk.STOCK_OPEN, Gtk.ResponseType.OK)
        filter_json = Gtk.FileFilter()
        filter_json.set_name("Archivo JSON de puntos")
        filter_json.add_pattern("*.json")
        dialog.add_filter(filter_json)
        try:
            if dialog.run() != Gtk.ResponseType.OK:
                return
            path = dialog.get_filename()
            import frases
            try:
                points = frases.cargar_puntos(path)
                if not points:
                    raise ValueError("El archivo no contiene puntos.")
            except ValueError as exc:
                self.status(str(exc))
                return
            self.cfg["quote_file"] = path
            self.lbl_quote_file.set_text(f"Puntos completos: {len(points)} cargados")
            self.on_change()
            self.status(f"Cargué {len(points)} puntos completos.")
        finally:
            dialog.destroy()

    def on_clear_quote_file(self, _button):
        self.cfg["quote_file"] = ""
        self.lbl_quote_file.set_text("Puntos completos: sin archivo")
        self.on_change()
        self.status("Usando los fragmentos incluidos.")

    # -- eventos
    def on_change(self, *_):
        if self.loading:
            return
        self.read_ui()
        if len(self.variants) != self.cfg["rounds"] * 2:
            self.variants = pomodoro.variant(self.cfg["rounds"])
        save_conf(self.cfg)
        if self.preview_timer:
            GLib.source_remove(self.preview_timer)
        self.preview_timer = GLib.timeout_add(350, self.refresh_preview)

    def on_variant(self, _b):
        self.variants = pomodoro.variant(self.sp_rounds.get_value_as_int())
        self.refresh_preview()

    def on_preset(self, _b, mins):
        self.loading = True
        self.sp_h.set_value(mins // 60)
        self.sp_m.set_value(mins % 60)
        self.sp_s.set_value(0)
        self.loading = False
        self.on_change()

    def on_reset(self, _b):
        keep = {k: self.cfg[k] for k in ("device_ip", "devices")}
        self.cfg = dict(DEFAULTS, **keep)
        save_conf(self.cfg)
        self.loading = True
        c = self.cfg
        self.cb_mode.set_active_id(c["mode"])
        self.focus_m.set_value(c["focus"] // 60); self.focus_s.set_value(c["focus"] % 60)
        self.rest_m.set_value(c["rest"] // 60); self.rest_s.set_value(c["rest"] % 60)
        self.sp_rounds.set_value(c["rounds"])
        self.sw_quotes.set_active(c["quotes_enabled"])
        self.lbl_quote_file.set_text("Puntos completos: sin archivo")
        self.variants = pomodoro.variant(c["rounds"])
        self.sp_h.set_value(c["h"]); self.sp_m.set_value(c["m"]); self.sp_s.set_value(c["s"])
        self.en_title.set_text(c["title"]); self.en_msg.set_text(c["end_msg"])
        self.cb_font.set_active_id(c["font"]); self.sc_size.set_value(c["size"])
        self.cl_fg.set_rgba(rgba(c["fg"])); self.cl_bg.set_rgba(rgba(c["bg"]))
        self.sw_alert.set_active(c["alert_on"]); self.sp_alert.set_value(c["alert_min"])
        self.cl_alert.set_rgba(rgba(c["alert_color"]))
        self.sw_bar.set_active(c["bar"]); self.cl_bar.set_rgba(rgba(c["bar_color"]))
        self.cb_sound.set_active_id(c["sound"])
        self.sw_brown.set_active(c["brown_noise"]); self.sw_countdown.set_active(c["countdown_sound"])
        self.cb_res.set_active_id(c["res"])
        self.loading = False
        self.refresh_preview()

    def on_preview_tab(self, *_):
        self.preview_at = self.pv_stack.get_visible_child_name()
        self.refresh_preview()

    def refresh_preview(self):
        self.preview_timer = None
        try:
            cfg = self.snapshot_config()
        except ValueError as exc:
            self.status(str(exc))
            return False
        T = total_secs(cfg) if cfg["mode"] == "classic" else (cfg["focus"] + cfg["rest"]) * cfg["rounds"]
        if T <= 0 or (cfg["mode"] == "pomodoro" and (cfg["focus"] <= 0 or cfg["rest"] <= 0)):
            self.status("Poné una duración mayor a cero.")
            return False
        second = {"start": 0,
                  "alert": max(T - int(cfg["alert_min"]) * 60, 0) if cfg["alert_on"] else T // 2,
                  "quote": T // 2,
                  "quote_rest": T // 2,
                  "end": T}[self.preview_at]
        if self.preview_at in ("quote", "quote_rest") and cfg["mode"] == "pomodoro":
            import frases
            side = 0 if self.preview_at == "quote" else 1
            duration = cfg["focus"] if side == 0 else cfg["rest"]
            agenda = frases.agenda(duration, side, self.variants[side], cfg.get("quote_texts")) if cfg["quotes_enabled"] else []
            # Show the second quote when available, just after its transition.
            index = 1 if len(agenda) > 1 else 0
            second = (cfg["focus"] if side else 0) + (math.ceil((agenda[index][0] + (12 if index else 0)) / pomodoro.FPS) if agenda else 0)
            if not agenda:
                self.status("Activá las frases para verlas en la vista previa.")

        self.preview_serial += 1
        serial = self.preview_serial
        variants = list(self.variants)
        def done(path, err):
            if serial != self.preview_serial:
                return
            if err:
                self.status(f"Error en vista previa: {err}")
                return
            pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(str(path), 560, 315, True)
            self.img.set_from_pixbuf(pb)

        in_bg(lambda: pomodoro.preview(cfg, variants, min(second * 24, T * 24 - 1)) if cfg["mode"] == "pomodoro" else render_preview(cfg, second), done)
        return False

    def on_scan(self, _b):
        self.bt_scan.set_sensitive(False)
        self.status("Buscando televisores…")

        def done(devs, err):
            self.bt_scan.set_sensitive(True)
            if err or not devs:
                self.status(f"No encontré televisores. {err or ''}")
                return
            self.cfg["devices"] = devs
            self.fill_devices(devs, self.cfg["device_ip"] or devs[0]["ip"])
            if not self.cb_tv.get_active_id():
                self.cb_tv.set_active(0)
            self.read_ui()
            save_conf(self.cfg)
            self.status(f"Encontré {len(devs)} televisor(es).")
            self.start_polling()

        in_bg(scan_devices, done)

    def on_cast(self, _b):
        if self.renderer:  # está generando: el botón cancela
            self.renderer.cancel()
            return
        try:
            cfg = self.snapshot_config()
        except ValueError as exc:
            self.status(str(exc))
            return
        save_conf(self.cfg)
        if (total_secs(cfg) <= 0 if cfg["mode"] == "classic" else cfg["focus"] <= 0 or cfg["rest"] <= 0):
            self.status("Poné una duración mayor a cero.")
            return
        if not cfg["device_ip"]:
            self.status("Elegí un televisor (botón Buscar).")
            return
        self.renderer = Renderer()
        variants = list(self.variants)
        duration = total_secs(cfg) if cfg["mode"] == "classic" else (cfg["focus"] + cfg["rest"]) * cfg["rounds"]
        self.bt_cast.set_label("✕  Cancelar")
        self.progress.show()
        self.progress.set_fraction(0)
        self.progress.set_text("Generando video…")
        self.status(f"Generando timer de {fmt(duration)}…")

        def progress(frac):
            GLib.idle_add(lambda: (self.progress.set_fraction(min(frac, 1)),
                                   self.progress.set_text(f"Generando video… {int(frac * 100)}%")) and False)

        def work():
            path = self.renderer.render(cfg, progress) if cfg["mode"] == "classic" else pomodoro.render(cfg, variants, progress, self.renderer)
            if self.renderer.cancelled:
                raise RuntimeError("Cancelado")
            start_cast(cfg["device_ip"], path)
            return path

        def done(path, err):
            self.renderer = None
            self.bt_cast.set_label("▶  Transmitir")
            self.progress.hide()
            if err:
                self.status(f"No se pudo: {err}")
                return
            self.status(f"Transmitiendo {fmt(duration)} a {self.cb_tv.get_active_text()}.")
            self.start_polling()

        in_bg(work, done)

    def on_control(self, _b, cmd):
        ip = self.cb_tv.get_active_id()
        if not ip:
            return

        def work():
            code, out = catt("-d", ip, cmd)
            if cmd == "stop":
                kill_previous()
            return code, out

        def done(res, err):
            if err or res[0]:
                self.status(f"El TV no respondió a «{cmd}». {err or res[1][-200:]}")
            self.poll_once()

        in_bg(work, done)

    def on_volume(self, _s):
        if self.loading:
            return
        if self.vol_timer:
            GLib.source_remove(self.vol_timer)
        self.vol_timer = GLib.timeout_add(400, self.apply_volume)

    def apply_volume(self):
        self.vol_timer = None
        ip = self.cb_tv.get_active_id()
        if ip:
            in_bg(lambda: catt("-d", ip, "volume", str(int(self.sc_vol.get_value()))))
        return False

    # -- estado del TV
    def start_polling(self):
        if not self.poll_id:
            self.poll_id = GLib.timeout_add_seconds(5, self.poll_once)
        self.poll_once()

    def poll_once(self):
        ip = self.cb_tv.get_active_id()
        if not ip:
            return True

        def done(res, err):
            if err or res[0]:
                self.lbl_tv.set_text("TV: sin conexión o en reposo")
                return
            st = parse_status(res[1])
            state = {"PLAYING": "reproduciendo", "PAUSED": "en pausa", "BUFFERING": "cargando",
                     "IDLE": "libre"}.get(st.get("State", ""), st.get("State", "libre").lower())
            txt = f"TV: {state}"
            if st.get("Title", "").startswith("timer-") and "Remaining time" in st:
                txt += f" · timer · faltan {st['Remaining time']} (incluye {HOLD}s de cierre)"
            elif st.get("Title"):
                txt += f" · {st['Title']}"
            self.lbl_tv.set_text(txt)
            if "Volume" in st and self.vol_timer is None:
                self.loading = True
                self.sc_vol.set_value(int(st["Volume"]))
                self.loading = False

        in_bg(lambda: catt("-d", ip, "status", timeout=10), done)
        return True

    def on_quit(self, *_):
        if self.renderer:
            self.renderer.cancel()
        self.read_ui()
        save_conf(self.cfg)
        Gtk.main_quit()


def main():
    CACHE.mkdir(parents=True, exist_ok=True)
    win = App()
    win.show_all()
    Gtk.main()


if __name__ == "__main__":
    main()
