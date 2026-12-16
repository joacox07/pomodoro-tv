'use strict';
var assert=require('assert'),fs=require('fs'),vm=require('vm'),core=require('./core.js');
core.saints.forEach(function(saint){
  ['focus','rest'].forEach(function(side){
    var sheet=fs.readFileSync(__dirname+'/assets/sprites/'+saint+'-'+side+'-v2.png');
    var frameCount=sheet.readUInt32BE(16)/96;
    var used=new Set();
    for(var tick=0;tick<1800;tick++){
      var pose=core.spritePose(saint,side,tick/30,4294967295);
      assert(Number.isInteger(pose)&&pose>=0&&pose<frameCount, saint+' '+side);
      used.add(pose);
    }
    if(saint==='tomas'&&side==='focus'){
      assert.equal(used.size,27,'writing and page turn must play');
    }else{
      assert.equal(used.size,saint==='tomas'?1:4, saint+' '+side);
    }
  });
});
var cast=core.plan(13).filter(function(_,i){return i%2===0;}).map(function(v){return v.saint;});
assert.equal(new Set(cast).size,13,'the full rotation includes 13 distinct scenes');
assert(cast.indexOf('grupo')>=0,'the group shares the rotation with the saints');
var ordered=core.plan(13,'grupo');
assert.deepStrictEqual(ordered.slice(0,2).map(function(v){return v.saint;}),['grupo','grupo']);
assert.equal(new Set(ordered.map(function(v){return v.saint;})).size,13,'the group appears only once per deck');
var groupOnlyPlan=core.plan(4,undefined,'grupo');
assert.equal(groupOnlyPlan.length,8);
assert(groupOnlyPlan.every(function(v){return v.saint==='grupo';}),'only-group plan keeps every round on the group');
assert(new Set(groupOnlyPlan.map(function(v){return v.palette;})).size>1,'only-group plan still varies palettes');
var groupSheet=fs.readFileSync(__dirname+'/assets/sprites/grupo.png');
assert.equal(groupSheet[25],3,'group sprites use indexed color');
var groupPalette=groupSheet.indexOf('PLTE');
assert(groupPalette>0&&groupSheet.readUInt32BE(groupPalette-4)<=24*3,'the group shares the saints’ 24-color limit');
assert.equal(groupSheet.readUInt32BE(16),core.groupSprite.width*core.groupSprite.columns);
assert.equal(groupSheet.readUInt32BE(20),core.groupSprite.height*3);
['focus','rest'].forEach(function(side){
  var used=new Set();
  for(var tick=0;tick<600;tick++){
    var pose=core.groupPose(side,tick/30);
    assert(Number.isInteger(pose)&&pose>=0&&pose<18);
    used.add(pose);
  }
  assert(used.has(2),'the group lifts and turns a page during '+side);
  assert(used.has(6),'the group raises the mate during '+side);
});
var cfg={focus:3,rest:2,rounds:2};
[[0,0,3],[2.999,0,1],[3,1,2],[4.999,1,1],[5,0,3],[8,1,2],[9.999,1,1]].forEach(function(t){var s=core.stage(cfg,t[0]);assert.equal(s.side,t[1]);assert.equal(s.remaining,t[2]);});assert.equal(core.stage(cfg,10),null);
var ex={focus:3,rest:2,rounds:2,extra:[300,0]};var e1=core.stage(ex,3);assert.equal(e1.side,1);assert.equal(e1.duration,302);assert.equal(e1.remaining,302);assert.equal(core.stage(ex,304).remaining,1);assert.equal(core.stage(ex,305).side,0,'next round starts right after extended rest');assert.equal(core.stage(ex,305).round,1);assert.equal(core.stage(ex,308).side,1);assert.equal(core.stage(ex,308).duration,2,'later rests not extended');assert.equal(core.totalTime(ex),310);assert.equal(core.stage(ex,310),null);ex.extra=[600,300];assert.equal(core.totalTime(ex),910);assert.equal(core.totalTime(cfg),10);
var schedule={focus:25*60,rest:5*60,rounds:3,extra:[300]};
var quoteVariants=Array.from({length:6},function(){return {quoteSeed:0.5};});
[[0,0,0],[599.99,0,0],[600,1,1],[1200,2,2],
 [1500,0,0],[1619.99,0,0],[1620,1,1],[1980,4,4],
 [2100,0,3],[3600,0,5],[3720,1,6],[3900,0,6]].forEach(function(t){
  assert.deepStrictEqual(core.quotePosition(schedule,core.stage(schedule,t[0]),quoteVariants),
    {slot:t[1],index:t[2]},'quote at second '+t[0]);
});
quoteVariants[0].quoteSeed=0;
quoteVariants[1].quoteSeed=0.999;
[[539.99,0,0],[540,1,1],[1679.99,0,0],[1680,1,1],
 [2039.99,2,2],[2040,3,3],[2100,0,3],[3600,0,4]].forEach(function(t){
  assert.deepStrictEqual(core.quotePosition(schedule,core.stage(schedule,t[0]),quoteVariants),
    {slot:t[1],index:t[2]},'varied quote interval at second '+t[0]);
});
assert.equal((25*60+5*60)*4,7200);
for(var j=0;j<30;j++){var p=core.plan(18),seen={};assert.equal(new Set(p.slice(0,10).map(function(v){return v.effect;})).size,10);p.forEach(function(v){var k=v.effect+v.palette;assert(!seen[k]);seen[k]=true;});}
var ids=['setup','player','canvas','brownNoise','focusMin','focusSec','restMin','restSec','rounds','sound','noise','start','reroll','rewind','pause','forward','addRest','stop','bgSetup','testSound','engineSetup','muteNoise','controls','hint','message','resumeSession','resumeSaved','discardSaved'],els={},now=0,cb,ctx={};['beginPath','arc','rect','fillRect','moveTo','lineTo','closePath','fill','stroke','save','clip','restore','ellipse','drawImage','fillText'].forEach(function(n){ctx[n]=function(){};});var framesDrawn=0;
ctx.fillRect=function(x,y,w,h){if(x===0&&y===0&&w===640&&h===720)framesDrawn++;};
var quoteMeasurements=0;
ctx.measureText=function(t){quoteMeasurements++;return {width:t.length*10};};ids.forEach(function(id){els[id]={id:id,value:'',hidden:false,textContent:'',tagName:'BUTTON',setAttribute:function(){},classList:{add:function(){},remove:function(){}},addEventListener:function(){},hasAttribute:function(){return false;},getAttribute:function(){return '0';},focus:function(){document.activeElement=this;}};});els.canvas.getContext=function(){return ctx;};els.focusMin.value='0';els.focusSec.value='3';els.restMin.value='0';els.restSec.value='2';els.rounds.value='2';els.sound.value='off';els.noise.value='on';
els.brownNoise={play:function(){noiseStarts++;},pause:function(){noiseStops++;},volume:1,muted:false};
var document={getElementById:function(id){return els[id];},activeElement:null,addEventListener:function(){},querySelectorAll:function(){return [];}};var noiseBuffers=0,noiseStarts=0,noiseStops=0,noiseGain,cueCount=0,cueFrequencies=[];
function AudioContext(){
  this.sampleRate=8;
  this.currentTime=0;
  this.destination={};
  this.resume=function(){};
  this.createGain=function(){return {gain:{setValueAtTime:function(){},exponentialRampToValueAtTime:function(){}},connect:function(){}};};
  this.createOscillator=function(){
    return {frequency:{set value(v){cueFrequencies.push(v);}},connect:function(){},start:function(){cueCount++;},stop:function(){}};
  };
}
var played=[];
document.createElement=function(){return {paused:true, load:function(){}, pause:function(){this.paused=true;}, play:function(){this.paused=false;played.push(this.src.split('/').pop());}};};
var saintOnlyCore=Object.assign({},core,{plan:function(rounds){
  var plan;
  do{plan=core.plan(rounds);}while(plan.some(function(v){return v.saint==='grupo';}));
  return plan;
}});
var window={TimerCore:saintOnlyCore,AudioContext:AudioContext};var s={window:window,document:document,setTimeout:function(){return 1;},clearTimeout:function(){},Image:function(){this.complete=true;this.naturalWidth=96;},performance:{now:function(){return now;}},requestAnimationFrame:function(fn){cb=fn;},QUOTES:[[{texto:'a',autor:'b',referencia:'c'}],[{texto:'d',autor:'e',referencia:'f'}]],Math:Math,Number:Number,String:String,isFinite:isFinite};vm.runInNewContext(fs.readFileSync(__dirname+'/app.js','utf8'),s);els.reroll.onclick();assert(els.message.textContent.indexOf('2 rondas')!==-1);els.start.onclick();assert(els.setup.hidden);assert(!els.player.hidden);assert.equal(typeof els.controls,'object');
now=9999;cb();assert(els.setup.hidden,'setup remains hidden during countdown');
now=10000;cb();assert.equal(framesDrawn,1,'paint immediately after countdown');
for(var frame=1;frame<=60;frame++){now=10000+frame*1000/60;cb();}
assert(framesDrawn>=29&&framesDrawn<=31,'expected about 30 full redraws, got '+framesDrawn);
now=13100;cb();now=13200;cb();els.pause.onclick();assert.equal(els.pause.textContent,'Continuar');now=20000;els.pause.onclick();
assert.equal(quoteMeasurements,2,'measure each unchanged quote once, including the stage transition');
now=26800;cb();assert(!els.setup.hidden);assert(els.message.textContent.indexOf('completada')!==-1);
els.focusSec.value='12';
els.restSec.value='12';
els.rounds.value='2';
now=30000;
var cueStart=played.length;
els.start.onclick();
assert.equal(typeof els.muteNoise.onclick,'function','background has an independent control');
els.muteNoise.onclick();
function cueTimeline(seconds) {
  var timeline=[];
  seconds.forEach(function(second){
    now=30000+second*1000;cb();
    played.slice(cueStart).filter(function(src){return /^cue-/.test(src);})
      .forEach(function(src){timeline.push([second,src]);});
    cueStart=played.length;
  });
  return timeline;
}
var ticking='cue-tick.mp3', startFocus='cue-focus.mp3', startRest='cue-rest.mp3';
var preparing=[[7,'cue-three.mp3'],[8,'cue-two.mp3'],[9,'cue-one.mp3']];
assert.deepStrictEqual(cueTimeline(Array.from({length:10},function(_,i){return i;})),
  [[0,ticking],[1,ticking],[2,ticking],[3,ticking],[4,ticking],[5,ticking],[6,ticking]].concat(preparing),
  'initial countdown follows the reference, even with the background muted');
