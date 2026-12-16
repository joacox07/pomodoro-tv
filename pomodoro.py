"""Frame-accurate Pomodoro video generation, shared by preview and export."""
import hashlib
from concurrent.futures import ThreadPoolExecutor, as_completed
import threading
import json
import math
import os
import random
import shutil
import subprocess
import tempfile
import uuid
import textwrap
import frases
from pathlib import Path

FPS = 24
CHUNK_SECONDS = 120  # divide long stages so all CPU cores can help
ENGINE_VERSION = 34
EFFECTS = ('ring', 'water', 'rain', 'hourglass', 'segments', 'orbit', 'stars', 'bloom', 'ripples', 'mosaic')
SAINTS = ('jose', 'francisco', 'maria', 'miguel', 'espiritu', 'josemaria', 'teresa', 'agustin', 'alvaro', 'pedro', 'tomas', 'francisco_sales')
_saint_queue = []
_last_saint = None
_file_lock = threading.RLock()
# Background, foreground, muted. All combinations keep white text legible.
PALETTES = (('101B30','56D9FF','28566A'), ('27172E','FF94C2','704058'),
            ('10271F','7EF0B1','315B49'), ('2C2010','FFD16D','6C5530'),
            ('1D1C3A','B9ADFF','514D76'), ('2B1718','FF9D85','71443D'),
            ('10283A','82D0F5','386277'), ('301A2B','F4A6DF','764764'),
            ('1B2813','D1ED8A','536A35'), ('282020','F0B994','6A4E43'))
_effect_queue = []
_used = set()

def variant(rounds):
    """Deal effects without replacement; exhaust all pairs before reusing one."""
    global _effect_queue, _saint_queue, _last_saint
    if not 1 <= int(rounds) <= 18:
        raise ValueError('Las rondas deben estar entre 1 y 18')
    result = []
    for _ in range(int(rounds) * 2):
        if not _effect_queue:
            _effect_queue = list(EFFECTS)
            random.shuffle(_effect_queue)
        eligible = [e for e in _effect_queue if sum(pair[0] == e for pair in result) < len(PALETTES)]
        if not eligible:
            # Complete this deal with an effect that still has unused pairs.
            eligible = [e for e in EFFECTS if sum(pair[0] == e for pair in result) < len(PALETTES)]
        effect = eligible[-1]
        if effect in _effect_queue:
            _effect_queue.remove(effect)
        available = [i for i in range(len(PALETTES)) if (effect, i) not in _used and (effect, i) not in result]
        if not available:
            # An effect has exhausted its palettes. Start a new cycle for it.
            _used.difference_update({p for p in _used if p[0] == effect})
            available = [i for i in range(len(PALETTES)) if (effect, i) not in result]
        pair = (effect, random.choice(available))
        _used.add(pair)
        result.append(pair)
    # The figure deck is independent of the effect/palette deck.
    selected = []
    for effect, palette in result:
        if not _saint_queue:
            _saint_queue = list(SAINTS)
            random.shuffle(_saint_queue)
            if _saint_queue[-1] == _last_saint:
                _saint_queue[0], _saint_queue[-1] = _saint_queue[-1], _saint_queue[0]
        character = _saint_queue.pop()
        selected.append((effect, palette, character, random.getrandbits(64)))
        _last_saint = character
    return selected

def stage_at(cfg, frame):
    focus, rest = int(cfg['focus']), int(cfg['rest'])
    if focus <= 0 or rest <= 0 or int(cfg['rounds']) <= 0:
        raise ValueError('Las duraciones y las rondas deben ser mayores que cero')
    cycle = (focus + rest) * FPS
    if frame < 0 or frame >= cycle * int(cfg['rounds']):
        raise ValueError('Cuadro fuera del video')
    rnd, pos = divmod(int(frame), cycle)
    if pos < focus * FPS:
        return rnd * 2, pos, focus
    return rnd * 2 + 1, pos - focus * FPS, rest

def _escape(s):
    return s.replace('\\', '\\\\').replace(':', '\\:').replace(',', '\\,')

