(function(root){
'use strict';
var effects=['ring','water','rain','snow','pixels','water-out','rain-out','snow-out','pixels-out','bar','bar-out'];
var palettes=[['#101b30','#56d9ff'],['#27172e','#ff94c2'],['#10271f','#7ef0b1'],['#2c2010','#ffd16d'],['#1d1c3a','#b9adff'],['#2b1718','#ff9d85'],['#10283a','#82d0f5'],['#301a2b','#f4a6df'],['#1b2813','#d1ed8a'],['#282020','#f0b994']];
var saints=['jose','francisco','maria','miguel','espiritu','josemaria','teresa','agustin','alvaro','pedro','tomas','francisco_sales'];
var scenes=saints.concat('grupo');
var groupSprite={width:384,height:96,columns:6};
function shuffle(a){a=a.slice();for(var i=a.length-1;i>0;i--){var j=Math.floor(Math.random()*(i+1)),t=a[i];a[i]=a[j];a[j]=t;}return a;}
function plan(rounds,firstScene,onlyScene,availableScenes){
  var out=[],deck=[],people=[],peopleByPool=new Map(),used={},roundSaint=null;
  for(var i=0;i<rounds*2;i++){
    if(!deck.length)deck=shuffle(effects);
    if(i%2===0){
      if(onlyScene){
        roundSaint=onlyScene;
      }else{
        var pool=typeof availableScenes==='function'?availableScenes(i/2):(availableScenes||scenes);
        people=peopleByPool.get(pool);
        if(!people||!people.length){
          people=shuffle(pool);
          peopleByPool.set(pool,people);
          var first=i===0?people.indexOf(firstScene):-1;
          if(first>=0)people.push(people.splice(first,1)[0]);
        }
        if(availableScenes&&people[people.length-1]===roundSaint&&pool.length>1){
          if(people.length===1){
            people=shuffle(pool.filter(function(id){return id!==roundSaint;}));
            peopleByPool.set(pool,people);
          }else{
            people.unshift(people.pop());
          }
        }
        roundSaint=people.pop();
      }
    }
    var e=deck.pop(),p,choices=[];
    for(var n=0;n<palettes.length;n++)if(!used[e+':'+n])choices.push(n);
    if(!choices.length){
      for(n=0;n<palettes.length;n++){delete used[e+':'+n];choices.push(n);}
    }
    p=choices[Math.floor(Math.random()*choices.length)];
    used[e+':'+p]=true;
    out.push({effect:e,palette:p,saint:roundSaint,quoteSeed:Math.random()});
  }
  return out;
}
function totalTime(cfg){var extra=cfg.extra||[],total=(cfg.focus+cfg.rest)*cfg.rounds;for(var i=0;i<cfg.rounds;i++)total+=extra[i]||0;return total;}
function stage(cfg,seconds){var extra=cfg.extra||[],start=0;for(var round=0;round<cfg.rounds;round++){var rest=cfg.rest+(extra[round]||0),cycle=cfg.focus+rest;if(seconds<start+cycle){var within=seconds-start,side=within<cfg.focus?0:1,elapsed=side?within-cfg.focus:within,duration=side?rest:cfg.focus;return {round:round,side:side,index:round*2+side,elapsed:elapsed,duration:duration,remaining:Math.ceil(duration-elapsed)};}start+=cycle;}return null;}
function quoteInterval(side,variant){
  return (side?120:600)+Math.floor(variant.quoteSeed*121)-60;
}
function quotePosition(cfg,st,variants){
  var slot=Math.floor(st.elapsed/quoteInterval(st.side,variants[st.index]));
  var index=slot;
  for(var round=0;round<st.round;round++){
    var duration=st.side?cfg.rest+((cfg.extra||[])[round]||0):cfg.focus;
    var variant=variants[round*2+st.side];
    index+=Math.ceil(duration/quoteInterval(st.side,variant));
  }
  return {slot:slot,index:index};
}
function format(n){n=Math.max(0,n);var h=Math.floor(n/3600),m=Math.floor(n%3600/60),s=n%60;return(h?String(h)+':':'')+(m<10?'0':'')+m+':'+(s<10?'0':'')+s;}
function spritePose(saint,side,elapsed,seed){
  if(saint==='tomas'){
    if(side==='rest')return 0;
    var study=elapsed%10.2;
    if(study<9)return 4+Math.min(23,Math.floor((study%3.3)*24/3.3));
    return study<9.28?1:study<9.87?2:3;
  }
  var period=side==='rest'?12+seed%7:8+seed%6;
  var phase=(elapsed+period-2-seed%4/4)%period;
  if(phase<.24)return 1;
  if(phase<(side==='rest'?1:.75))return 2;
  if(phase<(side==='rest'?1.3:1.03))return 3;
  return 0;
}
function actionPose(t,start,hold){
  var actionTime=t-start;
  if(actionTime<0||actionTime>=hold+.52)return 0;
  if(actionTime<.24||actionTime>=hold+.24)return 1;
  return 2;
}
function groupPose(side,elapsed){
  var rest=side==='rest',t=elapsed%(rest?11:13);
  var page=actionPose(t,rest?6.2:2.6,rest?.45:.56);
  var mate=actionPose(t,rest?1:6.1,rest?1.8:1.25);
  var writing=rest?0:Math.floor(t*3)%2;
  return page+mate*3+writing*9;
}
var core={shuffle:shuffle,quotePosition:quotePosition,spritePose:spritePose,groupPose:groupPose,groupSprite:groupSprite,effects:effects,palettes:palettes,saints:saints,plan:plan,stage:stage,totalTime:totalTime,format:format};if(typeof module!=='undefined'&&module.exports)module.exports=core;root.TimerCore=core;
})(typeof window!=='undefined'?window:this);
