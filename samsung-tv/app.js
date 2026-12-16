(function(){
'use strict';
var $=function(id){return document.getElementById(id);},c=$('canvas'),ctx=c.getContext('2d'),core=window.TimerCore,images={},cfg,variants,prepared,quoteDecks,started,elapsed=0,paused=false,running=false,audio=null,cueBuffers={},cueLoadStarted=false,noiseBuffer=null,noiseSource=null,noiseGain=null,noiseMuted=false,noiseOffset=0,noiseStartedAt=0,countdownEnds=0,countdownLast=0,controlsTimer=null,lastCue='',lastStage=-1,previousSaint=null,saintFadeAt=0,runVersion=0,lastQuoteKey='',quotePrev=null,quoteChange=0,quoteCurrent=null;
var renderHz=30,lastPaintFrame=-1,sessionAttendance=[],sessionAttendanceInitial=[],sessionAttendanceEvents=[],finishedGroupFrame=null;
var groupFinishSeconds=.16;
var resumeKey='pomodoroResumeSnapshot',lastCheckpointAt=0;
var sceneButton=$('studyScene'),sceneMode='legacy';
var tvScenes=['guest','solo','random'];
var guestNames={agustin:'San Agustín',francisco_sales:'San Francisco de Sales',
  jose:'San José',josemaria:'San Josemaría',maria:'Virgen María',teresa:'Santa Teresa',tomas:'Santo Tomás'};
var tvGroupOnly=!!window.tizen||!!(c&&c.getAttribute&&c.getAttribute('data-scene')==='grupo');
function loadSoloSaints(){
  core.saints.forEach(function(id){
    ['focus','rest'].forEach(function(side){
      var key=id+'-'+side;
      if(images[key])return;
      var image=new Image(),animated=new Image();
      image.src='assets/santos/'+key+'.png';
      animated.src='assets/sprites/'+key+'-v2.png';
      images[key]=image;
      images[id+'-sprite-'+side]=animated;
    });
  });
}
if(!tvGroupOnly)loadSoloSaints();
var groupImage=new Image();
groupImage.src='assets/sprites/grupo.png';
var groupIntroKey='pomodoroGroupIntroSeen',groupIntroPending=false;
try{groupIntroPending=!!window.tizen&&!localStorage.getItem(groupIntroKey);}catch(e){}
if(sceneButton&&window.PomodoroAttendance){
  sceneMode='guest';
  try{
    var savedScene=localStorage.getItem('pomodoroTvScene');
    if(tvScenes.indexOf(savedScene)>=0)sceneMode=savedScene;
  }catch(e){}
  updateScene();
  sceneButton.onclick=function(){
    sceneMode=tvScenes[(tvScenes.indexOf(sceneMode)+1)%tvScenes.length];
    prepared=null;
    try{localStorage.setItem('pomodoroTvScene',sceneMode);}catch(e){}
    updateScene();
  };
}
function updateScene(){
  var sceneNames={guest:'Grupo y santo',solo:'Santo solo',random:'Aleatorio'};
  sceneButton.textContent='Escena: '+sceneNames[sceneMode];
  if(sceneMode!=='solo')window.PomodoroAttendance.loadGuests();
  if(sceneMode!=='guest')loadSoloSaints();
}
function planSession(rounds){
  if(sceneMode==='legacy'){
    return core.plan(rounds,groupIntroPending?'grupo':undefined,tvGroupOnly?'grupo':undefined);
  }
  var roundScenes=[];
  while(roundScenes.length<rounds){
    roundScenes=roundScenes.concat(sceneMode==='random'?core.shuffle(['guest','solo']):[sceneMode]);
  }
  var pool={guest:window.PomodoroAttendance.guests,solo:core.saints};
  var plan=core.plan(rounds,undefined,undefined,function(round){return pool[roundScenes[round]];});
  var groupEffects=['water','rain','snow','pixels','pixels-out','bar','diagonal','cortinas'],deck=[];
  plan.forEach(function(variant,index){
    variant.scene=roundScenes[Math.floor(index/2)];
    if(variant.scene==='guest'){
      if(!deck.length)deck=core.shuffle(groupEffects);
      variant.effect=deck.pop();
    }
  });
  return plan;
}
function seatSessionGuests(){
  var attendance=window.PomodoroAttendance;
  if(!attendance)return;
  var guestRounds=variants.filter(function(variant,index){return index%2===0&&variant.scene==='guest';});
  var seats=attendance.guestSeats(guestRounds.length,sessionAttendance.length||attendance.labels.length);
  var next=0;
  variants.forEach(function(variant,index){
    if(variant.scene!=='guest')return;
    if(index%2===0)variant.guestSeat=seats[next++];
    else variant.guestSeat=variants[index-1].guestSeat;
  });
}
var presetFields=['focusMin','focusSec','restMin','restSec','rounds'];
var tvPresetKey='pomodoroTvLastSession';
function validInteger(value,min,max){
  return typeof value==='number'&&Math.floor(value)===value&&value>=min&&value<=max;
}
function validPreset(preset){
  return preset&&validInteger(preset.focus,1,59999)&&validInteger(preset.rest,1,59999)&&validInteger(preset.rounds,1,18);
}
function read(){
  var values=presetFields.map(function(id){
    var value=$(id).value;
    return value===''?NaN:Number(value);
  });
  var preset={focus:values[0]*60+values[1],rest:values[2]*60+values[3],rounds:values[4]};
  var validFields=values.every(function(value,i){return validInteger(value,0,i===4?18:i%2===0?999:59);});
  if(!validFields||!validPreset(preset))throw Error('Revisá las duraciones y elegí entre 1 y 18 rondas.');
  return preset;
}
function saveTvPreset(preset){
  if(!$('focusMin').hasAttribute('data-unit'))return;
  try{localStorage.setItem(tvPresetKey,JSON.stringify(preset));}catch(e){}
}
function restoreTvPreset(){
  if(!$('focusMin').hasAttribute('data-unit'))return;
  try{
    var preset=JSON.parse(localStorage.getItem(tvPresetKey));
    if(!validPreset(preset))return;
    var values=[Math.floor(preset.focus/60),preset.focus%60,Math.floor(preset.rest/60),preset.rest%60,preset.rounds];
    presetFields.forEach(function(id,i){setNumberButton($(id),values[i]);});
  }catch(e){}
}
var currentStudy=null;
function startStudy(position){
  if(!window.PomodoroHistory)return;
  position=Math.max(0,Number(position)||0);
  currentStudy={startedAt:Date.now(),position:position,startPosition:position,elapsedSeconds:0,focusSeconds:0,focusCoverage:[]};
}
function focusThrough(position){
  var stage=core.stage(cfg,position);
  if(!stage)return cfg.rounds*cfg.focus;
  return stage.round*cfg.focus+(stage.side?cfg.focus:stage.elapsed);
}
function trackFocusCoverage(from,to,award){
  var coverage=currentStudy.focusCoverage,start=0;
  for(var round=0;round<cfg.rounds&&start<to;round++){
    var previous=coverage[round]||0;
    var reached=Math.min(cfg.focus,to-start);
    if(from<=start+previous+0.000001&&reached>previous){
      coverage[round]=reached;
      if(award&&reached===cfg.focus&&window.PomodoroCathedral){
        window.PomodoroCathedral.recordFocusBlock(currentStudy.startedAt+':'+round);
      }
    }
    start+=cfg.focus+cfg.rest+(cfg.extra[round]||0);
  }
}
function trackStudy(position){
  if(!currentStudy||position<=currentStudy.position)return;
  currentStudy.elapsedSeconds+=position-currentStudy.position;
  currentStudy.focusSeconds+=focusThrough(position)-focusThrough(currentStudy.position);
  trackFocusCoverage(currentStudy.position,position,true);
  currentStudy.position=position;
}
function studySnapshot(position,completed,inProgress){
  if(!currentStudy)return null;
  trackStudy(position);
  if(currentStudy.elapsedSeconds<1)return null;
  var stage=core.stage(cfg,position);
  return {
    startedAt:currentStudy.startedAt,focus:cfg.focus,rest:cfg.rest,rounds:cfg.rounds,
    focusSeconds:Math.floor(currentStudy.focusSeconds+.001),elapsedSeconds:Math.floor(currentStudy.elapsedSeconds+.001),
    phaseOffset:currentStudy.startPosition,extra:(cfg.extra||[]).slice(),
    completedRounds:stage?stage.round:cfg.rounds,focusBlocks:currentStudy.focusCoverage.filter(function(seconds){return seconds===cfg.focus;}).length,
    background:bgList[bgIndex].label,
    attendees:Array.from(new Set(sessionAttendanceInitial.concat(sessionAttendance).concat(sessionAttendanceEvents.map(function(e){return e.id;})))),
    initialAttendance:sessionAttendanceInitial.slice(),
    attendanceEvents:sessionAttendanceEvents.map(function(event){return {at:Math.max(0,event.at-currentStudy.startPosition),id:event.id,present:event.present};}),
    completed:completed,inProgress:inProgress
  };
}
function finishStudy(completed){
  if(!currentStudy)return null;
  var study=studySnapshot(Math.min(core.totalTime(cfg),clock()),completed,false);
  currentStudy=null;
  return study;
}
function persistResume(position){
  if(!running||!cfg||countdownEnds)return;
  position=position===undefined?clock():position;
  trackStudy(Math.min(core.totalTime(cfg),position));
  try{localStorage.setItem(resumeKey,JSON.stringify({resume:true,cfg:cfg,elapsed:position,
    elapsedSeconds:currentStudy?currentStudy.elapsedSeconds:null,focusSeconds:currentStudy?currentStudy.focusSeconds:null,
    focusCoverage:currentStudy?currentStudy.focusCoverage:[],
    startedAt:currentStudy?currentStudy.startedAt:Date.now(),startPosition:currentStudy?currentStudy.startPosition:0,attendance:sessionAttendance.slice(),
    initialAttendance:sessionAttendanceInitial.slice(),attendanceEvents:sessionAttendanceEvents.slice(),sceneMode:sceneMode,paused:true}));}catch(e){}
}
function onStudyStage(stage,position){
  var history=window.PomodoroHistory;
  if(!currentStudy||!history||lastStage===stage.index)return;
  history.dismissRating();
  if(!stage.side||lastStage!==stage.index-1)return;
  var snapshot=studySnapshot(position,false,true);
  if(!snapshot||currentStudy.focusCoverage[stage.round]!==cfg.focus)return;
  history.record(snapshot);
  history.offerRating(stage.round+1,sessionAttendance.slice());
}
var countdownLeft=null,testBeepTimer=null,diagText='';
function diag(message){
  if(window.RLog)RLog('diag '+message);
  diagText='audio: '+message;
  var status=$('audioDiag');
  if(!status)return;
  status.textContent=diagText;
  status.hidden=!/fallo|error|no pudo|probando sonido|prueba terminada/i.test(message);
}
function clock(){return elapsed+(paused?0:(performance.now()-started)/1000);}function loadCueBuffers(){
  if(!audio||cueLoadStarted||typeof XMLHttpRequest==='undefined')return;cueLoadStarted=true;
  var files=Object.keys(cueFiles).map(function(key){return [key,cueFiles[key]];});
  files.push(['noise','assets/brown-reference-seamless.wav']);
  files.forEach(function(item){
    try{var xhr=new XMLHttpRequest();xhr.open('GET',item[1],true);xhr.responseType='arraybuffer';xhr.onload=function(){if(xhr.status!==0&&(xhr.status<200||xhr.status>=300)){diag(item[0]+' http '+xhr.status);return;}try{audio.decodeAudioData(xhr.response,function(buffer){diag(item[0]+' ok '+buffer.duration.toFixed(1)+'s ctx='+audio.state);cueBuffers[item[0]]=buffer;if(item[0]==='noise'&&engine==='webaudio'&&running&&!paused)playNoise();},function(e){diag(item[0]+' decode fail');});}catch(e){diag(item[0]+' err '+e);}};xhr.onerror=function(){diag(item[0]+' xhr error');};xhr.send();}catch(e){diag(item[0]+' xhr throw '+e);}
  });
}
var bgList=[{label:'Ruido marrón',src:'assets/brown.mp3',alt:'assets/brown-reference.mp3',vol:.5},{label:'Nolan (focus)',src:'assets/fondo-nolan.mp3',vol:.7},{label:'Oppenheimer',src:'assets/fondo-oppenheimer.mp3',vol:.7},{label:'Silencio',src:null,vol:0}],bgIndex=0,bgEl=null,bgLoaded=-1,bgTriedAlt=false,bgFailed=false;
var cueFiles={},cueElements={},activeCueElement=null,activeCueBuffer=null,cuePlaybackId=0;
// Samsung needs native playback for audible cues and stalls if two players compete.
var nativeTvCues=!!window.tizen,tvCueTimer=null,tvCueUntil=0;
['tick','three','two','one','focus','rest'].forEach(function(key){cueFiles[key]='assets/cue-'+key+'.mp3';});
var googleAmbientBase='https://www.gstatic.com/voice_delight/sounds/long/';
[
  ['Ruido blanco','pink_noise'],
  ['Lluvia','rain'],
  ['Tormenta','thunder'],
  ['Chimenea','fireplace'],
  ['Arroyo','brook'],
  ['Mar','ocean'],
  ['Río','river'],
  ['Bosque','forest'],
  ['Noche de campo','country_night'],
  ['Ventilador','oscillating_fan']
].forEach(function(track){
  bgList.push({label:track[0],src:googleAmbientBase+track[1]+'.mp3',vol:.5});
});
try{bgIndex=Math.max(0,Math.min(bgList.length-1,Number(localStorage.getItem('pomodoroBg'))||0));}catch(e){}
var mediaCount=0;function makeAudio(){var e=(typeof document!=='undefined'&&document.createElement)?document.createElement('audio'):null;if(e&&window.RLogMedia)RLogMedia(e,'audio'+(++mediaCount));return e;}
function bgElement(){if(!bgEl){bgEl=makeAudio();if(bgEl){bgEl.loop=true;bgEl.preload='auto';bgEl.onerror=function(){var item=bgList[bgIndex];if(item.alt&&!bgTriedAlt){bgTriedAlt=true;try{bgEl.src=item.alt;bgEl.play();}catch(e){}diag('fondo: probando formato alternativo');return;}bgFailed=true;diag('fondo error '+(bgEl.error?bgEl.error.code:'?'));};}}return bgEl;}
function initCueElements(){
  Object.keys(cueFiles).forEach(function(key){
    var el=makeAudio();
    if(!el)return;
    el.preload='auto';
    el.src=cueFiles[key];
    if(nativeTvCues)el.addEventListener('ended',function(){
      if(activeCueElement===el)scheduleTvBackground(cuePlaybackId,Math.max(0,tvCueUntil-performance.now()));
    });
    cueElements[key]=el;
  });
}
var ENGINES=['html5','webaudio','avplay'],ENGINE_LABEL={html5:'HTML5 <audio>',webaudio:'WebAudio',avplay:'AVPlay (Samsung)'},engine='html5',bufSource=null,bufGain=null,avOpen=false,avIndex=-1,avPaused=false;
try{var savedEngine=localStorage.getItem('pomodoroEngine');if(ENGINES.indexOf(savedEngine)>=0)engine=savedEngine;}catch(e){}
function absUrl(rel){try{return new URL(rel,location.href).href;}catch(e){return rel;}}
function bufStop(){if(bufSource){try{bufSource.stop();}catch(e){}try{bufSource.disconnect();}catch(e){}bufSource=null;}}
function bufPlay(item){if(!audio||!cueBuffers.noise){diag('WebAudio: ruido todavía cargando');return false;}if(bufSource)return true;try{if(audio.resume)audio.resume();if(!bufGain){bufGain=audio.createGain();bufGain.connect(audio.destination);}bufGain.gain.value=item.vol*0.4;bufSource=audio.createBufferSource();bufSource.buffer=cueBuffers.noise;bufSource.loop=true;bufSource.connect(bufGain);bufSource.start(0);diag('WebAudio: ruido marrón sonando ctx='+audio.state);return true;}catch(e){bufSource=null;diag('WebAudio fallo '+e);return false;}}
function avApi(){return (typeof webapis!=='undefined'&&webapis.avplay)?webapis.avplay:null;}
function avStop(){var av=avApi();if(!av||!avOpen)return;try{av.stop();}catch(e){}try{av.close();}catch(e){}avOpen=false;avIndex=-1;avPaused=false;}
function avPlay(item){var av=avApi();if(!av){diag('AVPlay no disponible en este equipo');return false;}try{if(avOpen&&avIndex===bgIndex){if(avPaused||av.getState()==='PAUSED'||av.getState()==='READY'){av.play();avPaused=false;}return true;}if(avOpen)avStop();av.open(absUrl(item.src));av.setListener({onstreamcompleted:function(){try{av.seekTo(0);av.play();}catch(e){diag('AVPlay loop fallo '+e);}},onerror:function(err){bgFailed=true;diag('AVPlay error '+err);}});avOpen=true;avIndex=bgIndex;av.prepareAsync(function(){try{if(av.setVolume)av.setVolume(Math.round(item.vol*100));av.play();avPaused=false;bgFailed=false;diag('AVPlay sonando: '+item.label);}catch(e){bgFailed=true;diag('AVPlay play fallo '+e);}},function(err){bgFailed=true;diag('AVPlay prepare error '+err);});return true;}catch(e){bgFailed=true;diag('AVPlay fallo '+e);avStop();return false;}}
function avPause(){var av=avApi();if(av&&avOpen){try{if(av.getState()==='PLAYING')av.pause();avPaused=true;}catch(e){}}}
function pauseBackground(){if(bgEl)try{bgEl.pause();}catch(e){}bufStop();avPause();}
function stopBackground(){pauseBackground();if(bgEl)try{bgEl.currentTime=0;}catch(e){}avStop();}
function watchStuck(el,item){var idx=bgIndex,t0=el.currentTime;setTimeout(function(){if(!running||paused||idx!==bgIndex||el.paused)return;if(el.currentTime-t0<0.3){diag('fondo trabado en '+item.label+', reintentando');if(window.RLog)RLog('STUCK '+item.label+' t='+el.currentTime);try{if(item.alt&&!bgTriedAlt){bgTriedAlt=true;el.src=item.alt;}else{el.src=item.src;}el.play();}catch(e){}}},2500);}
function playNoise(){
  if(lunch||prayer||!running||paused||(window.RestMusic&&window.RestMusic.active()))return;
  var stage=countdownEnds?null:core.stage(cfg,clock());
  if(stage&&stage.side===1){pauseBackground();return;}
  var item=bgList[bgIndex];
  if(item.src)playBackground(item);
}
function playBackground(item){if(tvCueTimer!==null)return;if(engine==='avplay'){avPlay(item);return;}if(engine==='webaudio'&&bgIndex===0){if(bufPlay(item))return;}var el=bgElement();if(!el)return;try{if(bgLoaded!==bgIndex){bgTriedAlt=false;bgFailed=false;el.src=item.src;bgLoaded=bgIndex;}el.volume=item.vol;if(!el.paused)return;var p=el.play();if(p&&p.then)p.then(function(){bgFailed=false;diag('fondo sonando: '+item.label);watchStuck(el,item);},function(e){if(e&&e.name==='AbortError')return;bgFailed=true;diag('fondo no pudo: '+e);});}catch(e){bgFailed=true;diag('fondo fallo '+e);}}
function audioStart(withBackground){
  try{var Audio=window.AudioContext||window.webkitAudioContext;if(Audio){audio=audio||new Audio();if(audio.resume)audio.resume();loadCueBuffers();}if(audio&&!audio.__rl){audio.__rl=1;if(window.RLog){RLog('AudioContext state='+audio.state+' rate='+audio.sampleRate);audio.onstatechange=function(){RLog('AudioContext state='+audio.state);};}}}catch(e){diag('audio init fail '+e);}
  if(withBackground!==false)playNoise();
}
function clearTvCueTimer(){
  if(tvCueTimer!==null)clearTimeout(tvCueTimer);
  tvCueTimer=null;
}
function scheduleTvBackground(playbackId,delay){
  clearTvCueTimer();
  tvCueTimer=setTimeout(function(){
    if(playbackId!==cuePlaybackId)return;
    stopCue();
    if(running)playNoise();
    else if(testTimer&&bgList[bgIndex].src)playBackground(bgList[bgIndex]);
  },delay);
}
function stopCue(){
  clearTvCueTimer();
  cuePlaybackId++;
  if(activeCueElement){
    activeCueElement.pause();
    activeCueElement=null;
  }
  if(activeCueBuffer){
    try{activeCueBuffer.stop();}catch(e){}
    activeCueBuffer=null;
  }
}
function playCueBuffer(key){
  if(!audio||audio.state==='suspended'||!cueBuffers[key])return false;
  try{
    var source=audio.createBufferSource();
    source.buffer=cueBuffers[key];
    source.connect(audio.destination);
    source.start(0);
    activeCueBuffer=source;
    return true;
  }catch(e){return false;}
}
function playCue(key){
  stopCue();
  var playbackId=cuePlaybackId;
  if(!nativeTvCues&&engine==='webaudio'&&playCueBuffer(key))return;
  var el=cueElements[key];
  if(!el){playCueBuffer(key);return;}
  if(nativeTvCues){
    pauseBackground();
    tvCueUntil=performance.now()+1150;
    scheduleTvBackground(playbackId,key==='rest'?7000:2500);
  }
  try{
    activeCueElement=el;
    if(el.currentTime>0)el.currentTime=0;
    var playback=el.play();
    if(playback&&playback.catch)playback.catch(function(){
      if(playbackId===cuePlaybackId){
        activeCueElement=null;
        playCueBuffer(key);
        if(nativeTvCues)scheduleTvBackground(playbackId,1150);
      }
    });
  }catch(e){
    activeCueElement=null;
    playCueBuffer(key);
    if(nativeTvCues)scheduleTvBackground(playbackId,1150);
  }
}
var focusCountdownCues=['focus','one','two','three'];
function playCountdownCue(remaining){
  playCue(focusCountdownCues[remaining]||'tick');
}
function stopAudio(){stopCue();pauseBackground();}
function start(continuation){
  finishedGroupFrame=null;
  countdownLeft=null;
  if(testBeepTimer){clearTimeout(testBeepTimer);testBeepTimer=null;}
  if(testTimer){clearTimeout(testTimer);testTimer=null;}
  try{
    if(continuation&&continuation.cfg){var vals=[Math.floor(continuation.cfg.focus/60),continuation.cfg.focus%60,Math.floor(continuation.cfg.rest/60),continuation.cfg.rest%60,continuation.cfg.rounds];presetFields.forEach(function(id,i){setNumberButton($(id),vals[i]);});}
    cfg=read();
  }catch(e){$('message').textContent=e.message;return;}
  saveTvPreset(cfg);
  if(pendingResume){clearResume();}
  lastCheckpointAt=-1;
  if(window.PomodoroAttendance)window.PomodoroAttendance.resetAnimation();
  sessionAttendance=continuation&&continuation.resume&&Array.isArray(continuation.attendance)?continuation.attendance.slice():window.PomodoroAttendance?window.PomodoroAttendance.selection():[];
  sessionAttendanceInitial=continuation&&continuation.resume&&Array.isArray(continuation.initialAttendance)?continuation.initialAttendance.slice():sessionAttendance.slice();
  sessionAttendanceEvents=continuation&&Array.isArray(continuation.attendanceEvents)?continuation.attendanceEvents.slice():[];
  if(window.PomodoroHistory)window.PomodoroHistory.beginSession();
  cfg.extra=continuation&&continuation.resume&&Array.isArray(continuation.cfg.extra)?continuation.cfg.extra.slice():[];
  if(continuation&&continuation.resume&&sceneButton&&window.PomodoroAttendance&&
     tvScenes.indexOf(continuation.sceneMode)>=0&&sceneMode!==continuation.sceneMode){
    sceneMode=continuation.sceneMode;
    try{localStorage.setItem('pomodoroTvScene',sceneMode);}catch(e){}
    prepared=null;
    updateScene();
  }
  quoteDecks=QUOTES.map(core.shuffle);
  variants=prepared&&prepared.length===cfg.rounds*2?prepared:planSession(cfg.rounds);
  seatSessionGuests();
  prepared=null;
  elapsed=continuation&&continuation.resume?Math.max(0,Math.min(core.totalTime(cfg),Number(continuation.elapsed)||0)):0;
  noiseOffset=0;
  started=performance.now();
  paused=false;
  running=true;
  lastCue='';
  lastStage=-1;
  previousSaint=null;
  runVersion++;
  lastQuoteKey='';
  quotePrev=null;
  quoteCurrent=null;
  $('setup').hidden=true;
  $('player').hidden=false;
  $('pause').textContent='Pausar';
  $('pause').focus();
  audioStart(!nativeTvCues&&!(continuation&&continuation.rest===true));
  if(continuation&&continuation.resume){
    started=performance.now();startStudy(continuation.startPosition||0);
    if(currentStudy){
      currentStudy.startedAt=continuation.startedAt||Date.now();
      currentStudy.position=elapsed;
      currentStudy.elapsedSeconds=Number.isFinite(continuation.elapsedSeconds)?continuation.elapsedSeconds:Math.max(0,elapsed-currentStudy.startPosition);
      currentStudy.focusSeconds=Number.isFinite(continuation.focusSeconds)?continuation.focusSeconds:Math.max(0,focusThrough(elapsed)-focusThrough(currentStudy.startPosition));
      if(Array.isArray(continuation.focusCoverage)){
        currentStudy.focusCoverage=continuation.focusCoverage.slice(0,cfg.rounds);
      }else trackFocusCoverage(currentStudy.startPosition,elapsed,false);
    }
    lastStage=-1;
  }else if(continuation&&continuation.rest===true){
    var round=Math.max(1,Math.min(cfg.rounds,Math.floor(continuation.round)||1));
    var remaining=Math.max(1,Math.min(cfg.rest,Number(continuation.remaining)||cfg.rest));
    elapsed=(round-1)*(cfg.focus+cfg.rest)+cfg.focus+cfg.rest-remaining;
    countdownEnds=0;
    countdownLast=0;
    // This entry starts at the handoff point, so its attendance and durations are relative to this break.
    startStudy(elapsed);
    if(window.RLog)RLog('Descanso iniciado · ronda '+round+' · '+remaining+' s · presentes '+sessionAttendance.join(','));
  }else{
    countdownEnds=performance.now()+10000;
    countdownLast=10;
    playCountdownCue(10);
  }
  lastPaintFrame=-1;
  showControls();
  schedule();
}
function end(done){var study=finishStudy(done);if(window.PomodoroHistory)window.PomodoroHistory.dismissRating();running=false;clearResume();if(window.PomodoroAttendance)window.PomodoroAttendance.onChange=null;if(window.RestMusic)window.RestMusic.end();countdownEnds=0;countdownLast=0;previousSaint=null;runVersion++;stopCue();stopBackground();$('player').hidden=true;$('setup').hidden=false;$('message').textContent=done?'Sesión completada. ¡Buen trabajo!':'Sesión terminada.';$('start').focus();if(study)window.PomodoroHistory.record(study);}
function toggle(){if(!running)return;if(paused){started=performance.now();paused=false;if(countdownEnds&&countdownLeft!==null){countdownEnds=performance.now()+countdownLeft;countdownLeft=null;}runVersion++;audioStart();$('pause').textContent='Pausar';lastPaintFrame=-1;schedule();}else{elapsed=clock();paused=true;if(countdownEnds)countdownLeft=Math.max(0,countdownEnds-performance.now());runVersion++;stopAudio();persistResume(elapsed);$('pause').textContent='Continuar';} }
function seek(seconds){
  if(!running)return;
  finishedGroupFrame=null;
  var total=core.totalTime(cfg);
  stopCue();
  if(countdownEnds){if(paused&&countdownLeft!==null)countdownLeft=Math.max(0,countdownLeft-seconds*1000);else countdownEnds=Math.max(performance.now(),countdownEnds-seconds*1000);drawCountdown();return;}
  var position=clock();
  trackStudy(Math.min(total,position));
  elapsed=Math.max(0,Math.min(total,position+seconds));
  if(currentStudy)currentStudy.position=elapsed;
  if(window.PomodoroAttendance)window.PomodoroAttendance.resetAnimation();
  persistResume(elapsed);
  lastCheckpointAt=elapsed;
  started=performance.now();
  var stage=core.stage(cfg,elapsed);
  if(!stage){
    end(true);
    return;
  }
  onStudyStage(stage,elapsed);
  if(window.RestMusic)window.RestMusic.phase(stage.side===1,pauseBackground,playNoise);
  markStageChange(stage.index,elapsed);
  lastCue=stage.index+':'+stage.remaining;
  lastQuoteKey='';
  quotePrev=null;
  quoteCurrent=null;
  lastPaintFrame=Math.floor(elapsed*renderHz);
  draw(stage,elapsed);
  if(stage.side===1)pauseBackground();
  else if(nativeTvCues)playNoise();
}
var MAX_EXTRA=7200;function showToast(m){var e=$('message');if(e)e.textContent=m;}
function addRest(seconds){
  if(!running||countdownEnds)return;
  var st=core.stage(cfg,clock());
  if(!st||st.side!==1)return;
  var cur=cfg.extra[st.round]||0;if(cur+seconds>MAX_EXTRA){cfg.extra[st.round]=MAX_EXTRA;showToast('Máximo +2 h de descanso');}else cfg.extra[st.round]=cur+seconds;
  lastCue='';
  persistResume();
  var now=core.stage(cfg,clock());
  if(now)draw(now,clock());
}
function markStageChange(nextIndex,at){
  if(lastStage>=0&&Math.floor(lastStage/2)!==Math.floor(nextIndex/2)){
    var previous=variants[lastStage],next=variants[nextIndex];
    previousSaint=previous.saint===next.saint||previous.saint==='grupo'||previous.scene==='guest'||next.scene==='guest'?null:previous.saint;
    saintFadeAt=at;
  }
  lastStage=nextIndex;
}

function drawCountdown(){
  var remaining=Math.max(1,Math.ceil(((paused&&countdownLeft!==null)?countdownLeft:countdownEnds-performance.now())/1000));
  if(window.renderMobileTimer)window.renderMobileTimer(null,remaining,0,null);
  ctx.fillStyle='#101b30';ctx.fillRect(0,0,1280,720);
  text('PREPARATE',640,220,24,'#ffffff','pixel');
  text(String(remaining),640,370,150,'#56d9ff','pixel');
  text('EL FOCO EMPIEZA EN',640,525,18,'#d8e6f4','pixel');
}
function showControls(){
  var controls=$('controls');
  if(!controls)return;
  controls.classList.add('visible');
  if(controlsTimer)clearTimeout(controlsTimer);
  controlsTimer=setTimeout(function(){controls.classList.remove('visible');},3500);
}
function circle(x,y,r){ctx.beginPath();ctx.arc(x,y,r,0,Math.PI*2);}
function text(str,x,y,size,color,font){ctx.fillStyle=color;ctx.font=size+'px '+(font||'Arial');ctx.textAlign='center';ctx.textBaseline='middle';ctx.fillText(str,x,y);}
function pixelHash(ix,iy,seed){var h=((ix+401)*374761393+(iy+607)*668265263+(seed||0))>>>0;h=(h^(h>>>13))*1274126177>>>0;return (h^(h>>>16))/4294967295;}
function buildPixelOrder(cols,rows,size,seed,outside,circleX,circleY,r){
  var order=[],queue=[],seen={},dirs=[[-1,-1],[0,-1],[1,-1],[-1,0],[1,0],[-1,1],[0,1],[1,1]];
  function allowed(cx,cy){if(cx<0||cy<0||cx>=cols||cy>=rows)return false;if(!outside||r===null)return true;var px=cx*size+size/2,py=cy*size+size/2,dx=px-circleX,dy=py-circleY;return dx*dx+dy*dy>(r+size*.45)*(r+size*.45);}
  var sx=outside?0:Math.floor(cols/2),sy=outside?Math.floor(rows/2):Math.floor(rows/2);
  if(!allowed(sx,sy)){for(var yy=0;yy<rows;yy++)for(var xx=0;xx<cols;xx++)if(allowed(xx,yy)){sx=xx;sy=yy;yy=rows;break;}}
  var start=sy*cols+sx;seen[start]=true;queue.push({x:sx,y:sy});
  for(var head=0;head<queue.length;head++){
    var cell=queue[head];order.push(cell);var next=[];
    for(var d=0;d<dirs.length;d++){var nx=cell.x+dirs[d][0],ny=cell.y+dirs[d][1],key=ny*cols+nx;if(allowed(nx,ny)&&!seen[key])next.push({x:nx,y:ny,key:key});}
    next.sort(function(a,b){return pixelHash(a.x,a.y,seed)-pixelHash(b.x,b.y,seed);});
    for(d=0;d<next.length;d++){seen[next[d].key]=true;queue.push(next[d]);}
  }
  return order;
}
function getPixelOrder(v,outside,size,cols,rows,circleX,circleY,r){var key=outside?'pixelOrderOutside':'pixelOrderInside';if(!v[key])v[key]=buildPixelOrder(cols,rows,size,Math.floor(v.quoteSeed*4294967296),outside,circleX,circleY,r);return v[key];}
function drawPixelBurn(x,y,r,p,col,v){
  var size=16,cols=Math.ceil(r*2/size),rows=cols,order=getPixelOrder(v,false,size,cols,rows,0,0,r),count=Math.floor(order.length*p);ctx.fillStyle=col;ctx.globalAlpha=.82;
  for(var i=0;i<count;i++)ctx.fillRect(x-r+order[i].x*size,y-r+order[i].y*size,size-1,size-1);
}
function drawPixelBurnPanel(panelX,width,p,col,v,circleX,r){
  var group=r===null;
  var size=20,cols=Math.ceil(width/size),rows=Math.ceil(720/size);
  var order=getPixelOrder(v,true,size,cols,rows,circleX-panelX,338,r);
  var count=Math.floor(order.length*p);
  ctx.fillStyle=col;ctx.globalAlpha=group?.28:.82;
  for(var i=0;i<count;i++)ctx.fillRect(panelX+order[i].x*size,order[i].y*size,size-1,size-1);
}
function drawEffect(e,x,y,r,p,col,t,v){ctx.save();circle(x,y,r-7);ctx.clip();ctx.fillStyle=col;ctx.strokeStyle=col;ctx.lineWidth=10;var i;
if(e==='water'||e==='rain'||e==='bar'){var level=y+r-p*2*r;ctx.globalAlpha=.8;ctx.beginPath();ctx.moveTo(x-r,y+r);for(i=-r;i<=r;i+=8)ctx.lineTo(x+i,level+(e==='bar'?0:Math.sin(i/35+t*2)*7));ctx.lineTo(x+r,y+r);ctx.closePath();ctx.fill();if(e==='rain'){ctx.globalAlpha=.8;for(i=0;i<22;i++){var dx=((i*73)%Math.floor(r*1.8))-r*.9,dy=((i*97+t*120)%(r*2))-r;ctx.fillRect(x+dx,y+dy,3,18);}}}
else if(e==='ring'){ctx.beginPath();ctx.arc(x,y,r-7,-Math.PI/2,-Math.PI/2+Math.PI*2*(1-p));ctx.stroke();}
else if(e==='snow'){var snowline=y+r-p*r*1.45;ctx.fillStyle='#f4f8ff';ctx.strokeStyle='#ffffff';ctx.globalAlpha=.9;ctx.beginPath();ctx.moveTo(x-r,y+r);for(i=-r;i<=r;i+=8)ctx.lineTo(x+i,snowline+Math.sin(i/25+t)*4);ctx.lineTo(x+r,y+r);ctx.closePath();ctx.fill();ctx.globalAlpha=.85;for(i=0;i<30;i++){var sx=((i*67)%Math.floor(r*1.8))-r*.9,sy=((i*89+t*36)%(Math.max(1,snowline-(y-r))))+y-r;ctx.fillRect(x+sx,sy,4,4);}}
else if(e==='pixels')drawPixelBurn(x,y,r,p,col,v);
ctx.restore();}
function drawSurroundingEffect(e,x,y,r,p,col,t,panelX,base,v,width){
  width=width||640;
  var group=r===null;
  var panelRight=panelX+width,snow=e==='snow-out',rain=e==='rain-out',pixels=e==='pixels-out',bar=e==='bar-out';
  var level=group?720*(1-p):690-p*(snow?190:600),i;
  var amplitude=bar?0:6*(group?Math.min(1,p*16,(1-p)*16):1);
  function edge(at){return level+Math.sin(at/34+t*2)*amplitude;}
  ctx.save();ctx.beginPath();ctx.rect(panelX,0,width,720);ctx.clip();
  if(pixels){drawPixelBurnPanel(panelX,width,p,col,v,x,r);}
  else{
    ctx.fillStyle=snow?'#f5f8ff':col;
    ctx.globalAlpha=group?.24:snow?.9:.22;
    ctx.beginPath();ctx.moveTo(panelX,720);
    for(i=panelX;i<=panelRight;i+=8)ctx.lineTo(i,edge(i));
    ctx.lineTo(panelRight,720);ctx.closePath();ctx.fill();
    if(!group||p<1){
      ctx.save();
      if(group)ctx.clip();
      ctx.strokeStyle=snow?'#ffffff':col;ctx.lineWidth=bar?5:9;ctx.globalAlpha=group?.54:.95;
      ctx.beginPath();
      for(i=panelX;i<=panelRight;i+=8){if(i===panelX)ctx.moveTo(i,edge(i));else ctx.lineTo(i,edge(i));}
      ctx.stroke();ctx.restore();
    }
    var sky=group?level:Math.max(1,level);
    if(rain&&sky>0){ctx.fillStyle='#d8f3ff';ctx.globalAlpha=group?.42:.75;for(i=0;i<(width===640?38:68);i++){var rx=panelX+((i*73+Math.floor(t*28))%width),ry=(i*97+Math.floor(t*125))%sky;ctx.fillRect(rx,ry,3,15);}}
    if(snow&&sky>0){ctx.fillStyle='#ffffff';ctx.globalAlpha=group?.62:.9;for(i=0;i<(width===640?42:72);i++){var fx=panelX+((i*71+Math.floor(t*12))%width),fy=(i*83+Math.floor(t*42))%sky;ctx.fillRect(fx,fy,4,4);}}
  }
  if(!group){ctx.globalAlpha=1;ctx.fillStyle=base;circle(x,y,r+2);ctx.fill();}
  ctx.restore();
}
function drawContained(im,sx,sy,sw,sh,x,y,maxSize){var scale=Math.min(maxSize/sw,maxSize/sh),dw=sw*scale,dh=sh*scale;ctx.drawImage(im,sx,sy,sw,sh,x-dw/2,y-dh/2,dw,dh);}
function wrapQuote(str,maxWidth){
  var words=str.split(/\s+/),line='',lines=[];
  words.forEach(function(word){
    var candidate=line?line+' '+word:word;
    if(ctx.measureText(candidate).width>maxWidth&&line){
      lines.push(line);
      line=word;
    }else line=candidate;
  });
  if(line)lines.push(line);
  return lines;
}
function quoteFor(st){
  var pos=core.quotePosition(cfg,st,variants),deck=quoteDecks[st.side];
  return {q:deck[pos.index%deck.length],key:st.index+':'+pos.slot,slot:pos.slot%2};
}
function paintQuote(q,opacity){if(!q||opacity<=0)return;ctx.save();ctx.globalAlpha=opacity;var top=q.slot?38:625;ctx.fillStyle='rgba(12,20,35,.86)';ctx.fillRect(220,top-12,840,92);ctx.fillStyle='#ffffff';ctx.textAlign='center';ctx.font='21px Arial';ctx.textBaseline='top';var lines=q.lines||(q.lines=wrapQuote(q.q.texto,760));for(var i=0;i<lines.length;i++)ctx.fillText(lines[i],640,top+i*27);ctx.fillStyle='#cbd9e4';ctx.font='15px Arial';ctx.fillText(q.q.autor+' · '+q.q.referencia,640,top+lines.length*27+5);ctx.restore();}
function rememberGroupIntro(){
  if(!groupIntroPending)return;
  groupIntroPending=false;
  try{localStorage.setItem(groupIntroKey,'1');}catch(e){}
}
function drawSnowDrifts(x,width,p,t){
  function surface(offset){
    var u=offset/width;
    var mound=.52*Math.sin(u*6*Math.PI+.35)+.27*Math.cos(u*11*Math.PI+1.1)+.17*Math.sin(u*19*Math.PI);
    var height=720*p+260*p*(1-p)*mound;
    return p===1?0:720-Math.floor(height/4)*4;
  }
  ctx.save();ctx.beginPath();ctx.rect(x,0,width,720);ctx.clip();
  ctx.fillStyle='#eef7ff';ctx.globalAlpha=.27;
  ctx.beginPath();ctx.moveTo(x,720);ctx.lineTo(x,surface(0));
  for(var u=8;u<=width;u+=8){ctx.lineTo(x+u,surface(u-8));ctx.lineTo(x+u,surface(u));}
  ctx.lineTo(x+width,720);ctx.closePath();ctx.fill();
  if(p<1){
    ctx.fillStyle='#e5f2ff';ctx.globalAlpha=.56;
    for(var i=0;i<width/12;i++){
      var offset=((pixelHash(i,3,59)*width+11*Math.sin(t*.62+i))%width+width)%width;
      var y=(pixelHash(i,9,173)*720+t*(11+pixelHash(i,13,211)*22))%720;
      var size=i%5===0?4:2;
      if(y<surface(offset)-size)ctx.fillRect(x+Math.floor(offset),Math.floor(y),size,size);
    }
    ctx.globalAlpha=.47;
    for(u=0;u<width;u+=8)ctx.fillRect(x+u,surface(u),8,4);
  }
  ctx.restore();
}
function drawDiagonal(x,width,p,col){
  var step=16,rows=720/step,cols=width/step;
  ctx.save();ctx.globalAlpha=.28;ctx.fillStyle=col;
  for(var row=0;row<rows;row++){
    var line=Math.max(0,Math.min(cols,Math.floor(p*(cols+rows-1)-(rows-1-row))));
    if(line>0)ctx.fillRect(x,row*step,line*step,step);
  }
  ctx.restore();
}
function drawGroupBurn(x,width,p,col,variant){
  var size=20,cols=width/size,rows=720/size;
  if(!variant.burnCells){
    var cells=[];
    var seed=Math.floor(variant.quoteSeed*4294967296);
    for(var row=0;row<rows;row++)for(var col=0;col<cols;col++){
      var distance=Math.abs(col/(cols-1)-.5)+Math.abs(row/(rows-1)-.5)*.67;
      cells.push({x:col,y:row,rank:distance*.55+pixelHash(col,row,seed)*.45});
    }
    variant.burnCells=cells.sort(function(a,b){return a.rank-b.rank;});
  }
  var order=variant.burnCells,count=Math.floor(order.length*p);
  ctx.save();ctx.fillStyle=col;
  for(var i=0;i<count;i++){
    var fresh=p<1&&i>=count-21;
    ctx.globalAlpha=fresh?.73:.28;
    var cell=order[i],left=x+cell.x*size,top=cell.y*size;
    ctx.fillRect(left,top,size-1,size-1);
    if(fresh){
      ctx.fillStyle='#ffd69d';ctx.fillRect(left+3,top+3,3,3);ctx.fillStyle=col;
    }
  }
  ctx.restore();
}
function drawCurtains(x,width,progress,color){
  var covered=width/2*progress;
  ctx.save();
  ctx.beginPath();ctx.rect(x,0,width,720);ctx.clip();
  ctx.fillStyle=color;ctx.globalAlpha=.24;
  ctx.fillRect(x,0,covered,720);
  ctx.fillRect(x+width-covered,0,covered,720);
  if(progress<1){
    for(var fold=0;fold<5;fold++){
      var edge=covered-fold*13;
      if(edge<=0)break;
      var thickness=Math.min(fold===0?4:2,edge);
      ctx.globalAlpha=.38-fold*.048;
      ctx.fillRect(x+edge-thickness,0,thickness,720);
      ctx.fillRect(x+width-edge,0,thickness,720);
    }
  }
  ctx.restore();
}
function drawGroupBackground(x,width,progress,base,fill,t,variant){
  ctx.fillStyle=base;ctx.fillRect(x,0,width,720);
  if(progress<=0)return;
  if(variant.effect==='snow'||variant.effect==='snow-out'){drawSnowDrifts(x,width,progress,t);return;}
  if(variant.effect==='diagonal'){drawDiagonal(x,width,progress,fill);return;}
  if(variant.effect==='cortinas'){drawCurtains(x,width,progress,fill);return;}
  if(variant.effect==='pixels'){drawGroupBurn(x,width,progress,fill,variant);return;}
  var effect=variant.effect.replace(/-out$/,'');
  if(effect==='ring')effect='bar';
  drawSurroundingEffect(effect+'-out',x,0,null,progress,fill,t,x,base,variant,width);
}
function drawGroupClock(x,y,remaining,progress,accent,wide){
  var clockText=core.format(remaining),size=wide?63:60;
  if(clockText.length>5)size=wide?56:48;
  if(progress!==null){
    var half=Math.max(176,clockText.length*size/2+26);
    ctx.fillStyle='rgba(8,15,26,.71)';
    ctx.beginPath();
    ctx.moveTo(x-half+8,y-38);ctx.lineTo(x+half-8,y-38);
    ctx.lineTo(x+half-8,y-30);ctx.lineTo(x+half,y-30);
    ctx.lineTo(x+half,y+43);ctx.lineTo(x+half-8,y+43);
    ctx.lineTo(x+half-8,y+51);ctx.lineTo(x-half+8,y+51);
    ctx.lineTo(x-half+8,y+43);ctx.lineTo(x-half,y+43);
    ctx.lineTo(x-half,y-30);ctx.lineTo(x-half+8,y-30);
    ctx.closePath();ctx.fill();
  }
  text(clockText,x,y,size,'#ffffff','pixel');
  if(progress===null)return;
  var width=wide?448:260;
  ctx.fillStyle='rgba(240,249,255,.34)';ctx.fillRect(x-width/2,y+41,width,4);
  ctx.fillStyle=accent;ctx.fillRect(x-width/2,y+41,width*(1-progress),4);
}

function isGroupVariant(variant){
  return variant.scene!=='solo'&&(variant.scene==='guest'||variant.saint==='grupo'||sessionAttendance.length);
}
function completedGroupAt(boundary){
  var st=core.stage(cfg,boundary-.001);
  if(!st||!window.PomodoroAttendance||!isGroupVariant(variants[st.index]))return null;
  st.elapsed=st.duration;
  st.remaining=0;
  return {stage:st,boundary:boundary};
}
function drawSmallAttendance(st,dark,accent,progress,quote,roster,guest,t,variant){
  var attendance=window.PomodoroAttendance;
  if(!attendance)return false;
  for(var side=0;side<2;side++){
    var x=side*640,center=x+320,active=side===st.side;
    var ink=side?dark:'#ffffff',panel=side?accent:dark;
    if(active)drawGroupBackground(x,640,progress,panel,side?dark:accent,t,variant);
    else{ctx.fillStyle=panel;ctx.fillRect(x,0,640,720);}
    if(!attendance.paint(ctx,roster,st,{x:x,width:640,baseline:452,side:side,active:active},guest))return false;
    ctx.globalAlpha=active?1:.60;
    text(side?'DESCANSO':'FOCO',center,quote.slot?650:108,18,ink,'pixel');
    if(guest)text(guestNames[guest.id],center,150,11,ink,'pixel');
    drawGroupClock(center,547,active?st.remaining:(side?cfg.rest:cfg.focus),active?progress:null,accent,false);
    ctx.globalAlpha=1;
  }
  rememberGroupIntro();
  return true;
}
function drawGroup(st,dark,accent,progress,roster,guest,t,variant){
  drawGroupBackground(0,1280,progress,dark,accent,t,variant);
  text(st.side?'DESCANSO':'FOCO',640,169,19,accent,'pixel');
  if(guest)text(guestNames[guest.id],640,211,12,accent,'pixel');
  var shown=window.PomodoroAttendance&&window.PomodoroAttendance.paint(ctx,roster,st,undefined,guest);
  if(!shown&&groupImage.complete&&groupImage.naturalWidth){
    var sheet=core.groupSprite;
    ctx.imageSmoothingEnabled=false;
    drawContained(groupImage,0,0,sheet.width,sheet.height,640,354,1152);
    shown=true;
  }
  if(shown)rememberGroupIntro();
  drawGroupClock(640,554,st.remaining,progress,accent,true);
}
function draw(st,t){var rb=$('addRest');if(rb&&rb.hidden!==(st.side!==1)){if(st.side!==1&&document.activeElement===rb)$('pause').focus();rb.hidden=st.side!==1;}var v=variants[st.index],pal=core.palettes[v.palette],dark=pal[0],accent=pal[1],p=Math.max(0,Math.min(1,st.elapsed/st.duration));var q=quoteFor(st);if(q.key!==lastQuoteKey){quotePrev=quoteCurrent;quoteCurrent=q;lastQuoteKey=q.key;quoteChange=t;}var fade=Math.min(1,(t-quoteChange)/1.5);if(!quotePrev)fade=1;
if(window.renderMobileTimer)window.renderMobileTimer(st,st.remaining,cfg.rounds,quoteCurrent.q);
if(isGroupVariant(v)){
  var roster=sessionAttendance,guest;
  if(v.scene==='guest'){
    if(!roster.length)roster=window.PomodoroAttendance.labels.map(function(label,id){return id;});
    guest={id:v.saint,seat:v.guestSeat};
  }
  if(!roster.length||roster.length>3||!drawSmallAttendance(st,dark,accent,p,q,roster,guest,t,v)){
    drawGroup(st,dark,accent,p,roster,guest,t,v);
  }
  drawFooter(st,fade);
  return;
}
ctx.fillStyle=dark;ctx.fillRect(0,0,640,720);ctx.fillStyle=accent;ctx.fillRect(640,0,640,720);
var activeX=st.side?960:320,activeColor=st.side?dark:accent;if(/-out$/.test(v.effect))drawSurroundingEffect(v.effect,activeX,338,155,p,activeColor,t,st.side?640:0,st.side?accent:dark,v);
var saintMix=previousSaint?Math.min(1,Math.max(0,(t-saintFadeAt)/1.2)):1;
for(var side=0;side<2;side++){var x=side?960:320,y=338,r=155,active=st.side===side,ink=side?dark:'#ffffff',border=side?dark:accent,panelAlpha=active?1:.55;ctx.globalAlpha=panelAlpha;text(side?'DESCANSO':'FOCO',x,(q.slot?650:95),18,ink,'pixel');ctx.strokeStyle=border;ctx.lineWidth=6;circle(x,y,r);ctx.stroke();if(active&&!/-out$/.test(v.effect))drawEffect(v.effect,x,y,r,p,border,t,v);var im=images[v.saint+'-'+(side?'rest':'focus')],anim=images[v.saint+'-sprite-'+(side?'rest':'focus')];if(previousSaint&&saintMix<1){var oldImage=images[previousSaint+'-sprite-'+(side?'rest':'focus')];if(oldImage&&oldImage.complete&&oldImage.naturalWidth){ctx.globalAlpha=panelAlpha*(1-saintMix);ctx.imageSmoothingEnabled=false;drawContained(oldImage,0,0,96,oldImage.naturalHeight,x,y,230);}}ctx.globalAlpha=panelAlpha*saintMix;if(anim&&anim.complete&&anim.naturalWidth){var seed=Math.floor(v.quoteSeed*4294967296),pose=active?core.spritePose(v.saint,side?'rest':'focus',st.elapsed,seed):0;ctx.imageSmoothingEnabled=false;drawContained(anim,pose*96,0,96,anim.naturalHeight,x,y,230);}else if(im&&im.complete&&im.naturalWidth){ctx.imageSmoothingEnabled=false;drawContained(im,0,0,im.naturalWidth,im.naturalHeight,x,y,230);}ctx.globalAlpha=panelAlpha;text(core.format(active?st.remaining:(side?cfg.rest:cfg.focus)),x,548,64,ink,'pixel');ctx.globalAlpha=1;}
if(saintMix>=1)previousSaint=null;
drawFooter(st,fade);
}
function drawFooter(st,fade){
text('RONDA '+(st.round+1)+' / '+cfg.rounds,640,712,11,'#ffffff','pixel');if(diagText&&(bgFailed||/fallo|error|no pudo/.test(diagText))){ctx.globalAlpha=.8;ctx.font='13px Arial';ctx.textAlign='left';ctx.fillStyle='#ffffff';ctx.fillText(diagText+' | ctx='+(audio?audio.state:'none')+(bgEl?' | fondo paused='+bgEl.paused+' t='+Math.floor(bgEl.currentTime)+' rs='+bgEl.readyState+' vol='+bgEl.volume+' mute='+bgEl.muted:''),12,700);ctx.globalAlpha=1;}if(st.side===1&&window.RestMusic)text('↑ MÚSICA',1100,712,10,'#ffffff','Arial');paintQuote(quotePrev,1-fade);paintQuote(quoteCurrent,fade);}
var lunch=null,prayer=null;
function drawLunch(){
  if(!lunch)return;
  var seconds=(performance.now()-lunch.started)/1000;
  var background='#202b38';
  ctx.fillStyle=background;ctx.fillRect(0,0,1280,720);
  text('ALMUERZO',640,140,23,'#ffd899','pixel');
  window.PomodoroAttendance.paint(ctx,lunch.roster,{elapsed:seconds,side:0},
    {x:0,width:1280,baseline:456,side:0,active:true,lunch:true});
  text(core.format(Math.floor(seconds)),640,550,62,'#ffffff','pixel');
  if(window.RestMusic)text('↑ MÚSICA',1100,712,14,'#ffffff','Arial');
  var current=lunch;
  requestAnimationFrame(function(){if(lunch===current)drawLunch();});
}
function openLunch(){
  if(lunch||prayer||!window.PomodoroAttendance)return;
  var roster=running?sessionAttendance:window.PomodoroAttendance.selection();
  var savedRating=$('studyRating');
  lunch={started:performance.now(),startedAt:Date.now(),running:running,paused:paused,roster:roster.length?roster.slice():
    window.PomodoroAttendance.labels.map(function(_,id){return id;}),rating:savedRating&&!savedRating.hidden};
  if(lunch.rating)savedRating.hidden=true;
  if(running&&!paused)toggle();
  else stopAudio();
  $('setup').hidden=true;$('player').hidden=false;$('controls').hidden=true;
  $('lunchControls').hidden=false;$('finishLunch').focus();
  if(window.RestMusic)window.RestMusic.phase(true,pauseBackground,playNoise);
  drawLunch();
}
function closeLunch(){
  if(!lunch)return;
  var previous=lunch,seconds=(performance.now()-lunch.started)/1000;
  lunch=null;
  if(window.PomodoroHistory)window.PomodoroHistory.recordLunch({startedAt:previous.startedAt,seconds:Math.max(0,Math.floor(seconds)),
    completed:true,attendees:previous.roster});
  var stage=previous.running&&!countdownEnds?core.stage(cfg,clock()):null;
  if(window.RestMusic)window.RestMusic.end();
  $('lunchControls').hidden=true;$('controls').hidden=false;
  if(window.RestMusic&&stage&&stage.side===1&&previous.paused)window.RestMusic.phase(true,pauseBackground,playNoise);
  var status='Almuerzo · '+core.format(Math.floor(seconds));
  if(previous.running){
    if(!previous.paused)toggle();
    else if(stage)draw(stage,clock());
    else drawCountdown();
    $('pause').focus();
    if(previous.rating){
      $('studyRating').hidden=false;
      var ratingButton=$('studyRating').querySelector('div:not([hidden]) button');
      if(ratingButton)ratingButton.focus();
    }
    var notice=$('lunchResult');
    notice.textContent=status;notice.hidden=false;
    clearTimeout(lunchNotice);
    lunchNotice=setTimeout(function(){notice.hidden=true;},5000);
  }else{
    $('player').hidden=true;$('setup').hidden=false;
    $('message').textContent=status;$('startLunch').focus();
  }
}
function rosaryLoop(){
  var points=[],distance=0;
  for(var i=0;i<=160;i++){
    var angle=Math.PI+i/160*Math.PI*2;
    var x=640+Math.sin(angle)*(94+22*Math.cos(angle));
    var y=221-92*Math.cos(angle);
    var previous=points[points.length-1];
    if(previous)distance+=Math.sqrt(Math.pow(x-previous.x,2)+Math.pow(y-previous.y,2));
    points.push({x:x,y:y,distance:distance});
  }
  var beads=[],next=1;
  for(var decade=0;decade<5;decade++){
    for(var bead=0;bead<11;bead++){
      if(decade===4&&bead===10)break;
      var target=distance*(1.7+decade*11.8+bead)/60.6;
      while(points[next].distance<target)next++;
      var after=points[next],before=points[next-1];
      var fraction=(target-before.distance)/(after.distance-before.distance);
      beads.push({x:before.x+(after.x-before.x)*fraction,
        y:before.y+(after.y-before.y)*fraction,large:bead===10});
    }
  }
  return {points:points,beads:beads};
}
var prayerBeads=rosaryLoop();
function rosaryBead(x,y,radius,large){
  ctx.fillStyle='#18151b';
  ctx.beginPath();ctx.arc(x+.6,y+1.4,radius+.8,0,Math.PI*2);ctx.fill();
  ctx.fillStyle=large?'#c99754':'#997054';
  ctx.beginPath();ctx.arc(x,y,radius,0,Math.PI*2);ctx.fill();
  ctx.fillStyle=large?'#f3d69b':'#d7ab7d';
  ctx.beginPath();ctx.arc(x-.7,y-.8,radius*.57,0,Math.PI*2);ctx.fill();
}
function drawRosary(){
  ctx.save();
  ctx.strokeStyle='#a28157';ctx.lineWidth=1.6;
  ctx.beginPath();
  prayerBeads.points.forEach(function(point,index){
    ctx[index?'lineTo':'moveTo'](point.x,point.y);
  });
  ctx.moveTo(640,313);ctx.lineTo(640,393);
  ctx.stroke();
  prayerBeads.beads.forEach(function(bead){
    rosaryBead(bead.x,bead.y,bead.large?4.3:3.35,bead.large);
  });
  ctx.fillStyle='#b38750';ctx.beginPath();
  ctx.moveTo(640,307);ctx.lineTo(648,313);ctx.lineTo(640,323);ctx.lineTo(632,313);ctx.closePath();ctx.fill();
  ctx.fillStyle='#f0ce8e';ctx.beginPath();ctx.arc(640,314,2.8,0,Math.PI*2);ctx.fill();
  [333,344,354,364,375].forEach(function(y,index){
    var large=index===0||index===4;
    rosaryBead(640,y,large?4.1:3.1,large);
  });
  ctx.fillStyle='#4d342a';
  ctx.fillRect(637,385,8,31);ctx.fillRect(629,392,24,8);
  ctx.fillStyle='#d9ac6f';
  ctx.fillRect(637,385,6,29);ctx.fillRect(630,392,20,6);
  ctx.fillStyle='#f1d39b';
  ctx.fillRect(637,385,2,28);ctx.fillRect(630,392,19,2);
  ctx.restore();
}
function drawPrayer(){
  if(!prayer)return;
  var seconds=(performance.now()-prayer.started)/1000;
  var glow=prayer.reduceMotion?0:(1-Math.cos(seconds*Math.PI/3))/2;
  var light=ctx.createRadialGradient(640,244,40+12*glow,640,285,600);
  light.addColorStop(0,'rgb('+Math.round(58+5*glow)+','+Math.round(48+3*glow)+',54)');light.addColorStop(.5,'#242630');light.addColorStop(1,'#171c28');
  ctx.fillStyle=light;ctx.fillRect(0,0,1280,720);
  text('REZAR EL ROSARIO',640,66,21,'#e8cda4','pixel');
  drawRosary();
  text(core.format(Math.floor(seconds)),640,457,30,'#faf0de','pixel');
  window.PomodoroAttendance.paintPrayer(ctx,prayer.roster);
  if(window.RestMusic)text('↑ MÚSICA',1100,688,14,'#b6b1b5','Arial');
  var current=prayer;
  current.drawTimer=setTimeout(drawPrayer,Math.max(16,Math.min(current.reduceMotion?1000:125,1000-(seconds%1)*1000)));
}
function openPrayer(){
  if(prayer||lunch||!window.PomodoroAttendance)return;
  var roster=running?sessionAttendance:window.PomodoroAttendance.selection();
  var savedRating=$('studyRating');
  prayer={started:performance.now(),startedAt:Date.now(),running:running,paused:paused,
    reduceMotion:window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches,
    roster:roster.length?roster.slice():window.PomodoroAttendance.labels.map(function(_,id){return id;}),
    rating:savedRating&&!savedRating.hidden};
  if(prayer.rating)savedRating.hidden=true;
  if(running&&!paused)toggle();else stopAudio();
  $('setup').hidden=true;$('player').hidden=false;$('controls').hidden=true;
  $('prayerControls').hidden=false;$('finishPrayer').focus();
  if(window.RestMusic)window.RestMusic.phase(true,pauseBackground,playNoise);
  drawPrayer();
}
function closePrayer(){
  if(!prayer)return;
  var previous=prayer,seconds=Math.max(0,Math.floor((performance.now()-prayer.started)/1000));
  prayer=null;
  clearTimeout(previous.drawTimer);
  if(window.PomodoroHistory)window.PomodoroHistory.recordPrayer({startedAt:previous.startedAt,seconds:seconds,
    completed:true,attendees:previous.roster});
  var stage=previous.running&&!countdownEnds?core.stage(cfg,clock()):null;
  if(window.RestMusic)window.RestMusic.end();
  $('prayerControls').hidden=true;$('controls').hidden=false;
  if(window.RestMusic&&stage&&stage.side===1&&previous.paused)window.RestMusic.phase(true,pauseBackground,playNoise);
  var status='Rosario · '+core.format(seconds);
  if(previous.running){
    if(!previous.paused)toggle();else if(stage)draw(stage,clock());else drawCountdown();
    $('pause').focus();
    if(previous.rating){
      $('studyRating').hidden=false;
      var ratingButton=$('studyRating').querySelector('div:not([hidden]) button');
      if(ratingButton)ratingButton.focus();
    }
    var notice=$('prayerResult');notice.textContent=status;notice.hidden=false;
    clearTimeout(prayerNotice);prayerNotice=setTimeout(function(){notice.hidden=true;},5000);
  }else{
    $('player').hidden=true;$('setup').hidden=false;
    $('message').textContent=status;$('startPrayer').focus();
  }
}
var lunchNotice;
var prayerNotice;
if($('startLunch')){
  $('startLunch').onclick=openLunch;$('lunchFromPlayer').onclick=openLunch;$('finishLunch').onclick=closeLunch;
  $('startPrayer').onclick=openPrayer;$('prayerFromPlayer').onclick=openPrayer;$('finishPrayer').onclick=closePrayer;
}
function schedule(){var version=runVersion;requestAnimationFrame(function(){tick(version);});}function tick(version){if(!running||paused||version!==runVersion)return;
if(lunch||prayer)return;
if(countdownEnds){
  var countdownRemaining=Math.max(0,Math.ceil((countdownEnds-performance.now())/1000));
  if(countdownRemaining>0&&countdownRemaining<countdownLast){countdownLast=countdownRemaining;playCountdownCue(countdownRemaining);}
  if(performance.now()>=countdownEnds){countdownEnds=0;countdownLast=0;elapsed=0;started=performance.now();startStudy();}
  else{drawCountdown();schedule();return;}
}
var t=clock(),st=core.stage(cfg,t);
if(window.RestMusic)window.RestMusic.phase(Boolean(st&&st.side===1),pauseBackground,playNoise);
if(t-lastCheckpointAt>=1){persistResume(t);lastCheckpointAt=t;}
if(!st){
  var boundary=core.totalTime(cfg);
  var finished=lastStage===variants.length-1&&t-boundary<groupFinishSeconds?completedGroupAt(boundary):null;
  if(finished){draw(finished.stage,boundary);schedule();return;}
  end(true);return;
}
var cue=st.index+':'+st.remaining;
if(lastStage!==st.index){
  finishedGroupFrame=lastStage>=0&&lastStage===st.index-1&&st.elapsed<groupFinishSeconds?completedGroupAt(t-st.elapsed):null;
  onStudyStage(st,t);
  markStageChange(st.index,t);
  if(st.side===1)pauseBackground();
  lastCue=cue;
  playCue(st.side?'rest':'focus');
}else if(st.remaining<=10&&cue!==lastCue){
  lastCue=cue;
  if(!st.side)playCue('tick');
  // On short breaks, let the rest melody play until the next focus starts.
  else if(st.round+1<cfg.rounds&&st.elapsed>=5.2)playCountdownCue(st.remaining);
}
var paintFrame=Math.floor(t*renderHz);
if(paintFrame!==lastPaintFrame){
  if(finishedGroupFrame&&t-finishedGroupFrame.boundary<groupFinishSeconds){
    draw(finishedGroupFrame.stage,finishedGroupFrame.boundary);
  }else{
    finishedGroupFrame=null;
    draw(st,t);
  }
  lastPaintFrame=paintFrame;
}
schedule();}
$('start').onclick=start;$('reroll').onclick=function(){try{var next=read();prepared=planSession(next.rounds);$('message').textContent='Nueva variante sorteada para '+next.rounds+' rondas.';}catch(e){$('message').textContent=e.message;}};$('pause').onclick=toggle;$('stop').onclick=function(){end(false);};
if($('editAttendance'))$('editAttendance').onclick=function(){if(window.PomodoroAttendance){
  window.PomodoroAttendance.syncSelection(sessionAttendance);
  window.PomodoroAttendance.onChange=function(next){
  if(!running)return;
  var at=Math.floor(clock()),previous=sessionAttendance.slice();
  previous.forEach(function(id){if(next.indexOf(id)<0)sessionAttendanceEvents.push({at:at,id:id,present:false});});
  next.forEach(function(id){if(previous.indexOf(id)<0)sessionAttendanceEvents.push({at:at,id:id,present:true});});
  sessionAttendance=next.slice();
  if(countdownEnds){sessionAttendanceInitial=next.slice();sessionAttendanceEvents=[];}
  persistResume();lastPaintFrame=-1;
  if(paused&&!countdownEnds){var stage=core.stage(cfg,clock());if(stage)draw(stage,clock());}
};
  document.getElementById('openAttendance').click();
}};
if($('editAttendance'))$('editAttendance').addEventListener('focus',function(){if(running)showControls();});
var setupRows=Array.prototype.map.call(
  document.querySelectorAll('[data-tv-row]'),
  function(row){return Array.prototype.slice.call(row.querySelectorAll('button'));}
);
var pendingResume=null;
try{pendingResume=JSON.parse(localStorage.getItem(resumeKey));if(!pendingResume||pendingResume.resume!==true||!pendingResume.cfg)pendingResume=null;}catch(e){pendingResume=null;}
function clearResume(){
  pendingResume=null;
  try{localStorage.removeItem(resumeKey);}catch(e){}
  if($('resumeSession'))$('resumeSession').hidden=true;
}
if(pendingResume){
  $('resumeSession').hidden=false;
  $('resumeSaved').onclick=function(){start(pendingResume);};
  $('discardSaved').onclick=function(){clearResume();$('start').focus();};
}
$('addRest').onclick=function(){addRest(300);showControls();};
$('rewind').onclick=function(){seek(-10);};
$('forward').onclick=function(){seek(10);};
var editing=null;

function setEditing(button){
  if(editing)editing.classList.remove('editing');
  editing=button;
  if(editing)editing.classList.add('editing');
  if($('hint'))$('hint').textContent=editing
    ? '◀ Restar · Sumar ▶ · OK para listo'
    : 'Flechas para moverte · OK para elegir';
}

setupRows.forEach(function(row){
  row.forEach(function(button){
    if(!button.hasAttribute('data-unit'))return;
    button.onclick=function(){setEditing(editing===button?null:button);};
    button.addEventListener('blur',function(){
      if(editing===button)setEditing(null);
    });
  });
});

function setBg(index){bgIndex=(index+bgList.length)%bgList.length;try{localStorage.setItem('pomodoroBg',String(bgIndex));}catch(e){}$('muteNoise').textContent='Fondo: '+bgList[bgIndex].label;if($('bgSetup'))$('bgSetup').textContent='Fondo: '+bgList[bgIndex].label;pauseBackground();avStop();bgLoaded=-1;if(running&&!paused)playNoise();}
function setNoiseMuted(){}
$('muteNoise').onclick=function(){setBg(bgIndex+1);showControls();};
if($('bgSetup'))$('bgSetup').onclick=function(){setBg(bgIndex+1);};
function setEngine(next){if(running)return;stopBackground();engine=next;try{localStorage.setItem('pomodoroEngine',engine);}catch(e){}bgLoaded=-1;if($('engineSetup'))$('engineSetup').textContent='Motor: '+ENGINE_LABEL[engine];diag('motor: '+ENGINE_LABEL[engine]);}
if($('engineSetup')){$('engineSetup').textContent='Motor: '+ENGINE_LABEL[engine];$('engineSetup').onclick=function(){setEngine(ENGINES[(ENGINES.indexOf(engine)+1)%ENGINES.length]);};}
var testTimer=null;
function testSound(){
  if(running)return;
  var item=bgList[bgIndex];diag('probando sonido con motor '+ENGINE_LABEL[engine]+'…');
  try{if(audio&&audio.resume)audio.resume();}catch(e){}
  playCue('three');if(testBeepTimer)clearTimeout(testBeepTimer);testBeepTimer=setTimeout(function(){testBeepTimer=null;playCue('focus');},1000);
  if(item.src)playBackground(item);
  if(testTimer)clearTimeout(testTimer);
  testTimer=setTimeout(function(){testTimer=null;if(!running)stopBackground();diag('prueba terminada (motor '+ENGINE_LABEL[engine]+')');},6000);
}
if($('testSound'))$('testSound').onclick=testSound;
setBg(bgIndex);

function adjust(button,offset){
  var min=Number(button.getAttribute('data-min'));
  var max=Number(button.getAttribute('data-max'));
  setNumberButton(button,Math.max(min,Math.min(max,Number(button.value)+offset)));
  try{saveTvPreset(read());}catch(e){}
}
function setNumberButton(button,value){
  var unit=button.getAttribute('data-unit');
  button.value=String(value);
  button.textContent=unit?value+' '+unit:String(value);
}

function moveBetweenControls(container,key){
  var buttons=Array.prototype.filter.call(container.querySelectorAll('button'),function(button){
    return !button.closest('[hidden]');
  });
  var position=buttons.indexOf(document.activeElement);
  var next=position<0?0:position+(key===37?-1:1);
  buttons[Math.max(0,Math.min(buttons.length-1,next))].focus();
}

function moveFocus(key){
  var active=document.activeElement;
  if(running){
    if(key===40)$('muteNoise').focus();
    if(key===38&&window.RestMusic)window.RestMusic.open();
    if(key===37||key===39)moveBetweenControls($('controls'),key);
    return;
  }
  var visibleRows=setupRows.map(function(buttons){
    return buttons.filter(function(button){return !button.hidden&&(!button.closest||!button.closest('[hidden]'));});
  }).filter(function(buttons){return buttons.length;});
  for(var row=0;row<visibleRows.length;row++){
    var column=visibleRows[row].indexOf(active);
    if(column<0)continue;
    var nextRow=row+(key===38?-1:key===40?1:0);
    if(nextRow<0||nextRow>=visibleRows.length)return;
    var buttons=visibleRows[nextRow];
    var nextColumn=column+(key===37?-1:key===39?1:0);
    buttons[Math.max(0,Math.min(buttons.length-1,nextColumn))].focus();
    return;
  }
  $('start').focus();
}

document.addEventListener('visibilitychange',function(){if(document.hidden&&running)persistResume();if(!document.hidden&&running&&!paused){if(audio&&audio.resume)try{audio.resume();}catch(e){}playNoise();}});
document.addEventListener('keydown',function(e){
  if(e.target&&e.target.tagName==='INPUT')return;
  var key=e.keyCode;
  if(lunch||prayer){
    if([13,27,32,37,38,39,40,10009].indexOf(key)>=0){
      e.preventDefault();
      var lunchControls=$(prayer?'prayerControls':'lunchControls'),active=document.activeElement;
      if(key===38&&window.RestMusic)window.RestMusic.open();
      else if(key===37||key===39)moveBetweenControls(lunchControls,key);
      else if((key===13||key===32)&&!e.repeat&&lunchControls.contains(active))active.click();
    }
    return;
  }
  if(running)showControls();
  if(running&&!paused&&bgEl&&bgEl.paused&&bgList[bgIndex].src)playNoise();
  if(key===10009||key===27){
    e.preventDefault();
    if(e.repeat)return;
    if(countdownEnds){countdownEnds=performance.now();return;}
    if(editing)setEditing(null);
    else if(running)end(false);
    else if(window.tizen)try{tizen.application.getCurrentApplication().exit();}catch(err){}
    return;
  }
  var active=document.activeElement;
  if((key===13||key===32)&&active&&active.tagName==='BUTTON'){
    e.preventDefault();
    if(!e.repeat)active.click();
    return;
  }
  if(key>=37&&key<=40){
    e.preventDefault();
    if(countdownEnds&&(key===37||key===39)){countdownEnds=performance.now();return;}
    if(editing)adjust(editing,(key===39||key===38)?1:-1);
    else moveFocus(key);
  }
});
restoreTvPreset();
$(pendingResume?'resumeSaved':'start').focus();
try{var Audio=window.AudioContext||window.webkitAudioContext;if(Audio){audio=new Audio();loadCueBuffers();}}catch(e){}
initCueElements();
window.PomodoroDebug={state:function(){var st=running&&!countdownEnds?core.stage(cfg,clock()):null;return {running:running,paused:paused,countdown:!!countdownEnds,elapsed:running?clock():0,stage:st,extra:cfg&&cfg.extra?cfg.extra.slice():[],total:cfg?core.totalTime(cfg):0,bgIndex:bgIndex,bgPaused:bgEl?bgEl.paused:null,bgSrc:bgEl?bgEl.src:null,bgTime:bgEl?bgEl.currentTime:0,bgFailed:bgFailed,engine:engine,bufActive:!!bufSource,diag:diagText};},setEngine:function(e){setEngine(e);},startRest:function(round,remaining){if(!running)start({rest:true,round:round,remaining:remaining});}};
})();