assert.deepStrictEqual(cueTimeline(Array.from({length:25},function(_,i){return 10+i;})),
  [[10,startFocus],[12,ticking],[13,ticking],[14,ticking],[15,ticking],[16,ticking],[17,ticking],
   [18,ticking],[19,ticking],[20,ticking],[21,ticking],[22,startRest],
   [28,ticking],[29,ticking],[30,ticking],[31,'cue-three.mp3'],[32,'cue-two.mp3'],
   [33,'cue-one.mp3'],[34,startFocus]], 'focus and rest use different transitions, synced to the timer');
assert.deepStrictEqual(cueTimeline([46,47,50,54,55,56,57,58]),[[46,startRest]],
  'the final rest and session ending stay quiet after the rest melody');
assert(!els.setup.hidden,'session ends on time');

// +5 min de descanso
els.focusMin.value='0';els.focusSec.value='3';els.restMin.value='0';els.restSec.value='2';els.rounds.value='1';
now=100000;els.start.onclick();now=109999;cb();now=110000;cb();
now=111000;cb();assert.equal(els.addRest.hidden,true,'+5 min oculto durante el foco');els.addRest.onclick();now=111500;cb();
now=113500;cb();assert.equal(els.addRest.hidden,false,'+5 min visible en el descanso');
els.addRest.onclick();els.addRest.onclick();now=118000;cb();assert(!els.player.hidden,'el descanso extendido sigue corriendo pasado el final original');
now=110000+3000+2000+600000-1;cb();assert(!els.player.hidden,'termina recien tras los +10 min');
now=110000+3000+2000+600000+1500;cb();assert(!els.setup.hidden&&els.message.textContent.indexOf('completada')!==-1,'termina tras el descanso extendido');

