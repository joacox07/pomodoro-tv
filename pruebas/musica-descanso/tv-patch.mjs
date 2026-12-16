export function patchHtml(html) {
  const marker='<script src="app.js"></script>';
  if (!html.includes(marker)) throw Error('No se encontró el punto de integración de Pomodoro.');
  return html.replace(marker,'<link rel="stylesheet" href="music.css"><script src="music-tv.js"></script>'+marker);
}

export function patchApp(source) {
  const hooks = [
    ["$('stop'),$('muteNoise')];","$('stop'),$('musicOpen'),$('muteNoise')];"],
    ['function playNoise(){','function playNoise(){if(window.RestMusic.active())return;'],
    ['function tick(version){if(!running||paused||version!==runVersion)return;',`function tick(version){if(!running||paused||version!==runVersion)return;
      var musicSide=countdownEnds?null:core.stage(cfg,clock())?.side;
      window.RestMusic.phase(musicSide===1,pauseBackground,playNoise,musicSide===0);`],
    ['function end(done){','function end(done){window.RestMusic.end();'],
    ['function stopAudio(){','function stopAudio(){window.RestMusic.phase(false,pauseBackground,playNoise);'],
    ['function seek(seconds){','function seek(seconds){window.RestMusic.phase(false,pauseBackground,playNoise);']
  ];
  for(const [marker,code] of hooks){
    if(!source.includes(marker))throw Error('Cambió el punto de integración '+marker);
    source=source.replace(marker,code);
  }
  return source;
}