def _mask(effect, duration, offset, size, step=1):
    # N is the frame number, so all animation and countdown share a single clock.
    n = f'(N*{step}+{offset})'
    p = f'({n}/{duration*FPS})'
    c = size / 2
    x, y = f'(X-{c})', f'(Y-{c})'
    r = f'hypot({x},{y})'
    R = size * .46
    angle = f'mod(atan2({x},-{y})+2*PI,2*PI)'
    if effect == 'ring':
        return f'between({r},{R*.87},{R})*lt({angle},2*PI*(1-{p}))'
    if effect == 'water':
        return f'lt({r},{R*.89})*gt(Y,{size*.93}-{p}*{size*.86}+{size*.025}*sin(X/{size*.06}+{n}/12))'
    if effect == 'rain':
        pool = f'gt(Y,{size*.91}-{p}*{size*.35})'
        drops = f'lt(mod(X+floor(Y/{size*.22})*{size*.19},{size*.23}),{size*.012})*lt(mod(Y+{n}*3,{size*.23}),{size*.065})'
        return f'lt({r},{R*.89})*max({pool},{drops})'
    if effect == 'hourglass':
        # Two triangular chambers with sand transferred from top to bottom.
        top = f'lt(Y,{c})*lt(abs({x}),({c}-Y)*.65)*gt(Y,{c}-{c*.72}*(1-{p}))'
        bottom = f'gte(Y,{c})*lt(abs({x}),(Y-{c})*.65)*gt(Y,{size*.86}-{p}*{c*.72})'
        stream = f'lt(abs({x}),{size*.008})*between(Y,{c*.45},{c*1.5})'
        return f'lt({r},{R*.89})*max(max({top},{bottom}),{stream})'
    if effect == 'segments':
        return f'between({r},{R*.78},{R})*lt(mod({angle},2*PI/12),2*PI/12*.72)*lt(floor({angle}/(2*PI/12)),ceil(12*(1-{p})))'
    if effect == 'stars':
        cell = size / 7
        dot = f'lt(hypot(mod(X,{cell})-{cell/2},mod(Y,{cell})-{cell/2}),{size*.012})'
        order = f'mod(floor(X/{cell})*7+floor(Y/{cell})*11,31)/31'
        return f'lt({r},{R*.88})*{dot}*lt({order},{p})'
    if effect == 'bloom':
        flower = f'{R*.85}*{p}*(.58+.42*cos(6*{angle}))'
        return f'lt({r},{flower})*gt({r},{R*.05})'
    if effect == 'ripples':
        ring = f'lt(mod({r}-{n}*.45+{R*20},{R*.19}),{size*.013})'
        return f'lt({r},{R*.87})*lt({r},{R*.87}*{p})*{ring}'
    if effect == 'mosaic':
        cell = size / 9
        tile = f'lt(mod(X,{cell}),{cell*.77})*lt(mod(Y,{cell}),{cell*.77})'
        order = f'mod(floor(X/{cell})*13+floor(Y/{cell})*7,37)/37'
        return f'lt({r},{R*.86})*{tile}*lt({order},{p})'
    return f'between({r},{R*.76},{R})*lt(abs(mod({angle}+PI/12,2*PI/12)-PI/12),.075)*lt(floor(({angle}+PI/12)/(2*PI/12)),ceil(12*{p}))'

FADE_FRAMES = 24  # one second on either side of a change