var tvMedia={},tvTimers=[],tvBackgroundStart=played.length;
document.createElement=function(){
  return {
    paused:true,
    currentTime:0,
    addEventListener:function(event,handler){this[event]=handler;},
    pause:function(){this.paused=true;},
    play:function(){
      var name=this.src.split('/').pop();
      if(name.indexOf('cue-')===0)assert(!tvMedia['brown.mp3']||tvMedia['brown.mp3'].paused,
        'the Samsung native cue has exclusive audio output');
      this.paused=false;
      tvMedia[name]=this;
      played.push(name);
    }
  };
};
s.setTimeout=function(fn,delay){var timer={fn:fn,at:now+delay};tvTimers.push(timer);return timer;};
s.clearTimeout=function(timer){timer.cancelled=true;};
s.window={TimerCore:saintOnlyCore,AudioContext:AudioContext,tizen:{}};
now=1;
vm.runInNewContext(fs.readFileSync(__dirname+'/app.js','utf8'),s);
els.start.onclick();
assert.deepStrictEqual(played.slice(tvBackgroundStart),['cue-tick.mp3'],
  'the first Samsung tick uses the native player before the background');
now=1001;cb();
assert.deepStrictEqual(played.slice(tvBackgroundStart),['cue-tick.mp3','cue-tick.mp3']);
now=10001;cb();
assert.equal(played[played.length-1],'cue-focus.mp3','focus starts with the native high cue');
now=11200;tvMedia['cue-focus.mp3'].ended();
tvTimers.filter(function(timer){return !timer.cancelled&&timer.at<=now;}).forEach(function(timer){timer.fn();});
assert.equal(played[played.length-1],'brown.mp3','brown noise starts automatically after the focus cue');
now=13001;cb();
assert.equal(played[played.length-1],'cue-rest.mp3','the focus closing melody uses the native player');


