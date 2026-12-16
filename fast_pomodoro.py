"""Fast all-intra renderer: 12 unique pixel-art frames, 24 H.264 samples/s.

Each encoded intra frame is muxed twice. The video remains 24 fps and changes
on exactly the same second boundaries as the preview. Audio is encoded in
parallel and muxed without a second video copy.
"""
import concurrent.futures
import ctypes
from fractions import Fraction
import heapq
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
import threading

import av
import pomodoro


def locations_for(total_seconds, res):
    preferred = Path.home()/'.cache'/'timer-tv'
    preferred.mkdir(parents=True, exist_ok=True)
    # Source chunks contain 12 fps; the 24 fps final has twice the data. Keep
    # them on different disks when space requires it, avoiding HDD read/write
    # contention during muxing while retaining enough space for both.
    factor = 1_050_000 if str(res) == '1080' else 450_000
    output_needed = int(total_seconds * factor + 300_000_000)
    work_needed = int(total_seconds * factor * .62 + 300_000_000)
    candidates = [preferred]
    if os.name == 'nt':
        for letter in 'DEFGHIJKLMNOPQRSTUVWXYZ':
            drive=Path(letter+':/')
            try:
                if ctypes.windll.kernel32.GetDriveTypeW(str(drive)) == 3:
                    candidates.append(drive/'TimerTV-Cache')
            except OSError:
                continue
    available=[]
    for path in candidates:
        try:
            path.mkdir(parents=True, exist_ok=True)
            available.append((path,shutil.disk_usage(path).free))
        except OSError:
            continue
    # When both are on the same volume, reserve room for chunks and output.
    for output,free in available:
        if free < output_needed:
            continue
        for work,work_free in available:
            same = os.path.splitdrive(str(output))[0].lower() == os.path.splitdrive(str(work))[0].lower() if os.name == 'nt' else output.stat().st_dev == work.stat().st_dev
            if work_free >= work_needed and (not same or free >= output_needed+work_needed):
                return output,work
    raise RuntimeError('No hay espacio suficiente para generar este video. Liberá espacio o elegí una duración menor.')


def _audio_command(cfg, seconds, target):
    cmd = ['ffmpeg','-y','-loglevel','error']
    audio=[]
    if cfg.get('brown_noise'):
        cmd += ['-f','lavfi','-i',f'anoisesrc=color=brown:amplitude=0.12:sample_rate=48000:duration={seconds}:seed=19']
        audio.append(len(audio))
    if cfg.get('countdown_sound'):
        focus, rest = int(cfg['focus']), int(cfg['rest'])
        cycle = focus + rest
        pos = f'mod(t,{cycle})'
        window = f'gte({pos},{max(0,focus-3)})*lt({pos},{focus})+gte({pos},{max(focus,cycle-3)})'
        expr = f'0.22*sin(2*PI*880*t)*lt(mod(t,1),0.12)*max(({window}),lt(t,0.12))'
        cmd += ['-f','lavfi','-i',f"aevalsrc=exprs='{expr}':s=48000:d={seconds}"]
        audio.append(len(audio))
    if not audio:
        return None
    if len(audio)==2:
        cmd += ['-filter_complex','[0:a][1:a]amix=inputs=2:duration=longest:normalize=0[a]','-map','[a]']
    else:
        cmd += ['-map','0:a:0']
    return cmd + ['-c:a','aac','-b:a','128k','-t',str(seconds),str(target)]


def _start_process(cmd, renderer, **kwargs):
    if renderer.cancelled:
        raise RuntimeError('Cancelado')
    process = subprocess.Popen(cmd, **kwargs, **pomodoro.ffmpeg_process_options())
    renderer.procs.append(process)
    if renderer.cancelled and process.poll() is None:
        process.terminate()
    return process


def _mux(parts, audio_file, target, total_frames, renderer, on_progress):
    # Reserve the index at the beginning to avoid rewriting a multi-GB file.
    reserve = max(1_000_000, int(total_frames/pomodoro.FPS * 6000))
    with av.open(str(parts[0])) as first, av.open(str(target), 'w', options={'moov_size':str(reserve)}) as output:
        video_stream = output.add_stream_from_template(first.streams.video[0])
        first.close()  # allow the first chunk to be deleted on Windows after reading
        audio_input = av.open(str(audio_file)) if audio_file else None
        try:
            audio_stream = output.add_stream_from_template(audio_input.streams.audio[0]) if audio_input else None
            def videos():
                frame=0
                last_report=0.0
                for path in parts:
                    with av.open(str(path)) as source:
                        for packet in source.demux(video=0):
                            if packet.pts is None:
                                continue
                            if renderer.cancelled:
                                raise RuntimeError('Cancelado')
                            data=bytes(packet)
                            for _ in range(2):
                                sample=av.Packet(data)
                                sample.stream=video_stream
                                sample.time_base=Fraction(1,pomodoro.FPS)
                                sample.pts=sample.dts=frame
                                sample.duration=1
                                sample.is_keyframe=True
                                frame+=1
                                now=time.monotonic()
                                if now-last_report>=.5:
                                    on_progress(.95+.05*frame/total_frames)
                                    last_report=now
                                yield sample
                    path.unlink()
                if frame != total_frames:
                    raise RuntimeError(f'Cantidad de cuadros inesperada: {frame}, se esperaban {total_frames}.')
            def audios():
                if audio_input:
                    for packet in audio_input.demux(audio=0):
                        if packet.dts is not None:
                            packet.stream=audio_stream
                            yield packet
            def key(packet):
                return float(packet.dts * packet.time_base)
            for packet in heapq.merge(videos(), audios(), key=key):
                if renderer.cancelled:
                    raise RuntimeError('Cancelado')
                output.mux(packet)
        finally:
            if audio_input:
                audio_input.close()


