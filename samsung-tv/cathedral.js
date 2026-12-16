(function(){
'use strict';

var key='pomodoroCathedralProgress',blocks=0,credited=[];
var perBuilding=20,goal=40;
try{
  var saved=JSON.parse(localStorage.getItem(key));
  if(saved&&Number.isInteger(saved.blocks))blocks=Math.min(goal,Math.max(0,saved.blocks));
  if(saved&&Array.isArray(saved.credited))credited=saved.credited.slice(0,goal);
}catch(e){}

function building(ids,slug,lastStage){
  return {
    image:document.getElementById(ids[0]),
    status:document.getElementById(ids[1]),
    progress:document.getElementById(ids[2]),
    slug:slug,lastStage:lastStage
  };
}
var gothic=building(['cathedralImage','cathedralStatus','cathedralMeter'],'gotica',9);
var basilica=building(['basilicaImage','basilicaStatus','basilicaMeter'],'basilica',8);

function completed(){return blocks===goal?1:0;}
function renderBuilding(item,count,locked){
  var stage=Math.floor(count*item.lastStage/perBuilding);
  item.image.src='assets/catedral/'+item.slug+'/e'+stage+'.webp';
  item.progress.value=count;
  item.status.textContent=locked?'Se desbloquea al completar la gótica':
    (count===perBuilding?'Completa · ':'')+count+' de '+perBuilding+' bloques de foco';
}
function render(){
  renderBuilding(gothic,Math.min(blocks,perBuilding),false);
  renderBuilding(basilica,Math.max(0,blocks-perBuilding),blocks<perBuilding);
}
function recordFocusBlock(id){
  if(blocks>=goal||credited.indexOf(id)>=0)return;
  credited.push(id);
  blocks++;
  try{localStorage.setItem(key,JSON.stringify({blocks:blocks,done:completed(),credited:credited}));}catch(e){}
  render();
}
var canvas=document.getElementById('constructionCanvas');
var screen=canvas.getContext('2d');
var work=document.createElement('canvas');
work.width=canvas.width;
work.height=canvas.height;
var masonry=work.getContext('2d');
var title=document.getElementById('constructionTitle');
var status=document.getElementById('constructionStatus');
var meter=document.getElementById('constructionMeter');
var action=document.getElementById('constructionAction');
var drawings={},replayState=null,frame=0;

function loadDrawing(slug,transitions){
  if(!drawings[slug]){
    var items=[];
    for(var i=0;i<=transitions.length;i++){
      items.push(new Promise(function(resolve,reject){
        var image=new Image();
        image.onload=function(){resolve(image);};
        image.onerror=reject;
        image.src='assets/catedral/'+slug+'/e'+i+'.webp';
      }));
    }
    drawings[slug]=Promise.all(items).catch(function(error){delete drawings[slug];throw error;});
  }
  return drawings[slug];
}

function stopReplay(){
  cancelAnimationFrame(frame);
  replayState=null;
}

function showWork(finalImage,isFinished){
  screen.clearRect(0,0,canvas.width,canvas.height);
  if(!isFinished){
    screen.globalAlpha=.14;
    screen.drawImage(finalImage,0,0);
    screen.globalAlpha=1;
  }
  screen.drawImage(work,0,0);
}

function finishReplay(state){
  if(replayState!==state||!state.images)return;
  cancelAnimationFrame(frame);
  var finalImage=state.images[state.images.length-1];
  masonry.clearRect(0,0,work.width,work.height);
  masonry.drawImage(finalImage,0,0);
  showWork(finalImage,true);
  meter.value=1;
  state.playing=false;
  status.textContent=state.preview?'Vista previa completa':'Construcción completa';
  action.textContent='Repetir';
}

function animate(state){
  var first=performance.now(),last=0,stage=0,brick=0,placed=0,lastPiece=null,lastDrop=0;
  var transitions=state.transitions,images=state.images;
  var total=transitions.reduce(function(sum,tiles){return sum+tiles.length;},0);
  var finalImage=images[images.length-1];
  var duration=9000;
  masonry.clearRect(0,0,work.width,work.height);
  masonry.drawImage(images[0],0,0);
  function paint(now){
    if(replayState!==state)return;
    var progress=Math.max(0,Math.min(1,(now-first)/duration));
    if(progress===1){finishReplay(state);return;}
    if(now-last<33){frame=requestAnimationFrame(paint);return;}
    last=now;
    var eased=progress*progress*(3-2*progress),target=Math.floor(eased*total);
    while(placed<target&&stage<transitions.length){
      var tiles=transitions[stage];
      if(brick===tiles.length){
        masonry.clearRect(0,0,work.width,work.height);
        masonry.drawImage(images[++stage],0,0);
        brick=0;
        continue;
      }
      var tile=tiles[brick++],x=(tile%128)*2,y=Math.floor(tile/128)*2;
      masonry.clearRect(x,y,2,2);
      masonry.drawImage(images[stage+1],x,y,2,2,x,y,2,2);
      placed++;
      if(now-lastDrop>=165){lastDrop=now;lastPiece={x:x,y:y};}
    }
    showWork(finalImage,false);
    if(lastPiece){
      var fall=Math.min(1,(now-lastDrop)/165);
      screen.fillStyle='#e9bb7b';
      screen.fillRect(lastPiece.x,Math.round(lastPiece.y-18*(1-fall*fall)),2,2);
    }
    meter.value=placed/total;
    frame=requestAnimationFrame(paint);
  }
  frame=requestAnimationFrame(paint);
}

function replay(slug){
  stopReplay();
  var transitions=window.PomodoroConstruction[slug];
  var state={slug:slug,transitions:transitions,playing:true,skip:false,
    preview:blocks<(slug==='gotica'?perBuilding:goal)};
  replayState=state;
  title.textContent=slug==='gotica'?'Catedral gótica':'Basílica';
  canvas.setAttribute('aria-label','Construcción de '+title.textContent);
  status.textContent=state.preview?'Vista previa de la obra completa':'Preparando la construcción';
  meter.value=0;
  screen.clearRect(0,0,canvas.width,canvas.height);
  action.textContent='Saltar';
  loadDrawing(slug,transitions).then(function(images){
    if(replayState!==state)return;
    state.images=images;
    if(state.skip||(window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches))finishReplay(state);
    else{
      if(!state.preview)status.textContent='Construcción en curso';
      animate(state);
    }
  }).catch(function(){
    if(replayState!==state)return;
    state.playing=false;
    action.textContent='Reintentar';
    status.textContent='No se pudieron cargar las etapas.';
  });
}
action.onclick=function(){
  if(!replayState)return;
  if(replayState.playing){replayState.skip=true;finishReplay(replayState);}
  else replay(replayState.slug);
};
window.PomodoroCathedral={recordFocusBlock:recordFocusBlock,render:render,replay:replay,
  stopReplay:stopReplay,progress:function(){return {blocks:blocks,done:completed()};}};
render();
})();
