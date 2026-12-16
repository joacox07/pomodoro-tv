(() => {
  let origin=window.POMODORO_MUSIC_ORIGIN||location.origin;
  const discovery=window.POMODORO_MUSIC_DISCOVERY||[];
  const boot=window.POMODORO_MUSIC_BOOT||'';
  const hud=document.createElement('aside');
  hud.id='musicHud';hud.setAttribute('aria-label','Música');
  document.body.classList.add('music-compact');
  const title=document.createElement('span');
  title.id='musicTitle';title.textContent='Preparando QR…';
  const qr=document.createElement('img');
  qr.hidden=true;qr.alt='QR para agregar canciones a la cola';
  const transport=document.createElement('div');
  transport.id='musicTransport';transport.hidden=true;
  transport.setAttribute('role','group');transport.setAttribute('aria-label','Controles de música');
  const toggle=document.createElement('button');
  toggle.type='button';toggle.textContent='Reproducir';toggle.setAttribute('aria-label','Reproducir música');
  const next=document.createElement('button');
  next.type='button';next.textContent='Siguiente';next.setAttribute('aria-label','Siguiente canción');
  transport.append(toggle,next);
  const frame=document.createElement('iframe');
  frame.id='musicPlayer';frame.title='Reproductor de YouTube';
  frame.tabIndex=-1;frame.allow='autoplay; encrypted-media; picture-in-picture';
  frame.referrerPolicy='strict-origin-when-cross-origin';
  hud.append(title,qr,frame);document.body.append(hud,transport);
  let allowed=false,audible=false,pauseBackground,resumeBackground,shown=false;
  let transportTimeout,previousFocus;
  let playback={current:false,playing:false,queued:false};
  const post=(type,value)=>frame.contentWindow.postMessage({type,value},origin);
  function restoreFocus(){
    if(previousFocus?.tagName==='BUTTON'&&!previousFocus.closest('[hidden]'))previousFocus.focus();
    else document.querySelector('#lunchControls:not([hidden]) button, #player:not([hidden]) #controls:not([hidden]) #pause, #setup:not([hidden]) #start')?.focus();
  }
  function closeTransport(){
    clearTimeout(transportTimeout);
    if(transport.contains(document.activeElement))restoreFocus();
    transport.hidden=true;
  }
  function extendTransport(){
    clearTimeout(transportTimeout);
    transportTimeout=setTimeout(closeTransport,5000);
  }
  function updateTransport(){
    toggle.textContent=playback.playing&&!frame.classList.contains('autoplay-blocked')?'Pausar':'Reproducir';
    toggle.setAttribute('aria-label',toggle.textContent+' música');
    toggle.setAttribute('aria-disabled',String(qr.hidden||!playback.current));
    next.setAttribute('aria-disabled',String(qr.hidden||!playback.queued));
  }
  toggle.onclick=()=>{
    if(!allowed||qr.hidden||!playback.current)return;
    if(frame.classList.contains('autoplay-blocked'))post('focusPlay');
    else post('control',playback.playing?'pause':'continue');
  };
  next.onclick=()=>{if(allowed&&!qr.hidden&&playback.queued)post('control','next');};
  transport.addEventListener('click',extendTransport);
  document.addEventListener('keydown',event=>{
    if(transport.hidden||!transport.contains(document.activeElement))return;
    const key=event.keyCode;
    if(![13,27,32,37,38,39,40,10009].includes(key))return;
    event.preventDefault();event.stopImmediatePropagation();
    if([27,38,40,10009].includes(key)){closeTransport();return;}
    extendTransport();
    if(key===37)toggle.focus();
    else if(key===39)next.focus();
    else if(!event.repeat)document.activeElement.click();
  },true);
  function sound(value){
    if(audible===value)return;
    audible=value;
    if(value)pauseBackground?.();
    else resumeBackground?.();
  }
  function show(value,needsPlay=false){
    shown=value;frame.classList.toggle('playing',value);
    frame.classList.toggle('autoplay-blocked',value&&needsPlay);
    updateTransport();
    requestAnimationFrame(()=>{if(shown===value)post('playerVisible',value);});
  }
  function sync(){post('phase',allowed);}
  function connect(){frame.src=origin+'/bridge'+(boot?'#'+boot:'');}
  async function discover(endpoint){
    const response=await fetch(endpoint,{cache:'no-store',signal:AbortSignal.timeout(3500)});
    if(!response.ok)throw Error('Música sin conexión');
    const {origin:next,signature}=await response.json();
    if(!/^https:\/\/[a-z0-9-]+\.trycloudflare\.com$/.test(next)||! /^[0-9a-f]{64}$/.test(signature))throw Error('Enlace de música inválido');
    const bytes=Uint8Array.from(signature.match(/../g),pair=>parseInt(pair,16));
    const encoder=new TextEncoder();
    const key=await crypto.subtle.importKey('raw',encoder.encode(boot),{name:'HMAC',hash:'SHA-256'},false,['verify']);
    if(!await crypto.subtle.verify('HMAC',key,bytes,encoder.encode(next)))throw Error('Firma de música inválida');
    return next;
  }
  let recovering=false;
  async function recover(){
    if(recovering||!qr.hidden)return;
    recovering=true;
    try{
      const next=await Promise.any(discovery.map(discover));
      if(next!==origin){
        origin=next;
        title.textContent='Reconectando música…';
        show(false);sound(false);connect();
      }
    }catch{}finally{recovering=false;}
  }
  frame.addEventListener('load',sync);
  window.addEventListener('message',event=>{
    if(event.source!==frame.contentWindow||event.origin!==origin)return;
    const message=event.data;
    if(message?.type==='ready')sync();
    else if(message?.type==='metadata'){
      const data=message.value;
      title.textContent=data.title||'Música del grupo';
      if(typeof data.qr==='string'&&data.qr.startsWith('data:image/png;base64,')){
        qr.src=data.qr;qr.hidden=false;
      }
      if(data.playback)playback=data.playback;
      updateTransport();
    }else if(message?.type==='player'){
      show(allowed&&Boolean(message.value.visible),Boolean(message.value.confirm));
    }else if(message?.type==='sound')sound(allowed&&shown&&Boolean(message.value));
    else if(message?.type==='unavailable'){
      qr.hidden=true;title.textContent='Música sin conexión';updateTransport();
    }else if(message?.type==='back'){
      if(!transport.hidden){toggle.focus();extendTransport();}else restoreFocus();
    }
  });
  window.RestMusic={
    active:()=>audible,
    open(){
      if(!allowed)return;
      previousFocus=document.activeElement;
      transport.hidden=false;
      toggle.focus();
      extendTransport();
    },
    phase(value,pause,resume){
      pauseBackground=pause;resumeBackground=resume;
      if(allowed===value)return;
      allowed=value;
      if(!allowed){closeTransport();show(false);sound(false);}
      else updateTransport();
      sync();
    },
    end(){this.phase(false,pauseBackground,resumeBackground);}
  };
  connect();
  if(boot&&discovery.length){
    recover();
    setInterval(recover,5500);
  }else if(boot&&origin.startsWith('http:')){
    setInterval(()=>{if(qr.hidden)connect();},5500);
  }
})();