def quote_timeline(cfg, variants):
    """Quote intervals on the global video clock, including crossfade widths."""
    entries = []
    stage_start = 0
    for stage, item in enumerate(variants):
        side = stage % 2
        duration = int(cfg['focus' if side == 0 else 'rest'])
        for start, end, quote in frases.agenda(duration, side, item, cfg.get('quote_texts')):
            entries.append((stage_start + start, stage_start + end, quote, len(entries) % 2))
        stage_start += duration * FPS
    result = []
    for i, (start, end, quote, position) in enumerate(entries):
        length = end - start
        fade_in = min(FADE_FRAMES, length // 2, (entries[i-1][1]-entries[i-1][0]) // 2) if i else 0
        fade_out = min(FADE_FRAMES, length // 2, (entries[i+1][1]-entries[i+1][0]) // 2) if i+1 < len(entries) else 0
        result.append((start, end, quote, position, fade_in, fade_out))
    return result


def _quote_plan(cfg, item, active, duration, stage, variants):
    if not cfg.get('quotes_enabled', True):
        return []
    if variants is None:
        # Isolated render/preview calls still use the same frame clock and layout.
        schedule = frases.agenda(duration, active, item, cfg.get('quote_texts'))
        phase = quote_phase(cfg, item, stage)
        entries = [(start, end, quote, (phase+i)%2) for i, (start, end, quote) in enumerate(schedule)]
        timeline = []
        for i, (start, end, quote, position) in enumerate(entries):
            length = end-start
            fade_in = min(FADE_FRAMES, length//2, (entries[i-1][1]-entries[i-1][0])//2) if i else 0
            fade_out = min(FADE_FRAMES, length//2, (entries[i+1][1]-entries[i+1][0])//2) if i+1 < len(entries) else 0
            timeline.append((start, end, quote, position, fade_in, fade_out))
        return timeline
    cycle = (int(cfg['focus']) + int(cfg['rest'])) * FPS
    stage_start = (stage // 2) * cycle + (int(cfg['focus'])*FPS if stage % 2 else 0)
    stage_end = stage_start + duration * FPS
    return [(start-stage_start, end-stage_start, quote, pos, fade_in, fade_out)
            for start,end,quote,pos,fade_in,fade_out in quote_timeline(cfg, variants)
            if end+fade_out > stage_start and start-fade_in < stage_end]


def _quote_alpha(start, end, fade_in, fade_out, offset):
    """FFmpeg expression whose crossfading neighbours always sum to one."""
    frame = f'(n*2+{offset})'
    incoming = f'min(1,max(0,({frame}-({start-fade_in}))/{2*fade_in}))' if fade_in else '1'
    outgoing = f'min(1,max(0,(({end+fade_out})-{frame})/{2*fade_out}))' if fade_out else '1'
    return f'min({incoming},{outgoing})'


def _quote_textfile(text):
    """Use text files so apostrophes, punctuation and accents stay literal in FFmpeg."""
    folder = Path.home() / '.cache' / 'timer-tv' / 'quote-text'
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / (hashlib.sha256(text.encode('utf8')).hexdigest() + '.txt')
    with _file_lock:
        if not target.exists():
            temporary = folder / (uuid.uuid4().hex + '.tmp')
            temporary.write_text(text, encoding='utf8')
            try:
                os.replace(temporary, target)
            except PermissionError:
                temporary.unlink(missing_ok=True)
                if not target.exists(): raise
    return target.as_posix().replace(':', '\\:').replace("'", "\\'")


def quote_pages(text):
    """Three readable lines per page, without dropping any part of the point."""
    lines = textwrap.wrap(text, width=58, break_long_words=True, break_on_hyphens=False) or ['']
    return [lines[i:i+3] for i in range(0, len(lines), 3)]


def _page_alpha(index, count, start, end, offset):
    if count == 1:
        return '1'
    period = max(1, min(12*FPS, (end-start)//count))
    fade = min(FPS//2, period//4)
    elapsed = f'max(0,n*2+{offset}-{start})'
    if not fade:
        return f'eq(mod(floor({elapsed}/{period}),{count}),{index})'
    cycle = period * count
    position = f'mod({elapsed}-{index*period}+{fade}+{cycle},{cycle})'
    envelope = f'if(lt({position},{period+2*fade}),min(1,min({position}/{2*fade},({period+2*fade}-{position})/{2*fade})),0)'
    return f'if(lt({elapsed},{fade}),{1 if index == 0 else 0},{envelope})'


def sprite_timing(item):
    """Pick a deterministic but varied action period and phase per stage."""
    seed = int(item[3]) if len(item) > 3 else 0
    period = (34 + seed % 19) * FPS
    return period, (seed // 19) % period


def sprite_pose(item, frame):
    """Quiet, repeatable gestures; the item's random seed fixes the timing."""
    period, shift = sprite_timing(item)
    phase = (int(frame) + shift) % period
    return 1 if phase < 8 else 2 if phase < 20 else 3 if phase < 28 else 0


def _visible_pages(count, start, end, offset, frames):
    """Pages whose alpha may be nonzero during this output-frame interval."""
    if count <= 1:
        return {0}
    period=max(1,min(12*FPS,(end-start)//count))
    fade=min(FPS//2,period//4)
    cycle=period*count
    lo=max(0,offset-start)
    hi=max(0,offset+max(1,frames)-1-start)
    if hi-lo >= cycle:
        return set(range(count))
    visible=set()
    for index in range(count):
        origin=index*period-fade
        k=(lo-origin)//cycle
        for turn in (k-1,k,k+1):
            first=origin+turn*cycle
            last=(index+1)*period+fade+turn*cycle
            if first<=hi and last>=lo:
                visible.add(index)
                break
    if lo<fade:
        visible.add(0)
    return visible


def _graph(cfg, item, active, duration, offset):
    offset -= offset % 2  # preview matches each duplicated output frame
    output_w, output_h = {'720': (1280,720), '1080': (1920,1080)}[str(cfg['res'])]
    # Compose the pixel-art scene at half resolution, then enlarge without blur.
    # All effects, text, images and previews use the same 24 fps frame clock.
    W, H = output_w // 4, output_h // 4
    effect, palette = item[:2]
    bg, accent, muted = PALETTES[int(palette)]
    size = round(H*.49/2)*2
    fill = accent if active == 0 else bg
    active_bg = bg if active == 0 else accent
    inactive_bg = accent if active == 0 else bg
    rgb = [int(fill[i:i+2],16) for i in (0,2,4)]
    dark = [int(active_bg[i:i+2],16) for i in (0,2,4)]
    inactive_dark = [int(inactive_bg[i:i+2],16) for i in (0,2,4)]
    # Pixel-art animation is sampled at 12 fps; frames, text and fades remain at 24 fps.
    # Snap preview offsets to the same animation frame used in the video.
    animation_offset = offset - offset % 2
    mask = _mask(effect, duration, animation_offset, size, step=2)
    border = f'between(hypot(X-{size/2},Y-{size/2}),{size*.435},{size*.46})'
    mask = f'max({mask},{border})'
    geq = ':'.join(f"{ch}='{a}'" for ch,a in zip('rgb',rgb)) + f":a='if({_escape(mask)},255,0)'"
    dimhex = bg if active == 0 else muted
    dim = [int(dimhex[i:i+2],16) for i in (0,2,4)]
    inactive_geq = ':'.join(f"{ch}='{a}'" for ch,a in zip('rgb',dim)) + f":a='if({_escape(border)},255,0)'"
    x = round(W*(.25 if active == 0 else .75)-size/2)
    y = round(H*.21)
    font_path = (Path(__file__).resolve().parent / 'assets' / 'PressStart2P-Regular.ttf').as_posix().replace(':', '\\:').replace("'", "\\'")
    font = f"fontfile='{font_path}':"
    # Environmental layers live on the active half, behind the transparent circle.
    # Fixed strips / drops use frame-based enable expressions so preview and export agree.
    left = active * (W // 2)
    decorations = []
    if effect == 'water':
        pass  # The continuous tide is composited below.
    elif effect == 'rain':
        # Staggered drops fall across the whole active panel; puddles grow below.
        for i in range(15):
            px = left + int((i + .5) * (W / 2) / 15)
            for j in range(9):
                yy = int((j + .3) * H / 9)
                phase = (i * 7 + j * 3) % 18
                en = f'lt(mod(n*2+{animation_offset}+{phase},18),4)'
                decorations.append(f"drawbox=x={px}:y={yy}:w={max(2,W//850)}:h={max(7,H//55)}:color=0x{fill}@0.42:t=fill:enable='{_escape(en)}'")
        for i in range(12):
            width = int((W//2)*(.10+.036*i))
            en = f'gte((n*2+{animation_offset})/{duration*FPS},{(i+1)/12})'
            decorations.append(f"drawbox=x={left+(W//2-width)//2}:y={int(H*.965)-i//3*3}:w={width}:h=2:color=0x{fill}@0.35:t=fill:enable='{_escape(en)}'")
    elif effect in ('orbit', 'segments'):
        # A quiet frame of markers complements the circle; only the active side moves.
        for i in range(20):
            py = int(H * (.14 + .69 * i / 19))
            threshold = (i + 1) / 20
            en = (f'gte((n*2+{animation_offset})/{duration*FPS},{threshold})' if effect == 'orbit'
                  else f'lt((n*2+{animation_offset})/{duration*FPS},{threshold})')
            for px in (left + int(W*.035), left + W//2 - int(W*.035)):
                decorations.append(f"drawbox=x={px}:y={py}:w={max(3,W//320)}:h={max(3,W//320)}:color=0x{fill}@0.50:t=fill:enable='{_escape(en)}'")
    base = f'color=c=0x{bg}:s={W}x{H}:r=12,drawbox=x={W//2}:y=0:w={W//2}:h={H}:color=0x{accent}:t=fill'
    if decorations:
        base += ',' + ','.join(decorations)
    if effect == 'water':
        # A low-resolution alpha layer, bilinearly enlarged, produces a soft moving
        # surface over the whole panel while keeping the expensive work bounded.
        sw, sh = max(2, W // 8), max(2, H // 4)
        wave = f'gte(Y,{sh}-(N*2+{animation_offset})*{sh}/{duration*FPS}+2.5*sin(X/13.5+(N*2+{animation_offset})/17)+sin(X/5.5-(N*2+{animation_offset})/23))'
        rgb_tide = [int(fill[i:i+2],16) for i in (0,2,4)]
        tide_geq = ':'.join(f"{ch}='{value}'" for ch,value in zip('rgb', rgb_tide)) + f":a='if({_escape(wave)},40,0)'"
        base += (f'[flat];color=c=black:s={sw}x{sh}:r=12,format=gbrap,geq={tide_geq},'
                 f'scale={W//2}:{H}:flags=bilinear[tide];[flat][tide]overlay={left}:0')
    filters = [base + '[base]',
               f'color=c=black:s={size}x{size}:r=12,format=gbrap,geq={geq}[effect]',
               f'color=c=black:s={size}x{size}:r=1,format=gbrap,geq={inactive_geq},fps=12[inactive]',
               f'[base][effect]overlay={x}:{y}:shortest=1[tmp]',
               f'[tmp][inactive]overlay={round(W*(.75 if active == 0 else .25)-size/2)}:{y}:shortest=1,scale={W*2}:{H*2}:flags=neighbor']
    # Draw the lettering and sprites at half output resolution for readability.
    W, H, size, y = W*2, H*2, size*2, y*2
    # Each quote owns a contiguous frame interval; labels occupy the opposite edge.
    chunk_frames = int(cfg.get('_chunk_frames', duration*FPS))
    schedule = [q for q in cfg.get('_quote_plan', [])
                if q[1]+q[5] > offset and q[0]-q[4] < offset+chunk_frames]
    box_layers = []
    for side, label in enumerate(('FOCO', 'DESCANSO')):
        cx = W*(.25 if side == 0 else .75)
        selected = side == active
        textcolor = ('white' if selected else '0xAAB8C6') if side == 0 else '0x' + bg
        if schedule:
            for start, end, _, position, fade_in, fade_out in schedule:
                label_y = .87 if position else .09
                enable = _escape(f'gte(n*2+{offset},{start-fade_in})*lt(n*2+{offset},{end+fade_out})')
                alpha = _escape(_quote_alpha(start, end, fade_in, fade_out, offset))
                filters.append(f"drawtext={font}text='{label}':fontcolor={textcolor}:fontsize={int(H*.035)}:x={int(cx)}-text_w/2:y={int(H*label_y)}:alpha='{alpha}':enable='{enable}'")
        else:
            filters.append(f"drawtext={font}text='{label}':fontcolor={textcolor}:fontsize={int(H*.035)}:x={int(cx)}-text_w/2:y={int(H*.09)}")
        sec = f'({duration}-floor((n*2+{offset})/24))' if selected else str(int(cfg['focus' if side == 0 else 'rest']))
        text = '%{eif\\:floor(' + sec + '/60)\\:d\\:2}\\:%{eif\\:mod(' + sec + ',60)\\:d\\:2}'
        filters.append(f"drawtext={font}text='{text}':fontcolor={textcolor}:fontsize={int(H*.105)}:x={int(cx)}-text_w/2:y={int(H*.70)}")
    if schedule:
        for start, end, quote, position, fade_in, fade_out in schedule:
            enable = f'gte(n*2+{offset},{start-fade_in})*lt(n*2+{offset},{end+fade_out})'
            alpha_expr = _quote_alpha(start, end, fade_in, fade_out, offset)
            alpha = _escape(alpha_expr)
            top = position == 1
            box_y, line_y, credit_y = (.018, .032, .115) if top else (.81, .825, .91)
            # Animate the alpha of a tiny RGBA source, then enlarge it. This avoids
            # the visible steps caused by stacking fixed-opacity rectangles.
            box_layers.append((int(W*.04), int(H*box_y), int(W*.92), int(H*.14), enable, alpha_expr))
            pages = quote_pages(quote.texto)
            visible_pages = _visible_pages(len(pages), start, end, offset, chunk_frames)
            for page_index, lines in enumerate(pages):
                if page_index not in visible_pages:
                    continue
                page_alpha = _page_alpha(page_index, len(pages), start, end, offset)
                combined_alpha = _escape(f'({alpha_expr})*({page_alpha})')
                for line_index, line in enumerate(lines):
                    path = _quote_textfile(line)
                    filters.append(f"drawtext={font}textfile='{path}':expansion=none:fontcolor=white:fontsize={int(H*.023)}:x=(w-text_w)/2:y={int(H*(line_y+line_index*.027))}:alpha='{combined_alpha}':enable='{_escape(enable)}'")
                if len(pages) > 1:
                    page_label = f'{page_index+1}/{len(pages)}'
                    filters.append(f"drawtext={font}text='{page_label}':fontcolor=0xBDD8E8:fontsize={int(H*.019)}:x={int(W*.90)}-text_w:y={int(H*credit_y)}:alpha='{combined_alpha}':enable='{_escape(enable)}'")
            credit = quote.autor + ' - ' + quote.referencia
            filters.append(f"drawtext={font}text='{_escape(credit)}':expansion=none:fontcolor=0xBDD8E8:fontsize={int(H*.020)}:x=(w-text_w)/2:y={int(H*credit_y)}:alpha='{alpha}':enable='{_escape(enable)}'")
    filters.append(f"drawtext={font}text='RONDA {int(cfg.get('_round', 0))+1} / {int(cfg['rounds'])}':fontcolor=white:box=1:boxcolor=0x{bg}@0.85:boxborderw=5:fontsize={int(H*.020)}:x=(w-text_w)/2:y={int(H*.965)}")
    # Keep the sprite and visual effects on the same coarse four-pixel grid.
    # The hourglass needs more clear space around the central picture.
    sizes = [round(H * (.20 if effect == 'hourglass' and active == side else .31) / 2) * 2
             for side in (0, 1)]
    def sprite(index, x, label):
        icon_size = sizes[index]
        crop = ''
        if cfg.get('_animated_side', -1) == index:
            period, shift = sprite_timing(item)
            phase = f'mod(n*2+{offset}+{shift},{period})'
            pose = f'if(lt({phase},8),1,if(lt({phase},20),2,if(lt({phase},28),3,0)))'
            crop = f"crop=iw/4:ih:x='(iw/4)*({_escape(pose)})':y=0,"
        return (f'[{index}:v]format=rgba,' + crop +
                f'scale={icon_size//2}:{icon_size//2}:flags=neighbor,'
                f'scale={icon_size}:{icon_size}:flags=neighbor[{label}]')
    first = ';'.join(filters[:4]) + ';' + filters[4] + '[quote_base0]'
    for box_index, (box_x, box_y, box_w, box_h, enable, opacity) in enumerate(box_layers):
        # geq uses N for its frame index, whereas drawtext/overlay use n.
        alpha_n = _escape(opacity.replace('(n*2+', '(N*2+'))
        first += (f";color=c=black:s=2x2:r=12,format=gbrap,"
                  f"geq=r=16:g=21:b=33:a='240*({alpha_n})',"
                  f"scale={box_w}:{box_h}:flags=neighbor[quote_box{box_index}]"
                  f";[quote_base{box_index}][quote_box{box_index}]overlay={box_x}:{box_y}:shortest=1:enable='{_escape(enable)}'[quote_base{box_index+1}]")
    first += f';[quote_base{len(box_layers)}]' + ','.join(filters[5:]) + '[scene]' 
    x0, x1 = (int(W * (.25 if side == 0 else .75) - sizes[side]/2) for side in (0, 1))
    y0, y1 = (int(y + (size - sizes[side]) / 2) for side in (0, 1))
    return (first + ';' + sprite(0, 0, 'focusicon') + ';' + sprite(1, 992, 'resticon')
            + f';[scene][focusicon]overlay={x0}:{y0}:shortest=1[scene2]'
            + f';[scene2][resticon]overlay={x1}:{y1}:shortest=1,scale={output_w}:{output_h}:flags=neighbor[v]')


def quote_phase(cfg, item, stage):
    """Keep the alternating layout continuous across focus and rest stages."""
    focus_count = len(frases.agenda(cfg['focus'], 0, item))
    rest_count = len(frases.agenda(cfg['rest'], 1, item))
    return ((stage // 2) * (focus_count + rest_count) + (focus_count if stage % 2 else 0)) % 2


def _command(cfg, item, stage, offset, frames, output, png=False, variants=None):
    duration = int(cfg['focus' if stage % 2 == 0 else 'rest'])
    plan = _quote_plan(cfg, item, stage % 2, duration, stage, variants)
    cfg = dict(cfg, _round=stage//2, _quote_plan=plan, _chunk_frames=frames)
    assets = Path(__file__).resolve().parent / 'assets'
    if len(item) > 2:
        character = item[2]
        if character not in SAINTS:
            raise ValueError('Figura desconocida')
        focus_asset = assets / 'santos' / (character + '-focus.png')
        rest_asset = assets / 'santos' / (character + '-rest.png')
    else:
        # Backwards compatibility for saved/test variants from before the saint deck.
        focus_asset, rest_asset = assets / 'focus-pixel.png', assets / 'rest-pixel.png'
    active_side = stage % 2
    animation = (assets / 'sprites' / (str(item[2]) + ('-rest-v1.png' if active_side else '-focus-v1.png'))
                 if len(item) > 2 else None)
    animated = animation is not None and animation.is_file()
    if animated:
        if active_side == 0: focus_asset = animation
        else: rest_asset = animation
    cfg['_animated_side'] = active_side if animated else -1
    graph = _graph(cfg, item, active_side, duration, offset)
    cmd = ['ffmpeg','-y','-nostats','-loglevel','error', '-threads','1',
           '-loop','1','-framerate',('12' if animated and active_side == 0 else '1'),'-i',str(focus_asset),
           '-threads','1','-loop','1','-framerate',('12' if animated and active_side == 1 else '1'),'-i',str(rest_asset),
           '-filter_complex_threads','2']
    if len(graph) > 12000:
        # Windows limits command-line length; long points can produce large graphs.
        folder = Path.home() / '.cache' / 'timer-tv' / 'graphs'
        folder.mkdir(parents=True, exist_ok=True)
        graph_file = folder / (hashlib.sha256(graph.encode('utf8')).hexdigest() + '.txt')
        with _file_lock:
            if not graph_file.exists():
                temporary = folder / (uuid.uuid4().hex + '.tmp')
                temporary.write_text(graph, encoding='utf8')
                try:
                    os.replace(temporary, graph_file)
                except PermissionError:
                    temporary.unlink(missing_ok=True)
                    if not graph_file.exists(): raise
        cmd += ['-filter_complex_script', str(graph_file)]
    else:
        cmd += ['-filter_complex', graph]
    cmd += ['-map','[v]', '-frames:v',str(frames)]
    if png:
        return cmd + ['-threads','1',str(output)]
    return cmd + ['-progress','pipe:1','-c:v','libx264','-threads','2','-x264-params','threads=2:lookahead_threads=1','-preset','veryfast','-pix_fmt','yuv420p','-r','24',str(output)]

def ffmpeg_process_options():
    """Keep FFmpeg's console hidden when a GUI app launches it on Windows."""
    return {'creationflags': getattr(subprocess, 'CREATE_NO_WINDOW', 0)} if os.name == 'nt' else {}


def preview(cfg, variants, frame):
    stage, offset, _ = stage_at(cfg, int(frame))
    folder = Path.home()/'.cache'/'timer-tv'/'preview'
    folder.mkdir(parents=True, exist_ok=True)
    key = hashlib.sha256(json.dumps([ENGINE_VERSION,cfg,variants,frame],sort_keys=True).encode()).hexdigest()[:20]
    out = folder / f'pomodoro-{key}-{uuid.uuid4().hex[:8]}.png'
    p = subprocess.run(_command(cfg,variants[stage],stage,offset,1,out,True,variants),capture_output=True,text=True,**ffmpeg_process_options())
    if p.returncode: raise RuntimeError(p.stderr[-2000:])
    return out

def render(cfg, variants, on_progress, renderer):
    try:
        import fast_pomodoro
    except ImportError:
        fast_pomodoro = None
    if fast_pomodoro is not None:
        return fast_pomodoro.render(cfg, variants, on_progress, renderer)
    total = (int(cfg['focus'])+int(cfg['rest']))*int(cfg['rounds'])*FPS
    stage_at(cfg,0)
    if len(variants) != int(cfg['rounds'])*2: raise ValueError('Faltan variantes')
    cache = Path.home()/'.cache'/'timer-tv'
    cache.mkdir(parents=True,exist_ok=True)
    key = hashlib.sha256(json.dumps([ENGINE_VERSION,cfg,variants],sort_keys=True).encode()).hexdigest()[:16]
    out = cache/f'pomodoro-{key}.mp4'
    if out.exists(): return out
    work = Path(tempfile.mkdtemp(prefix='pomodoro-',dir=cache))
    done = 0
    try:
        # Split long stages into independent, frame-aligned chunks. This also
        # parallelizes a session with only one long focus or rest stage.
        jobs = []
        for stage, item in enumerate(variants):
            frames = int(cfg['focus' if stage % 2 == 0 else 'rest']) * FPS
            for offset in range(0, frames, CHUNK_SECONDS * FPS):
                jobs.append((stage, item, offset, min(CHUNK_SECONDS * FPS, frames-offset)))
        progress_lock = threading.Lock()
        frame_counts = [0] * len(jobs)
        def render_chunk(index, stage, item, offset, frames):
            if renderer.cancelled:
                raise RuntimeError('Cancelado')
            part = work / f'{index:05}.mp4'
            p = subprocess.Popen(_command(cfg,item,stage,offset,frames,part,variants=variants),
                                 stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,**ffmpeg_process_options())
            renderer.procs.append(p)
            if renderer.cancelled and p.poll() is None:
                p.terminate()
            try:
                for line in p.stdout:
                    if line.startswith('frame='):
                        with progress_lock:
                            frame_counts[index] = min(frames, int(line.split('=')[1]))
                            on_progress(min(1, sum(frame_counts) / total))
                err = p.stderr.read()
                p.wait()
            finally:
                p.stdout.close()
                p.stderr.close()
            if renderer.cancelled: raise RuntimeError('Cancelado')
            if p.returncode: raise RuntimeError(err[-2000:] or 'Error de FFmpeg')
            with progress_lock:
                frame_counts[index] = frames
                on_progress(min(1, sum(frame_counts) / total))
            return index, part
        workers = min(len(jobs), 4, max(1, (os.cpu_count() or 2) // 3))
        parts = [None] * len(jobs)
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = [pool.submit(render_chunk, index, *job) for index, job in enumerate(jobs)]
            try:
                for future in as_completed(futures):
                    index, part = future.result()
                    parts[index] = part
            except Exception:
                for process in list(renderer.procs):
                    if process.poll() is None:
                        try: process.terminate()
                        except OSError: pass
                for future in futures: future.cancel()
                raise
        listing=work/'list.txt'
        listing.write_text(''.join("file '"+p.as_posix().replace("'", "'\\''")+"'\n" for p in parts),encoding='utf-8')
        temp=work/'complete.mp4'
        cmd = ['ffmpeg','-y','-loglevel','error','-f','concat','-safe','0','-i',str(listing)]
        audio = []
        seconds = total / FPS
        if cfg.get('brown_noise'):
            cmd += ['-f','lavfi','-i',f'anoisesrc=color=brown:amplitude=0.12:sample_rate=48000:duration={seconds}:seed=19']
            audio.append(len(audio) + 1)
        if cfg.get('countdown_sound'):
            focus, rest = int(cfg['focus']), int(cfg['rest'])
            cycle = focus + rest
            # One short tone per second for the final three seconds of each stage;
            # short stages use only the seconds available. The first tone starts at 0.
            pos = f'mod(t,{cycle})'
            window = f'gte({pos},{max(0,focus-3)})*lt({pos},{focus})+gte({pos},{max(focus,cycle-3)})'
            expr = f'0.22*sin(2*PI*880*t)*lt(mod(t,1),0.12)*max(({window}),lt(t,0.12))'
            cmd += ['-f','lavfi','-i',f"aevalsrc=exprs='{expr}':s=48000:d={seconds}"]
            audio.append(len(audio) + 1)
        cmd += ['-map','0:v:0','-c:v','copy']
        if len(audio) == 2:
            cmd += ['-filter_complex','[1:a][2:a]amix=inputs=2:duration=longest:normalize=0[a]', '-map','[a]']
        elif audio:
            cmd += ['-map',f'{audio[0]}:a:0']
        if audio:
            cmd += ['-c:a','aac','-b:a','128k','-t',str(seconds)]
        cmd += ['-movflags','+faststart',str(temp)]
        p=subprocess.Popen(cmd,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,text=True,**ffmpeg_process_options())
        renderer.procs.append(p)
        _,err=p.communicate()
        if renderer.cancelled: raise RuntimeError('Cancelado')
        if p.returncode: raise RuntimeError(err[-2000:])
        shutil.move(str(temp),str(out)); on_progress(1)
        return out
    finally:
        shutil.rmtree(work,ignore_errors=True)

