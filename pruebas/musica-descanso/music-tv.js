(() => {
  const origin=window.POMODORO_MUSIC_ORIGIN||location.origin;
  const player=document.querySelector('#player');
  const controls=document.querySelector('#controls');
  const button=document.createElement('button');
  button.type='button';button.textContent='Buscar música';button.hidden=true;button.id='musicOpen';button.setAttribute('aria-controls','musicPanel');
  controls.append(button);
  const panel=document.createElement('section');
  panel.id='musicPanel';panel.hidden=true;panel.setAttribute('aria-label','Música del descanso');
  const close=document.createElement('button');
  close.type='button';close.textContent='Cerrar panel';
  const frame=document.createElement('iframe');
  frame.tabIndex=-1;
  frame.title='Buscador y reproductor de YouTube';
  frame.allow='autoplay; encrypted-media; picture-in-picture';
  frame.referrerPolicy='strict-origin-when-cross-origin';
  panel.append(close,frame);player.append(panel);
  let rest=false, loaded=false, audible=false, pauseBackground, resumeBackground;
  const post=(type,value)=>{if(loaded)frame.contentWindow.postMessage({type,value},origin);};
  frame.addEventListener('load',()=>{post('phase',rest);post('visible',!panel.hidden);});
  function sound(value) {
    if (audible===value) return;
    audible=value;
    if (audible) pauseBackground?.();
    else if(rest) resumeBackground?.();
  }
  function hide() {
    if(panel.hidden)return;
    panel.hidden=true;post('visible',false);sound(false);button.focus();
  }
  close.onclick=hide;
  button.onclick=()=>{
    panel.hidden=false;
    if (!loaded) {
      loaded=true;
      frame.src=origin+'/bridge'+(window.POMODORO_MUSIC_BOOT?'#'+window.POMODORO_MUSIC_BOOT:'');
    } else post('visible',true);
    close.focus();
  };
  window.addEventListener('message',event=>{
    if(event.source!==frame.contentWindow||event.origin!==origin)return;
    const message=event.data;
    if(message?.type==='ready'){
      post('phase',rest);post('visible',!panel.hidden);
    } else if(message?.type==='close') hide();
    else if(message?.type==='focusClose'&&!panel.hidden) close.focus();
    else if(message?.type==='layout') panel.classList.toggle('compact',message.value==='video');
    else if(message?.type==='sound') sound(Boolean(message.value)&&rest&&!panel.hidden);
  });
  window.addEventListener('keydown',event=>{
    if(!rest)return;
    const active=document.activeElement;
    const key=({13:'Enter',32:' ',37:'ArrowLeft',38:'ArrowUp',39:'ArrowRight',
      40:'ArrowDown',27:'Escape',8:'Escape',10009:'Escape'})[event.keyCode]||event.key;
    if(!panel.hidden&&key==='Escape'){
      event.preventDefault();event.stopImmediatePropagation();
      if(!event.repeat)hide();
      return;
    }
    if(!document.getElementById('studyRating').hidden&&panel.hidden)return;
    if(active===close||active===button){
      if(active===button&&(key==='ArrowLeft'||key==='ArrowRight'))return;
      if(!['Enter',' ','ArrowDown','ArrowUp','ArrowLeft','ArrowRight'].includes(key))return;
      event.preventDefault();event.stopImmediatePropagation();
      if(event.repeat)return;
      if(key==='Enter'||key===' ')active.click();
      else if(active===close&&(key==='ArrowDown'||key==='ArrowRight')){
        post('focusFirst');
      }else if(active===button&&key==='ArrowUp'){
        document.getElementById('muteNoise').focus();
      }
    } else if(key==='ArrowDown'&&active.id==='muteNoise'){
      event.preventDefault();event.stopImmediatePropagation();button.focus();
    }
  },true);
  window.RestMusic={
    active:()=>audible,
    phase(isRest,pause,resume,resumeFocus){
      pauseBackground=pause;resumeBackground=resume;
      if(rest===isRest)return;
      rest=isRest;
      button.hidden=!rest;
      if(!rest){const wasAudible=audible;panel.hidden=true;sound(false);if(wasAudible&&resumeFocus)resumeBackground?.();}
      post('phase',rest);
    },
    end(){
      rest=false;button.hidden=true;panel.hidden=true;sound(false);
      post('end');
    }
  };
})();
