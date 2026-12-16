(function () {
'use strict';

var setup=document.getElementById('setup');
var panel=document.getElementById('attendancePanel');
var options=document.getElementById('attendanceOptions');
var open=document.getElementById('openAttendance');
var close=document.getElementById('closeAttendance');
var labels=['Joaco','Tomi','Alvi','Tomka','Chinchu','Camscaner','Gonza','Juanpe','Panchi','guidance'];
var storageKey='pomodoroPresentes',cell=96,atlas=new Image(),furniture=new Image(),tiles=[],selected=[];
var returnToPlayer=false;
// Horizontal alpha bounds across both poses, in atlas pixels.
var bodyBounds=[[8,88],[8,87],[5,90],[7,90],[7,88],[4,92],[7,90],[8,87],[8,87],[8,88]];
var mateOwner=2,thermosSpace=18,seatGap=3;
var guestIds=['jose','josemaria','tomas','agustin','francisco_sales','maria','teresa'];
var guestAtlas=new Image(),guestWidth=94;
var stretches=new Image(),stretchProps=new Image(),poseSize=112;
var lunchAtlas=new Image();
lunchAtlas.src='assets/sprites/almuerzo.png';
stretches.src='assets/sprites/estiramientos.png';
stretchProps.src='assets/sprites/estiramientos-utiles.png';
var actionSheets={};
var actionCanvas=document.createElement('canvas');actionCanvas.width=96;actionCanvas.height=96;
var actionContext=actionCanvas.getContext('2d');actionContext.imageSmoothingEnabled=false;
var walkAtlas=new Image(),prayerAtlas=new Image();
walkAtlas.src='assets/sprites/caminata-perfil.png';
prayerAtlas.src='assets/sprites/oracion.png';
['restA','restB','workA','workB','study','lunchGestures'].forEach(function(name){
  actionSheets[name]=new Image();actionSheets[name].src='assets/sprites/'+name+'.png';
});
var walkStart=.2,walkRise=.48,walkLeg=1.38,walkTurn=.52;
var seatedHeadTops=[18,16,17,20,18,19,20,18,16,18];
var walkEnd=walkStart+2*(walkRise+walkLeg)+walkTurn;
var animationActions=[
  ['descanso','Afloja el cuello',3,'restA',0,false],
  ['descanso','Se tapa la boca al bostezar',0,'restA',1,false],
  ['descanso','Se reclina',5,'restA',2,false],
  ['descanso','Toma agua',6,'restA',3,false],
  ['descanso','Mira hacia la ventana',4,'restB',0,false],
  ['descanso','Afloja las muñecas',7,'restB',1,true],
  ['descanso','Limpia sus anteojos',3,'restB',2,false],
  ['descanso','Acomoda su silla',5,'restB',3,false],
  ['almuerzo','Se sirve agua',2,'lunch',0,true],
  ['almuerzo','Pasa la panera',7,'lunch',1,true],
  ['trabajo','Da vuelta una página',6,'study',0,true],
  ['trabajo','Subraya',0,'workA',0,true],
  ['trabajo','Borra y corrige',1,'workA',1,true],
  ['trabajo','Busca un apunte',2,'workA',2,true],
  ['trabajo','Compara el libro con la notebook',4,'workA',3,false],
  ['trabajo','Pega un señalador',5,'workB',0,true],
  ['trabajo','Usa la calculadora',7,'workB',1,true],
  ['trabajo','Se acomoda los anteojos',3,'workB',2,false],
  ['trabajo','Señala un renglón',2,'workB',3,false],
  ['trabajo','Pasa una hoja',0,'workB',4,true]
].map(function(row){return {mode:row[0],title:row[1],actor:row[2],sheet:row[3],row:row[4],keepHead:row[5]};});
var compatiblePerformers={
  'descanso:restA:0':[0,1,3,5,7],'descanso:restA:1':[0,1,2,3,5,7],
  'descanso:restA:2':[0,2,3,5,7],'descanso:restA:3':[0,1,2,6,7],
  'descanso:restB:0':[4,6],'descanso:restB:1':[0,1,2,3,5,7],
  'descanso:restB:2':[0,1,3,5,7],'descanso:restB:3':[0,2,3,5,7],
  'trabajo:workA:0':[0,1,2,3,5,7],'trabajo:workA:1':[0,1,2,3,5,7],
  'trabajo:workA:2':[0,1,2,3,5,7],'trabajo:workA:3':[4,6],
  'trabajo:workB:0':[0,1,2,3,5,7],'trabajo:workB:1':[0,1,2,3,5,7],
  'trabajo:workB:2':[0,1,2,3,5,7],'trabajo:workB:3':[0,1,2,3,5,7],
  'trabajo:workB:4':[0,1,2,3,5,7],'trabajo:study:0':[4,6],
  'almuerzo:lunch:0':[0,1,2,3,5,7],'almuerzo:lunch:1':[0,1,2,3,5,7]
};
animationActions.forEach(function(action){
  var compatible=compatiblePerformers[action.mode+':'+action.sheet+':'+action.row];
  action.performers=compatible||[action.actor];
});
// Cada integrante tiene sus propias poses de caminata y estiramiento.
labels.forEach(function(_,id){
  animationActions.push({mode:'descanso',title:'Camina detrás de la mesa',actor:id,
    sheet:'walk-'+id,row:0,performers:[id]});
  animationActions.push({mode:'descanso',title:'Estira los brazos',actor:id,sheet:'stretch',row:id,
    keepHead:true,performers:[id]});
});
var animationState;
function resetAnimation(){animationState={key:'',nextAt:0,nextWalkAt:0,active:null,used:[],lastActor:-1,
  actorTurns:{},walked:[],lastWalker:-1};}
resetAnimation();

function isWalkAction(action){return action&&action.sheet.indexOf('walk-')===0;}

function currentAction(mode,roster,elapsed,active){
  if(!active)return null;
  var key=mode+':'+(mode==='almuerzo'?'lunch':active.round)+':'+(mode==='almuerzo'?0:active.side);
  if(animationState.key!==key){
    animationState={key:key,nextAt:mode==='almuerzo'?2+Math.random()*2:3+Math.random()*3,
      nextWalkAt:20+Math.random()*10,active:null,used:[],lastActor:-1,
      actorTurns:{},walked:[],lastWalker:-1};
  }
  if(animationState.active&&(elapsed-animationState.active.start>=animationState.active.duration||
      roster.indexOf(animationState.active.action.actor)<0)){
    if(isWalkAction(animationState.active.action))animationState.nextWalkAt=elapsed+20+Math.random()*10;
    animationState.active=null;animationState.nextAt=elapsed+5+Math.random()*3;
  }
  if(!animationState.active&&elapsed>=animationState.nextAt){
    // Las pausas también pueden aparecer durante el foco para que haya más variedad.
    var eligible=animationActions.filter(function(action){
      var availableMode=action.mode===mode||(mode==='trabajo'&&action.mode==='descanso');
      return availableMode&&action.performers.some(function(actor){return roster.indexOf(actor)>=0;})&&
        !(isWalkAction(action)&&elapsed<animationState.nextWalkAt);
    });
    var available=eligible.filter(function(action){return animationState.used.indexOf(action)<0;});
    if(!available.length){animationState.used=[];available=eligible.slice();}
    var options=[];
    available.forEach(function(action){
      action.performers.forEach(function(actor){if(roster.indexOf(actor)>=0)options.push({action:action,actor:actor});});
    });
    var walks=options.filter(function(option){return isWalkAction(option.action);});
    if(elapsed>=animationState.nextWalkAt&&walks.length){
      var notWalked=walks.filter(function(option){return animationState.walked.indexOf(option.actor)<0;});
      if(!notWalked.length){animationState.walked=[];notWalked=walks;}
      var nextWalker=notWalked.filter(function(option){return option.actor!==animationState.lastWalker;});
      options=nextWalker.length?nextWalker:notWalked;
    }else options=options.filter(function(option){return !isWalkAction(option.action);});
    if(options.length){
      var leastTurns=Math.min.apply(null,options.map(function(option){return animationState.actorTurns[option.actor]||0;}));
      options=options.filter(function(option){return (animationState.actorTurns[option.actor]||0)===leastTurns;});
      var others=options.filter(function(option){return option.actor!==animationState.lastActor;});
      if(others.length)options=others;
    }
    if(options.length){
      var chosen=options[Math.floor(Math.random()*options.length)],action=chosen.action;
      animationState.used.push(action);animationState.lastActor=chosen.actor;
      animationState.actorTurns[chosen.actor]=(animationState.actorTurns[chosen.actor]||0)+1;
      if(isWalkAction(action)){
        animationState.walked.push(chosen.actor);animationState.lastWalker=chosen.actor;
      }
      animationState.active={action:Object.assign({},action,{actor:chosen.actor}),start:elapsed,
        duration:isWalkAction(action)?walkEnd:2.96};
    }else animationState.nextAt=elapsed+5+Math.random()*3;
  }
  return animationState.active;
}

function paintAction(ctx,entry,id,x,y,w,h,elapsed,area){
  var action=entry.action,age=elapsed-entry.start;
  if(action.sheet==='stretch'){
    var frame=age<.24?0:age<.5?1:age<2.05?2:age<2.45?1:0;
    paintStretch(ctx,id,frame,x,area,w/96);
    return true;
  }
  var image=action.sheet==='lunch'?actionSheets.lunchGestures:actionSheets[action.sheet];
  if(!image||!image.complete||!image.naturalWidth)return false;
  if(isWalkAction(action))return false;
  var frame;
  if(action.mode==='trabajo'&&action.sheet==='workB'&&action.row===1){
    frame=age<.6?0:age<.9?1:age<1.12?0:age<1.58?1:2;
  }else if(action.mode==='trabajo'&&[0,1,2,5,6,7].indexOf(id)>=0){
    frame=age<.42?0:age<1.10?1:2;
  }else frame=age<.40?0:age<.82?1:age<1.93?2:age<2.32?1:0;
  var row=action.row;
  actionContext.clearRect(0,0,96,96);
  actionContext.drawImage(image,frame*96,row*96,96,96,0,0,96,96);
  // Retirá la cabeza generada y poné la original completa para evitar cambios de identidad.
  actionContext.clearRect(0,0,96,56);
  var corners=[[18,24],[20,12],[31,4],[43,0],[59,2],[73,10],[80,23],
    [78,39],[69,53],[58,61],[39,61],[27,54],[20,42]];
  actionContext.save();actionContext.beginPath();
  corners.forEach(function(point,index){actionContext[index?'lineTo':'moveTo'](point[0],point[1]);});
  actionContext.closePath();actionContext.clip();
  actionContext.drawImage(action.mode==='almuerzo'?lunchAtlas:atlas,id*96,0,96,96,0,0,96,96);
  actionContext.restore();
  ctx.drawImage(actionCanvas,x,y,w,h);
  return true;
}

function paintWalker(ctx,entry,position,elapsed,area){
  var age=elapsed-entry.start;
  if(!walkAtlas.complete||!walkAtlas.naturalWidth||age<walkStart||age>=walkEnd)return false;

  var standingHeight=position.size*1.24,width=standingHeight*98/144;
  var startX=position.x+position.size/2;
  var leftRoom=startX-area.x-width/2,rightRoom=area.x+area.width-startX-width/2;
  var direction=rightRoom>=leftRoom?1:-1;
  var distance=Math.max(0,Math.min(position.size*.53,Math.max(leftRoom,rightRoom)-12));
  if(distance<8)return false;

  var time=age-walkStart,firstStep=walkRise,turnAt=firstStep+walkLeg;
  var returnAt=turnAt+walkTurn,sitAt=returnAt+walkLeg;
  var frame=8,shift=0,facing=1,rise=1,turnDepth=0;
  if(time<firstStep){
    rise=time/walkRise;
    if(rise>.78){frame=9;facing=direction;}
  }else if(time<turnAt){
    var outbound=(time-firstStep)/walkLeg;
    shift=distance*outbound;
    frame=Math.floor(outbound*8);
    facing=direction;
  }else if(time<returnAt){
    var turn=(time-turnAt)/walkTurn;
    shift=distance+Math.sin(Math.PI*turn)*Math.min(7,distance*.09);
    turnDepth=5*turn;
    // The body and head turn together through an authored three-quarter pose.
    facing=turn<.5?direction:-direction;
    if(turn<.12||turn>.88)frame=0;
    else if(turn<.38||turn>.62)frame=9;
    else facing=1;
  }else if(time<sitAt){
    var inbound=(time-returnAt)/walkLeg;
    shift=distance*(1-inbound);
    turnDepth=5*(1-inbound);
    frame=Math.floor(inbound*8);
    facing=-direction;
  }else{
    rise=1-(time-sitAt)/walkRise;
    if(rise>.78){frame=9;facing=-direction;}
  }

  var lift=rise*rise*(3-2*rise);
  var seatedHeight=position.size*144/96;
  var height=seatedHeight+(standingHeight-seatedHeight)*lift;
  width=height*98/144;
  var seatedHead=area.baseline-position.size*(1-seatedHeadTops[entry.action.actor]/96);
  var standingHead=area.baseline+12+turnDepth-standingHeight*(1-6/144);
  var feet=seatedHead+(standingHead-seatedHead)*lift+height*(1-6/144);
  var opacity=Math.min(1,rise*4);
  ctx.save();
  ctx.beginPath();ctx.rect(area.x,0,area.width,area.baseline-13);ctx.clip();
  ctx.globalAlpha*=opacity;
  ctx.translate(Math.round(startX+direction*shift),Math.round(feet));
  ctx.scale(facing,1);
  ctx.drawImage(walkAtlas,frame*98,entry.action.actor*144,98,144,-width/2,-height,width,height);
  ctx.restore();
  return opacity;
}

function paintPrayer(ctx,roster){
  if(!prayerAtlas.complete||!prayerAtlas.naturalWidth||!roster.length)return;
  var gap=3,spacing=(roster.length-1)*gap;
  var size=Math.min(132,Math.floor((1240-spacing)/roster.length));
  var total=roster.length*size+spacing;
  ctx.save();ctx.imageSmoothingEnabled=false;
  roster.forEach(function(id,index){
    var x=Math.round((1280-total)/2+index*(size+gap));
    ctx.drawImage(prayerAtlas,id*96,0,96,96,x,474,size,size);
  });
  ctx.restore();
}

function stretchFor(st,roster,area){
  if(!area.active||!area.side||!stretches.complete||!stretches.naturalWidth)return null;
  var time=st.elapsed-Math.min(7,st.duration*.24);
  if(time<0||st.duration-st.elapsed<.4)return null;
  var turn=Math.floor(time/25),within=time%25;
  if(within>=2.7)return null;
  var id=roster[(st.round+turn)%roster.length];
  var frame=within<.29?0:within<.58?1:within<1.86?2:within<2.32?1:0;
  return {id:id,frame:frame};
}

function paintStretch(ctx,id,frame,x,area,scale){
  var size=Math.round(poseSize*scale),top=area.baseline-size;
  ctx.drawImage(stretches,frame*poseSize,id*poseSize,poseSize,poseSize,
    Math.round(x-(poseSize-cell)*scale/2),top,size,size);
  if(stretchProps.complete&&stretchProps.naturalWidth){
    size=Math.round(cell*scale);
    ctx.drawImage(stretchProps,id*cell,0,cell,cell,x,area.baseline-size,size,size);
  }
}
function loadGuests(){
  if(!guestAtlas.getAttribute('src'))guestAtlas.src='assets/sprites/mesa-santos-v1.png';
}

function guestSeats(rounds,people){
  var seats=[];
  for(var round=0;round<rounds;round++){
    var last=seats[seats.length-1];
    var seat=Math.floor(Math.random()*(typeof last==='number'?people:people+1));
    if(typeof last==='number'&&seat>=last)seat++;
    seats.push(seat);
  }
  return seats;
}

function paintGuest(ctx,guest,area,x,scale){
  if(!guestAtlas.complete||!guestAtlas.naturalWidth)return;
  var index=guestIds.indexOf(guest.id);
  var size=Math.round(cell*scale);
  ctx.drawImage(guestAtlas,index*cell,area.side*cell,cell,cell,
    Math.round(x+(guestWidth-cell)*scale/2),area.baseline-size,size,size);
}
furniture.src='assets/sprites/mesa-presentes.png';
try {
  var saved=JSON.parse(localStorage.getItem(storageKey));
  if(Array.isArray(saved)){
    selected=saved.filter(function(id,index){
      return Number.isInteger(id)&&id>=0&&id<labels.length&&saved.indexOf(id)===index;
    });
  }
} catch(e){}

function paintTile(tile,id){
  if(!atlas.complete||!atlas.naturalWidth)return;
  var canvas=tile.querySelector('canvas'),ctx=canvas.getContext('2d');
  ctx.imageSmoothingEnabled=false;
  ctx.drawImage(atlas,id*cell,0,cell,cell,0,0,cell,cell);
}
labels.forEach(function(label,id){
  var tile=document.createElement('button'),portrait=document.createElement('canvas');
  tile.type='button';
  tile.setAttribute('aria-label',label);
  portrait.width=cell;
  portrait.height=cell;
  portrait.setAttribute('aria-hidden','true');
  tile.appendChild(portrait);
  var caption=document.createElement('span');
  caption.textContent=label;
  tile.appendChild(caption);
  var seat=document.createElement('small');
  seat.className='attendance-seat';
  seat.hidden=true;
  tile.appendChild(seat);
  tile.addEventListener('click',function(){
    var position=selected.indexOf(id);
    if(position<0)selected.push(id);
    else selected.splice(position,1);
    updateSelection();
    try{localStorage.setItem(storageKey,JSON.stringify(selected));}catch(e){}
  });
  options.appendChild(tile);
  tiles.push(tile);
});
atlas.onload=function(){tiles.forEach(paintTile);};
atlas.src='assets/sprites/presentes.png';

function updateSelection(notify){
  tiles.forEach(function(tile,id){
    var order=selected.indexOf(id),seat=tile.querySelector('.attendance-seat');
    tile.setAttribute('aria-pressed',String(order>=0));
    tile.setAttribute('aria-label',labels[id]+(order>=0?', lugar '+(order+1):''));
    seat.hidden=order<0;
    seat.textContent=order>=0?'Lugar '+(order+1):'';
  });
  open.textContent=selected.length?'Presentes · '+selected.length:'Presentes';
  if(notify!==false&&window.PomodoroAttendance&&typeof window.PomodoroAttendance.onChange==='function')window.PomodoroAttendance.onChange(selected.slice());
}
updateSelection();

function show(){
  returnToPlayer=!!document.getElementById('player')&&!document.getElementById('player').hidden;
  setup.hidden=true;
  panel.hidden=false;
  tiles[0].focus();
}
function hide(){
  panel.hidden=true;
  returnToPlayer=returnToPlayer&&!document.getElementById('player').hidden;
  setup.hidden=returnToPlayer;
  var restore=returnToPlayer?document.getElementById('editAttendance'):open;
  if(restore)restore.focus();
}
open.addEventListener('click',show);
close.addEventListener('click',hide);
document.addEventListener('keydown',function(e){
  if(panel.hidden)return;
  var key=e.keyCode;
  if([13,27,32,37,38,39,40,10009].indexOf(key)<0)return;
  e.preventDefault();
  e.stopImmediatePropagation();
  var active=document.activeElement,index=tiles.indexOf(active),next=index;
  if(key===27||key===10009){if(!e.repeat)hide();return;}
  if(key===13||key===32){if(!e.repeat&&active)active.click();return;}
  if(index<0){if(key===38)tiles[tiles.length-1].focus();return;}
  var col=index%4;
  if(key===37&&col>0)next--;
  if(key===39&&col<3&&index+1<tiles.length)next++;
  if(key===38&&index>=4)next-=4;
  if(key===40){
    if(index+4>=tiles.length){close.focus();return;}
    next+=4;
  }
  tiles[next].focus();
},true);

function sprite(ctx,sx,sy,sw,sh,x,y,w,h){
  ctx.drawImage(furniture,sx,sy,sw,sh,x,y,w,h);
}

function paintTable(ctx,left,top,width){
  if(furniture.complete&&furniture.naturalWidth){
    // Fixed ends preserve the perspective while the wooden middle adapts to the roster.
    var end=46,height=64,center=width-end*2;
    sprite(ctx,0,0,23,32,left,top,end,height);
    sprite(ctx,23,0,210,32,left+end,top,center,height);
    sprite(ctx,233,0,23,32,left+end+center,top,end,height);
  }else{
    ctx.fillStyle='#4b281a';
    ctx.fillRect(left,top,width,31);
  }
}

function paintLunchGuest(ctx,id,x,baseline,size,elapsed){
  var biteTime=(elapsed+id*.83)%(4.9+(id%3)*.63);
  var frame=biteTime<.18||biteTime>=.70&&biteTime<.88?1:biteTime<.70?2:0;
  ctx.drawImage(lunchAtlas,id*cell,frame*cell,cell,cell,x,baseline-size,size,size);
}

function paint(ctx,roster,st,area,guest){
  var sheet=area&&area.lunch?lunchAtlas:atlas;
  if(!roster.length||!sheet.complete||!sheet.naturalWidth)return false;
  var split=!!area&&!area.lunch;
  area=area||{x:0,width:1280,baseline:466,side:st.side,active:true};
  var maxWidth=area.width-(split?76:84),tableMargin=split?21:22;
  var maxScale=split?(roster.length===1?3:2):(roster.length<=5?3:2);
  var logicalWidth=roster.reduce(function(width,id){
    var bounds=bodyBounds[id];
    return width+bounds[1]-bounds[0]+(id===mateOwner&&!area.lunch?thermosSpace:0);
  },seatGap*(roster.length-1));
  if(guest)logicalWidth+=seatGap+guestWidth;
  var scale=Math.min(maxScale,(maxWidth-2*tableMargin)/logicalWidth);
  var size=Math.round(cell*scale),sceneWidth=logicalWidth*scale;
  var first=area.x+(area.width-sceneWidth)/2;
  var tableLeft=Math.round(first-tableMargin),tableWidth=Math.round(sceneWidth+2*tableMargin);
  var tabletop=area.baseline-13;
  var mode=area.lunch?'almuerzo':(st.side?'descanso':'trabajo');
  var activeAction=area.walkPreview!==undefined?
    {action:{actor:area.walkPreview,sheet:'walk-'+area.walkPreview},start:0}:
    currentAction(mode,roster,st.elapsed,area.active?st:null);
  var seats=roster.slice();
  if(guest)seats.splice(guest.seat,0,null);
  var walkPositions={},layoutLeft=first;
  seats.forEach(function(id){
    if(id===null){layoutLeft+=(guestWidth+seatGap)*scale;return;}
    var bounds=bodyBounds[id],bodyLeft=layoutLeft;
    if(id===mateOwner&&!area.lunch)bodyLeft+=thermosSpace*scale;
    walkPositions[id]={x:Math.round(bodyLeft-bounds[0]*scale),size:size};
    layoutLeft=bodyLeft+(bounds[1]-bounds[0]+seatGap)*scale;
  });
  var stationLeft=first,stretch=area.lunch||activeAction?null:stretchFor(st,roster,area);
  ctx.save();
  ctx.globalAlpha=area.active?1:.57;
  ctx.imageSmoothingEnabled=false;
  var walking=activeAction&&isWalkAction(activeAction.action)?activeAction:null;
  var walkerPosition=walking&&walkPositions[walking.action.actor];
  var walkerVisible=walkerPosition&&paintWalker(ctx,walking,walkerPosition,st.elapsed,area);
  paintTable(ctx,tableLeft,tabletop,tableWidth);
  seats.forEach(function(id){
    if(id===null){
      paintGuest(ctx,guest,area,stationLeft,scale);
      stationLeft+=(guestWidth+seatGap)*scale;
      return;
    }
    var bounds=bodyBounds[id],bodyLeft=stationLeft;
    if(id===mateOwner&&!area.lunch){
      if(furniture.complete&&furniture.naturalWidth){
        var thermosHeight=Math.round(28*scale);
        sprite(ctx,0,32,24,34,Math.round(stationLeft),area.baseline-1-thermosHeight,
          Math.round(thermosSpace*scale),thermosHeight);
      }
      bodyLeft+=thermosSpace*scale;
    }
    var x=Math.round(bodyLeft-bounds[0]*scale);
    if(walkerVisible&&walking.action.actor===id){
      if(walkerVisible<1){
        ctx.save();ctx.globalAlpha*=1-walkerVisible;
        ctx.drawImage(atlas,id*cell,0,cell,cell,x,area.baseline-size,size,size);
        ctx.restore();
      }
      stationLeft=bodyLeft+(bounds[1]-bounds[0]+seatGap)*scale;
      return;
    }
    if(activeAction&&activeAction.action.actor===id&&
       paintAction(ctx,activeAction,id,x,area.baseline-size,size,size,st.elapsed,area)){
      stationLeft=bodyLeft+(bounds[1]-bounds[0]+seatGap)*scale;
      return;
    }
    if(area.lunch)paintLunchGuest(ctx,id,x,area.baseline,size,st.elapsed);
    else if(stretch&&id===stretch.id)paintStretch(ctx,id,stretch.frame,x,area,scale);
    else{
      var phase=(st.elapsed+id*.77)%(6.6+(id%3)*.33);
      var writing=area.active&&area.side===0&&id!==mateOwner&&(phase>=1.15&&phase<1.7||phase>=3.4&&phase<3.65);
      ctx.drawImage(atlas,id*cell,writing?cell:0,cell,cell,x,area.baseline-size,size,size);
    }
    stationLeft=bodyLeft+(bounds[1]-bounds[0]+seatGap)*scale;
  });
  ctx.restore();
  return true;
}

window.PomodoroAttendance={
  labels:labels.slice(),
  selection:function(){return selected.slice();},
  syncSelection:function(roster){selected=roster.slice();updateSelection(false);},
  resetAnimation:resetAnimation,
  guests:guestIds.slice(),
  guestSeats:guestSeats,
  loadGuests:loadGuests,
  onChange:null,
  paint:paint,
  paintPrayer:paintPrayer
};
})();
