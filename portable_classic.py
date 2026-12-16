"""Renderizador cl\u00e1sico compatible con Windows y Linux, sin dependencia de GTK."""
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
import textwrap
from pathlib import Path

import pomodoro

HOLD = 30
CACHE = Path.home() / '.cache' / 'timer-tv'


def duration(cfg):
    return int(cfg.get('h', 0))*3600 + int(cfg.get('m', 0))*60 + int(cfg.get('s', 0))


def graph(cfg, start):
    total = duration(cfg)
    if total <= 0:
        raise ValueError('La duraci\u00f3n debe ser mayor que cero')
    w, h = {'720': (1280,720), '1080': (1920,1080)}[str(cfg['res'])]
    remaining = f'max({total}-n-{start},0)'
    def d2(expr):
        return '%{eif\\:' + expr.replace(',', '\\,') + '\\:d\\:2}'
    if total >= 3600:
        timer = '\\:'.join((d2(f'trunc({remaining}/3600)'),d2(f'mod(trunc({remaining}/60),60)'),d2(f'mod({remaining},60)')))
        chars=8
    else:
        timer = '\\:'.join((d2(f'trunc({remaining}/60)'),d2(f'mod({remaining},60)')))
        chars=5
    fontsize = int(min(h*.34,w*.85/(chars*.6)))
    end = total if cfg.get('end_msg','').strip() else total+HOLD+1
    filters=[]
    if cfg.get('title','').strip():
        filters.append(f'drawtext=fontfile=font.ttf:textfile=title.txt:expansion=none:fontcolor=white:fontsize={int(h*.07)}:x=(w-text_w)/2:y={int(h*.09)}')
    filters.append(f"drawtext=fontfile=font.ttf:text='{timer}':fontcolor=white:fontsize={fontsize}:x=(w-text_w)/2:y=(h-text_h)/2:enable='lt(n+{start}\\,{end})'")
    if cfg.get('end_msg','').strip():
        lines=textwrap.wrap(cfg['end_msg'].strip(),width=28) or ['']
        message_size=int(min(h*.12,w*.85/max(1,len(max(lines,key=len))*.65),h*.55/(len(lines)*1.4)))
        filters.append(f"drawtext=fontfile=font.ttf:textfile=message.txt:expansion=none:fontcolor=white:fontsize={message_size}:line_spacing={max(4,message_size//4)}:x=(w-text_w)/2:y=(h-text_h)/2:enable='gte(n+{start}\\,{total})'")
    return ','.join(filters)


def command(cfg, start, frames, output, png=False):
    w,h={'720':(1280,720),'1080':(1920,1080)}[str(cfg['res'])]
    cmd=['ffmpeg','-y','-nostats','-loglevel','error','-f','lavfi','-i',f'color=c=0x101B30:s={w}x{h}:r=1:d={frames}','-vf',graph(cfg,start)]
    if png:
        return cmd + ['-frames:v','1','-threads','1',str(Path(output).resolve())]
    return cmd + ['-progress','pipe:1','-c:v','libx264','-threads','2','-preset','veryfast','-tune','stillimage','-pix_fmt','yuv420p','-r','1',str(Path(output).resolve())]


def prepare(work,cfg):
    shutil.copyfile(Path(pomodoro.__file__).resolve().parent/'assets'/'PressStart2P-Regular.ttf', work/'font.ttf')
    (work/'title.txt').write_text(cfg.get('title','').strip(),encoding='utf-8')
    (work/'message.txt').write_text('\n'.join(textwrap.wrap(cfg.get('end_msg','').strip(),width=28)),encoding='utf-8')


def preview(cfg,second):
    with tempfile.TemporaryDirectory(prefix='timer-preview-') as tmp:
        work=Path(tmp)
        prepare(work,cfg)
        out=work/'preview.png'
        proc=subprocess.run(command(cfg,second,1,out,True),cwd=work,capture_output=True,text=True,**pomodoro.ffmpeg_process_options())
        if proc.returncode:
            raise RuntimeError(proc.stderr[-1500:])
        return out.read_bytes()


def render(cfg, progress, renderer):
    total=duration(cfg)
    if total <= 0: raise ValueError('La duraci\u00f3n debe ser mayor que cero')
    cache=CACHE; cache.mkdir(parents=True,exist_ok=True)
    key=hashlib.sha256(json.dumps(['portable-classic-v2',cfg],sort_keys=True).encode()).hexdigest()[:16]
    output=cache/f'timer-portable-{key}.mp4'
    if output.exists(): return output
    with tempfile.TemporaryDirectory(prefix='classic-',dir=cache) as tmp:
        work=Path(tmp); prepare(work,cfg); video=work/'video.mp4'
        proc=subprocess.Popen(command(cfg,0,total+HOLD,video),cwd=work,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,**pomodoro.ffmpeg_process_options())
        renderer.procs.append(proc)
        try:
            for line in proc.stdout:
                if line.startswith('frame='):
                    progress(min(1,int(line.split('=')[1])/(total+HOLD)))
            error=proc.stderr.read(); proc.wait()
        finally:
            proc.stdout.close(); proc.stderr.close()
        if renderer.cancelled: raise RuntimeError('Cancelado')
        if proc.returncode: raise RuntimeError(error[-1500:] or 'Error de FFmpeg')
        if cfg.get('sound','none') != 'none':
            finish=f'gte(t,{total})*lt(t,{total+2.4})*lt(mod(t-{total},0.6),0.3)'
            if cfg.get('sound') == 'end_warn' and total>60:
                finish+=f'+gte(t,{total-60})*lt(t,{total-59.7})'
            expr=f'0.4*sin(2*PI*880*t)*({finish})'
            combined=work/'final.mp4'
            audio=['ffmpeg','-y','-v','error','-i',str(video),'-f','lavfi','-i',f"aevalsrc=exprs='{expr}':s=48000:d={total+HOLD}",'-c:v','copy','-c:a','aac','-shortest','-movflags','+faststart',str(combined)]
            proc=subprocess.Popen(audio,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,text=True,**pomodoro.ffmpeg_process_options())
            renderer.procs.append(proc); _,error=proc.communicate()
            if renderer.cancelled: raise RuntimeError('Cancelado')
            if proc.returncode: raise RuntimeError(error[-1500:])
            video=combined
        os.replace(video,output)
        return output