var saved={}, onlyScenes=[], groupFrames=0, saintFrames=0;
s.localStorage={
  getItem:function(key){return saved[key]||null;},
  setItem:function(key,value){saved[key]=value;},
  removeItem:function(key){delete saved[key];}
};
ctx.drawImage=function(image){
  if(/grupo\.png$/.test(image.src||''))groupFrames++;
  else if(/assets\/(santos|sprites)\//.test(image.src||''))saintFrames++;
};
var orderedCore=Object.assign({},core,{plan:function(rounds,firstScene,onlyScene){
  onlyScenes.push(onlyScene);
  return core.plan(rounds,firstScene,onlyScene);
}});
s.window={TimerCore:orderedCore,AudioContext:AudioContext,tizen:{}};
function loadTv(){vm.runInNewContext(fs.readFileSync(__dirname+'/app.js','utf8'),s);}
now=30000;loadTv();
els.rounds.value='2';
els.reroll.onclick();
els.start.onclick();
now=31000;cb();
els.stop.onclick();
assert.equal(groupFrames,0,'a cancelled countdown does not draw the group');
now=40000;loadTv();
els.start.onclick();
now=50000;cb();
assert.equal(groupFrames,1,'the first focus opens with the group');
now=53000;cb();
assert.equal(groupFrames,2,'the first rest stays on the group');
now=55000;cb();
assert.equal(groupFrames,3,'the second round also uses the group');
els.stop.onclick();
now=60000;loadTv();
els.start.onclick();
now=70000;cb();
assert.equal(groupFrames,4,'after reloading, subsequent sessions also stay on the group');
assert.equal(saintFrames,0,'no saint sprites are drawn in TV group-only mode');
assert.deepStrictEqual(onlyScenes,['grupo','grupo','grupo']);

els.stop.onclick();
var presetFields=['focusMin','focusSec','restMin','restSec','rounds'];
function setPreset(values){
  presetFields.forEach(function(id,i){els[id].value=String(values[i]);});
}
function readPreset(){
  return presetFields.map(function(id){return els[id].value;});
}
presetFields.forEach(function(id){
  els[id].hasAttribute=function(name){return name==='data-unit';};
  els[id].getAttribute=function(){return /Min$/.test(id)?'min':/Sec$/.test(id)?'seg':'';};
});
setPreset([60,3,9,17,3]);
els.bgSetup.onclick();
var savedBackground=s.window.PomodoroDebug.state().bgIndex;
now=80000;els.start.onclick();els.stop.onclick();
setPreset([25,0,5,0,4]);
loadTv();
assert.deepStrictEqual(readPreset(),['60','3','9','17','3'],'starting saves the complete timer preset');
assert.equal(els.focusMin.textContent,'60 min','the restored number is also shown on the screen');
assert.equal(s.window.PomodoroDebug.state().bgIndex,savedBackground,'the selected background is restored');

var history=[],offers=[],begun=0;
s.Date={now:function(){return 1700000000000+now;}};
s.window.PomodoroHistory={
  record:function(session){
    var i=history.findIndex(function(item){return item.startedAt===session.startedAt;});
    if(i<0)history.push(session);else history[i]=session;
  },
  beginSession:function(){begun++;},
  offerRating:function(round){offers.push(round);},
  dismissRating:function(){}
};
loadTv();
setPreset([0,30,0,8,1]);
now=90000;els.start.onclick();els.stop.onclick();
assert.equal(history.length,0,'a cancelled countdown is not a study session');
now=100000;els.start.onclick();
now=110000;cb();
now=115000;els.pause.onclick();
now=120000;els.pause.onclick();
now=123000;els.forward.onclick();
now=125000;els.stop.onclick();
assert.equal(begun,2,'starting clears drafts from the previous session');
assert.equal(offers.length,0,'the app never asks for a rating during focus or countdown');
assert.equal(history.length,1,'a started session is saved when stopped');
assert.equal(history[0].focusSeconds,10,'reported focus excludes five seconds paused and ten skipped');
assert.equal(history[0].focus,30);
assert.equal(history[0].rest,8);
assert.equal(history[0].rounds,1);
assert.equal(history[0].completed,false);
assert(history[0].startedAt>0);
setPreset([0,3,0,2,1]);
now=130000;els.start.onclick();
now=140000;cb();
now=143000;cb();
assert.deepStrictEqual(offers,[1],'the first break offers a rating while the timer runs');
assert.equal(s.window.PomodoroDebug.state().stage.side,1);
assert(history[1].inProgress,'progress is saved before a possible rating');
now=145000;cb();
assert.equal(history.length,2,'ending finalizes the same history entry');
assert(!history[1].inProgress);
assert.equal(history[1].focusSeconds,3);
assert.equal(history[1].completed,true);
assert.equal(history[1].completedRounds,1);
console.log('TV: etapas, 30 sorteos, inicio, pausa, final, audio Samsung y estreno del grupo: OK');