def render(cfg, variants, on_progress, renderer):
    total=(int(cfg['focus'])+int(cfg['rest']))*int(cfg['rounds'])*pomodoro.FPS
    pomodoro.stage_at(cfg,0)
    if len(variants)!=int(cfg['rounds'])*2:
        raise ValueError('Faltan variantes')
    seconds=total//pomodoro.FPS
    cache,work_cache=locations_for(seconds,cfg['res'])
    import hashlib,json
    key=hashlib.sha256(json.dumps([pomodoro.ENGINE_VERSION,'intra-v1',cfg,variants],sort_keys=True).encode()).hexdigest()[:16]
    out=cache/f'pomodoro-{key}.mp4'
    if out.exists():
        return out
    work=Path(tempfile.mkdtemp(prefix='pomodoro-fast-',dir=work_cache))
    import uuid
    temp=cache/('.pomodoro-'+uuid.uuid4().hex+'.tmp.mp4')
    try:
        jobs=[]
        # Long user-supplied points are rendered in shorter chunks so each
        # filter graph contains only the pages visible in that interval.
        longest=max((len(x) for x in cfg.get('quote_texts',{}).values()),default=0)
        chunk_seconds=12 if longest>1500 else pomodoro.CHUNK_SECONDS
        for stage,item in enumerate(variants):
            frames=int(cfg['focus' if stage%2==0 else 'rest'])*pomodoro.FPS
            for offset in range(0,frames,chunk_seconds*pomodoro.FPS):
                jobs.append((stage,item,offset,min(chunk_seconds*pomodoro.FPS,frames-offset)))
        progress_lock=threading.Lock()
        counts=[0]*len(jobs)
        def chunk(index,stage,item,offset,frames):
            part=work/f'{index:05}.mp4'
            cmd=pomodoro._command(cfg,item,stage,offset,frames,part,variants=variants)
            cmd[cmd.index('-frames:v')+1]=str(frames//2)
            cmd[cmd.index('-r')+1]='12'
            cmd[cmd.index('-filter_complex_threads')+1]='1'
            ix=cmd.index('-x264-params');del cmd[ix:ix+2]
            ix=cmd.index('-c:v');cmd[cmd.index('-threads',ix)+1]='1'
            ix=cmd.index('-preset');cmd[ix+1]='ultrafast';cmd[ix:ix]=['-g','1','-crf','33']
            process=_start_process(cmd,renderer,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
            try:
                for line in process.stdout:
                    if line.startswith('frame='):
                        with progress_lock:
                            counts[index]=min(frames,2*int(line.split('=')[1]))
                            on_progress(.95*sum(counts)/total)
                err=process.stderr.read();process.wait()
            finally:
                process.stdout.close();process.stderr.close()
            if renderer.cancelled:raise RuntimeError('Cancelado')
            if process.returncode:raise RuntimeError(err[-2000:] or 'Error de FFmpeg')
            with progress_lock:
                counts[index]=frames
                on_progress(.95*sum(counts)/total)
            return index,part
        audio_file=work/'audio.m4a'
        audio_cmd=_audio_command(cfg,seconds,audio_file)
        def audio():
            if not audio_cmd:return None
            process=_start_process(audio_cmd,renderer,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,text=True)
            _,err=process.communicate()
            if renderer.cancelled:raise RuntimeError('Cancelado')
            if process.returncode:raise RuntimeError(err[-2000:] or 'Error de audio')
            return audio_file
        workers=min(len(jobs),8,max(1,(os.cpu_count() or 2)*2//3))
        parts=[None]*len(jobs)
        with concurrent.futures.ThreadPoolExecutor(max_workers=workers+1) as pool:
            audio_future=pool.submit(audio)
            futures=[pool.submit(chunk,index,*job) for index,job in enumerate(jobs)]
            try:
                for future in concurrent.futures.as_completed(futures):
                    index,parts[index]=future.result()
                soundtrack=audio_future.result()
            except Exception:
                for process in list(renderer.procs):
                    if process.poll() is None:
                        try:process.terminate()
                        except OSError:pass
                for future in futures:future.cancel()
                audio_future.cancel()
                raise
        _mux(parts,soundtrack,temp,total,renderer,on_progress)
        os.replace(temp,out)
        on_progress(1)
        return out
    finally:
        temp.unlink(missing_ok=True)
        shutil.rmtree(work,ignore_errors=True)
