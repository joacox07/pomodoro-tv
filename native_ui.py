"""Ventana de escritorio para Timer TV; el servidor solo sirve el MP4 al Chromecast."""
import base64
import json
import queue
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk


def launch(backend):
    root = tk.Tk()
    root.title('Timer TV')
    root.geometry('1160x780')
    root.minsize(940, 650)
    server = backend.make_server('0.0.0.0', 0, backend.app, threaded=True)
    with backend.lock:
        backend.state['port'] = server.server_port
    threading.Thread(target=server.serve_forever, daemon=True).start()
    ui = Desktop(root, backend)
    def close():
        with backend.lock:
            busy = backend.state['status'] in ('rendering', 'casting')
            playing = backend.state['cast'] is not None
            renderer = backend.state['renderer']
        if (busy or playing) and not messagebox.askyesno('Cerrar Timer TV', 'Al cerrar se interrumpe la generación o el acceso al video. ¿Cerrar?', parent=root):
            return
        if renderer:
            renderer.cancel()
        root.destroy()
        threading.Thread(target=server.shutdown, daemon=True).start()
    root.protocol('WM_DELETE_WINDOW', close)
    root.mainloop()


class Desktop:
    def __init__(self, root, backend):
        self.root, self.backend = root, backend
        self.pending = queue.Queue()
        self.preview_seq = 0
        self.preview_after = None
        self.preview_busy = False
        self.photo = None
        self.points = {}
        self.devices = []
        self.v = {}
        self.status = tk.StringVar(value='Configurá tu sesión y elegí una vista previa.')
        self.progress = tk.DoubleVar(value=0)
        self.where = 'start'
        self.make_ui()
        root.after(100, self.drain)
        root.after(800, self.poll)
        self.refresh_preview()

    def var(self, key, value):
        v = tk.BooleanVar(value=value) if isinstance(value, bool) else tk.StringVar(value=str(value))
        self.v[key] = v
        return v

    def make_ui(self):
        root = self.root
        style = ttk.Style(root)
        if 'clam' in style.theme_names(): style.theme_use('clam')
        root.configure(bg='#101b30')
        style.configure('.', font=('Segoe UI', 10))
        style.configure('TFrame', background='#101b30')
        style.configure('TLabel', background='#101b30', foreground='#eaf5ff')
        style.configure('Header.TLabel', font=('Segoe UI', 21, 'bold'), foreground='#71d6f6')
        style.configure('TCheckbutton', background='#101b30', foreground='#eaf5ff')
        style.configure('TRadiobutton', background='#101b30', foreground='#eaf5ff')
        outer=ttk.Frame(root, padding=18); outer.pack(fill='both', expand=True)
        ttk.Label(outer,text='Timer TV',style='Header.TLabel').pack(anchor='w',pady=(0,8))
        body=ttk.Frame(outer);body.pack(fill='both',expand=True)
        left=ttk.Frame(body,width=380);left.pack(side='left',fill='y',padx=(0,18));left.pack_propagate(False)
        right=ttk.Frame(body);right.pack(side='left',fill='both',expand=True)
        modes=ttk.Frame(left);modes.pack(fill='x',pady=4)
        mode=self.var('mode','pomodoro')
        ttk.Radiobutton(modes,text='Pomodoro',variable=mode,value='pomodoro',command=self.switch_mode).pack(side='left',padx=(0,12))
        ttk.Radiobutton(modes,text='Cuenta clásica',variable=mode,value='classic',command=self.switch_mode).pack(side='left')
        self.pom=ttk.Frame(left);self.classic=ttk.Frame(left)
        self.number_row(self.pom,'Foco', [('focusM',25,0,999),('focusS',0,0,59)],['min','seg'])
        self.number_row(self.pom,'Descanso',[('restM',5,0,999),('restS',0,0,59)],['min','seg'])
        self.number_row(self.pom,'Rondas',[('rounds',4,1,18)],[''])
        for key,label,default in [('quotes','Frases espirituales',True),('noise','Ruido marrón',False),('countdown','Avisos de cuenta regresiva',True)]:
            ttk.Checkbutton(self.pom,text=label,variable=self.var(key,default),command=self.refresh_preview).pack(anchor='w',pady=4)
        row=ttk.Frame(self.pom);row.pack(fill='x',pady=6)
        ttk.Button(row,text='Otra variante',command=self.reroll).pack(side='left')
        ttk.Button(row,text='Cargar puntos completos',command=self.load_points).pack(side='left',padx=6)
        self.number_row(self.classic,'Duración',[('h',0,0,9),('m',40,0,59),('s',0,0,59)],['h','min','seg'])
        self.entry_row(self.classic,'Título','title','')
        self.entry_row(self.classic,'Mensaje final','end_msg','¡TIEMPO!')
        r=ttk.Frame(self.classic);r.pack(fill='x',pady=4);ttk.Label(r,text='Sonido',width=12).pack(side='left')
        sound=self.var('sound','Sin sonido')
        ttk.Combobox(r,textvariable=sound,state='readonly',values=['Sin sonido','Bip al terminar','Bip a 1 min y al terminar'],width=25).pack(side='left')
        row=ttk.Frame(left);row.pack(fill='x',pady=8)
        ttk.Label(row,text='Calidad',width=12).pack(side='left')
        combo=ttk.Combobox(row,textvariable=self.var('res','720'),state='readonly',values=['720','1080'],width=8);combo.pack(side='left');combo.bind('<<ComboboxSelected>>',lambda e:self.refresh_preview())
        ttk.Label(left,text='Televisor Chromecast / Google TV').pack(anchor='w',pady=(18,4))
        self.device=ttk.Combobox(left,state='readonly',width=36);self.device.pack(fill='x')
        ttk.Button(left,text='Buscar televisores',command=self.scan).pack(anchor='w',pady=6)
        ttk.Label(left,text='Vista previa').pack(anchor='w',pady=(18,4))
        row=ttk.Frame(left);row.pack(fill='x')
        for label,where in [('Inicio','start'),('Mitad','middle'),('Final','end')]:
            ttk.Button(row,text=label,command=lambda w=where:self.preview_at(w)).pack(side='left',padx=(0,4))
        row=ttk.Frame(left);row.pack(fill='x',pady=4)
        for label,where in [('Frase foco','quote'),('Frase descanso','rest_quote')]:
            ttk.Button(row,text=label,command=lambda w=where:self.preview_at(w)).pack(side='left',padx=(0,4))
        self.image=ttk.Label(right,anchor='center',text='Preparando vista previa…');self.image.pack(fill='both',expand=True)
        actions=ttk.Frame(right);actions.pack(fill='x',pady=10)
        self.generate=ttk.Button(actions,text='Generar video',command=lambda:self.render(False));self.generate.pack(side='left',padx=(0,6))
        self.cast=ttk.Button(actions,text='Generar y transmitir',command=lambda:self.render(True));self.cast.pack(side='left',padx=6)
        self.cancel=ttk.Button(actions,text='Cancelar',command=lambda:self.submit('/api/cancel',{},lambda _:None));self.cancel.pack(side='left',padx=6)
        self.save=ttk.Button(actions,text='Guardar video…',command=self.save_video);self.save.pack(side='left',padx=6)
        controls=ttk.Frame(right);controls.pack(fill='x')
        for label,action in [('Pausa','pause'),('Continuar','play'),('Detener','stop')]:
            ttk.Button(controls,text=label,command=lambda a=action:self.submit('/api/control',{'action':a},lambda _:self.status.set('Orden enviada al televisor.'))).pack(side='left',padx=(0,6))
        ttk.Progressbar(right,variable=self.progress,maximum=1).pack(fill='x',pady=(12,5))
        ttk.Label(right,textvariable=self.status,wraplength=680).pack(anchor='w')
        ttk.Label(right,text='La computadora debe permanecer encendida mientras el televisor reproduce el video.',wraplength=680).pack(anchor='w',pady=5)
        self.switch_mode()

    def number_row(self,parent,title,fields,units):
        row=ttk.Frame(parent);row.pack(fill='x',pady=5)
        ttk.Label(row,text=title,width=11).pack(side='left')
        for (key,value,lo,hi),unit in zip(fields,units):
            spin=ttk.Spinbox(row,from_=lo,to=hi,width=4,textvariable=self.var(key,value),command=self.refresh_preview)
            spin.pack(side='left');spin.bind('<FocusOut>',lambda e:self.refresh_preview())
            ttk.Label(row,text=unit).pack(side='left',padx=(2,6))

    def entry_row(self,parent,title,key,value):
        row=ttk.Frame(parent);row.pack(fill='x',pady=5)
        ttk.Label(row,text=title,width=11).pack(side='left')
        entry=ttk.Entry(row,textvariable=self.var(key,value));entry.pack(side='left',fill='x',expand=True)
        entry.bind('<FocusOut>',lambda e:self.refresh_preview())

    def switch_mode(self):
        self.pom.pack_forget();self.classic.pack_forget()
        frame=self.pom if self.v['mode'].get()=='pomodoro' else self.classic
        frame.pack(in_=self.pom.master,fill='x',before=self.pom.master.winfo_children()[3])
        self.refresh_preview()

    def config(self):
        def integer(key):
            try: return int(self.v[key].get())
            except (ValueError,tk.TclError): raise ValueError('Revisá los tiempos y las rondas.')
        sound={'Sin sonido':'none','Bip al terminar':'end','Bip a 1 min y al terminar':'end_warn'}
        values=dict(mode=self.v['mode'].get(),res=self.v['res'].get(),focus=integer('focusM')*60+integer('focusS'),rest=integer('restM')*60+integer('restS'),rounds=integer('rounds'),h=integer('h'),m=integer('m'),s=integer('s'),title=self.v['title'].get(),end_msg=self.v['end_msg'].get(),sound=sound[self.v['sound'].get()],quotes_enabled=self.v['quotes'].get(),brown_noise=self.v['noise'].get(),countdown_sound=self.v['countdown'].get(),quote_texts=self.points)
        for key in ('focusM','restM'):
            if not 0<=integer(key)<=999: raise ValueError('Los minutos deben estar entre 0 y 999.')
        for key in ('focusS','restS'):
            if not 0<=integer(key)<=59: raise ValueError('Los segundos deben estar entre 0 y 59.')
        self.backend.validated(values)
        return values

    def submit(self, path, payload, callback, error_callback=None):
        def work():
            try:
                with self.backend.app.test_client() as client:
                    headers={'X-Timer-Token':self.backend.TOKEN}
                    response=client.get(path,headers=headers) if payload is None else client.post(path,json=payload,headers=headers)
                    if response.status_code>=400:
                        data=response.get_json(silent=True) or {}
                        raise ValueError(data.get('error','No se pudo completar la acción.'))
                    content=response.data if response.mimetype=='image/png' else response.get_json()
                    response.close()
                self.pending.put((callback,content,None))
            except Exception as e:
                self.pending.put((error_callback,None,str(e)))
        threading.Thread(target=work,daemon=True).start()

    def drain(self):
        try:
            while True:
                callback,data,error=self.pending.get_nowait()
                if error:
                    self.status.set(error)
                    if callback: callback(error)
                elif callback:callback(data)
        except queue.Empty: pass
        self.root.after(100,self.drain)

    def refresh_preview(self):
        # A burst of edits produces one preview, never one FFmpeg per click.
        self.preview_seq += 1
        if self.preview_after is not None:
            self.root.after_cancel(self.preview_after)
        self.preview_after = self.root.after(450, self._start_preview)

    def _start_preview(self):
        self.preview_after = None
        if self.preview_busy:
            return  # the in-flight request schedules the latest state when it finishes
        try: cfg=self.config()
        except (ValueError,KeyError): return
        seq=self.preview_seq
        self.preview_busy=True
        def complete(data, failed=False):
            self.preview_busy=False
            if seq!=self.preview_seq:
                if self.preview_after is None:
                    self.preview_after=self.root.after(100, self._start_preview)
                return
            if failed: return
            try:
                image=tk.PhotoImage(data=base64.b64encode(data))
                self.photo=image.subsample(2 if cfg['res']=='720' else 3)
                self.image.configure(image=self.photo,text='')
            except tk.TclError as e:self.status.set('No se pudo mostrar la vista previa: '+str(e))
        cfg['where']=self.where
        self.submit('/api/preview',cfg,lambda data:complete(data),lambda error:complete(None,True))

    def preview_at(self,where):self.where=where;self.refresh_preview()
    def reroll(self):
        try: cfg=self.config()
        except ValueError as e:self.status.set(str(e));return
        def done(_):self.status.set('Nueva variante sorteada.');self.refresh_preview()
        self.submit('/api/variant',cfg,done)

    def load_points(self):
        path=filedialog.askopenfilename(parent=self.root,title='Cargar puntos completos',filetypes=[('JSON','*.json')])
        if not path:return
        try:
            points=json.loads(Path(path).read_text(encoding='utf-8-sig'))
            old=self.points;self.points=points
            try:self.config()
            except Exception:self.points=old;raise
            self.status.set('Puntos completos cargados.');self.refresh_preview()
        except Exception as e:self.status.set('No se pudieron cargar los puntos: '+str(e))

    def scan(self):
        self.status.set('Buscando televisores en la red…')
        def done(data):
            self.devices=data['devices'];self.device['values']=[d['name']+' ('+d['host']+')' for d in self.devices]
            if self.devices:self.device.current(0)
            self.status.set('Encontré '+str(len(self.devices))+' dispositivo(s).')
        self.submit('/api/scan',{},done)

    def render(self,cast):
        try: cfg=self.config()
        except ValueError as e:self.status.set(str(e));return
        index=self.device.current()
        if cast and not 0<=index<len(self.devices):self.status.set('Buscá y elegí un Chromecast primero.');return
        cfg.update(cast=cast,device=self.devices[index]['id'] if cast else '')
        self.submit('/api/render',cfg,lambda _:self.status.set('Generando video…'))

    def poll(self):
        def done(data):
            busy=data['status'] in ('rendering','casting')
            self.generate['state']='disabled' if busy else 'normal';self.cast['state']='disabled' if busy else 'normal'
            self.cancel['state']='normal' if busy else 'disabled'
            self.progress.set(data['progress'])
            if data['message'] and (busy or data['status'] in ('error','cancelled','ready')):self.status.set(data['message'])
        self.submit('/api/status',None,done)
        self.root.after(1000,self.poll)

    def save_video(self):
        with self.backend.lock:path=self.backend.state['video']
        if not path:self.status.set('Primero generá un video.');return
        target=filedialog.asksaveasfilename(parent=self.root,defaultextension='.mp4',filetypes=[('Video MP4','*.mp4')])
        if target:
            import shutil
            try:shutil.copy2(path,target);self.status.set('Video guardado.')
            except OSError as e:self.status.set('No se pudo guardar: '+str(e))


def self_test(backend):
    import time
    root=tk.Tk()
    root.withdraw()
    try:
        ui=Desktop(root,backend)
        deadline=time.monotonic()+30
        while ui.photo is None and time.monotonic()<deadline:
            root.update()
            time.sleep(.05)
        if ui.photo is None:
            raise RuntimeError('La ventana no pudo generar la vista previa: '+ui.status.get())
    finally:
        root.destroy()
