(function(){
'use strict';

var storageKey='pomodoroStudyHistory';
var lunchStorageKey='pomodoroLunchHistory';
var prayerStorageKey='pomodoroPrayerHistory';
var pageSize=5;
var setup=document.getElementById('setup');
var history=document.getElementById('studyHistory');
var openButton=document.getElementById('openHistory');
var closeButton=document.getElementById('closeHistory');
var historyContent=document.getElementById('historyContent');
var historyTabs=Array.prototype.slice.call(history.querySelectorAll('[data-history-tab]'));
var historyPanels=Array.prototype.slice.call(history.querySelectorAll('[data-history-panel]'));
var activePanel,constructionReturn;
var sessions=document.getElementById('studySessions');
var prayerSessions=document.getElementById('prayerSessions');
var prayerSummary=document.getElementById('prayerSummary');
var lunchSessions=document.getElementById('lunchSessions');
var lunchSummary=document.getElementById('lunchSummary');
var dailySummary=document.getElementById('dailySummary'),dailyOptions=document.getElementById('dailyOptions'),downloadDaily=document.getElementById('downloadDaily');
var dailyQr=document.getElementById('dailyStoryQr'),dailyQrStatus=document.getElementById('dailyQrStatus');
var summary=document.getElementById('studySummary');
var reasonSummary=document.getElementById('studyReasonSummary');
var people=document.getElementById('studyPeople');
var personFilter=people.parentNode;
var labels=window.PomodoroAttendance.labels;
var selectedPerson=null,filterButtons=[];
var ratingGroup=document.getElementById('studyRatingGroup');
var notice=document.getElementById('studyStorageNotice');
var pages=document.getElementById('studyHistoryPages');
var previousButton=document.getElementById('studyPreviousPage');
var nextButton=document.getElementById('studyNextPage');
var pageStatus=document.getElementById('studyPageStatus');
var rating=document.getElementById('studyRating');
var ratingTitle=document.getElementById('studyRatingTitle');
var scoreStep=document.getElementById('studyScoreButtons');
var reasonStep=document.getElementById('studyReasonStep');
var reasonButtons=document.getElementById('studyReasonButtons');
var skipReason=document.getElementById('skipStudyReason');
var studyReasons=['Ruido','Mucha charla','Interrupciones','Distracciones','Me costó concentrarme','Cansancio','Sueño','Ansiedad','Dificultad del material','Falta de materiales','Silencio','Buena concentración','Buen ritmo','Buena música','Avancé más de lo esperado','Buena energía','Colaboración del grupo','Otro'];
var pageIndex=0,activeEntry=null,offeredRounds={},ratingRound=null,returnFocus=null,storageFailed=false;
var entries=load();
var lunchEntries=loadActivities(lunchStorageKey);
var prayerEntries=loadActivities(prayerStorageKey);

function isIntegerIn(value,min,max){
  return Number.isInteger(value)&&value>=min&&value<=max;
}

function normalize(raw){
  if(!raw||!isIntegerIn(raw.startedAt,1,8640000000000000)||
     !isIntegerIn(raw.focus,1,59999)||!isIntegerIn(raw.rest,1,59999)||
     !isIntegerIn(raw.rounds,1,18)||!isIntegerIn(raw.focusSeconds,0,Number.MAX_SAFE_INTEGER)||
     typeof raw.completed!=='boolean')return null;
  var attendees=Array.isArray(raw.attendees)?raw.attendees.filter(function(id,index){
    return isIntegerIn(id,0,labels.length-1)&&raw.attendees.indexOf(id)===index;
  }):[];
  var attendanceEvents=Array.isArray(raw.attendanceEvents)?raw.attendanceEvents.filter(function(event){
    return event&&isIntegerIn(event.at,0,Number.MAX_SAFE_INTEGER)&&isIntegerIn(event.id,0,labels.length-1)&&typeof event.present==='boolean';
  }).map(function(event){return {at:event.at,id:event.id,present:event.present};}):[];
  var initialAttendance=Array.isArray(raw.initialAttendance)?raw.initialAttendance.filter(function(id,index){
    return isIntegerIn(id,0,labels.length-1)&&raw.initialAttendance.indexOf(id)===index;
  }):attendees.slice();
  var ratings={},reasons={},ratingsAttendance={};
  for(var round=1;round<=raw.rounds;round++){
    var score=raw.ratings&&raw.ratings[round];
    if(isIntegerIn(score,1,5)){
      ratings[round]=score;
      var ratingPeople=raw.ratingsAttendance&&raw.ratingsAttendance[round];
      ratingsAttendance[round]=Array.isArray(ratingPeople)?ratingPeople.filter(function(id,index){return isIntegerIn(id,0,labels.length-1)&&ratingPeople.indexOf(id)===index;}):attendees.slice();
      var reason=raw.reasons&&raw.reasons[round];
      if(Array.isArray(reason))reasons[round]=reason.filter(function(item,index){return studyReasons.indexOf(item)>=0&&reason.indexOf(item)===index;});
      else if(studyReasons.indexOf(reason)>=0)reasons[round]=[reason];
    }
  }
  return {
    startedAt:raw.startedAt,
    focus:raw.focus,
    rest:raw.rest,
    rounds:raw.rounds,
    focusSeconds:raw.focusSeconds,
    elapsedSeconds:isIntegerIn(raw.elapsedSeconds,0,Number.MAX_SAFE_INTEGER)?raw.elapsedSeconds:raw.focusSeconds,
    phaseOffset:isIntegerIn(raw.phaseOffset,0,Number.MAX_SAFE_INTEGER)?raw.phaseOffset:0,
    extra:Array.isArray(raw.extra)?raw.extra.slice(0,raw.rounds).map(function(value){return isIntegerIn(value,0,7200)?value:0;}):[],
    completedRounds:isIntegerIn(raw.completedRounds,0,raw.rounds)?raw.completedRounds:null,
    focusBlocks:isIntegerIn(raw.focusBlocks,0,raw.rounds)?raw.focusBlocks:null,
    completed:raw.completed,
    inProgress:!raw.completed&&raw.inProgress===true,
    background:typeof raw.background==='string'?raw.background.slice(0,80):'',
    attendees:attendees,
    attendanceEvents:attendanceEvents,
    initialAttendance:initialAttendance,
    ratings:ratings,
    ratingsAttendance:ratingsAttendance,
    reasons:reasons
  };
}

function load(){
  try{
    var data=JSON.parse(localStorage.getItem(storageKey));
    return Array.isArray(data)?data.map(normalize).filter(Boolean):[];
  }catch(err){return [];}
}

function normalizeActivity(raw){
  if(!raw||!isIntegerIn(raw.startedAt,1,8640000000000000)||
     !isIntegerIn(raw.seconds,0,Number.MAX_SAFE_INTEGER))return null;
  var attendees=Array.isArray(raw.attendees)?raw.attendees.filter(function(id,index){
    return isIntegerIn(id,0,labels.length-1)&&raw.attendees.indexOf(id)===index;
  }):[];
  return {startedAt:raw.startedAt,seconds:raw.seconds,attendees:attendees,completed:raw.completed===true};
}

function loadActivities(key){
  try{
    var data=JSON.parse(localStorage.getItem(key));
    return Array.isArray(data)?data.map(normalizeActivity).filter(Boolean):[];
  }catch(err){return [];}
}

function saveActivities(key,items){
  try{
    localStorage.setItem(key,JSON.stringify(items.slice(0,200)));
    storageFailed=false;
  }catch(err){storageFailed=true;}
}

function save(){
  try{
    localStorage.setItem(storageKey,JSON.stringify(entries));
    storageFailed=false;
  }catch(err){storageFailed=true;}
}

function duration(seconds){
  var parts=[];
  var hours=Math.floor(seconds/3600),minutes=Math.floor(seconds/60)%60;
  if(hours)parts.push(hours+' h');
  if(minutes)parts.push(minutes+' min');
  if(seconds%60||!parts.length)parts.push(seconds%60+' s');
  return parts.join(' ');
}

function personBadge(id){
  var badge=document.createElement('span');
  badge.className='study-person';
  var avatar=document.createElement('span');
  avatar.className='study-person-avatar';
  avatar.style.backgroundSize=(100*labels.length)+'% 200%';
  avatar.style.backgroundPosition=(100*id/Math.max(1,labels.length-1))+'% 0';
  avatar.setAttribute('aria-hidden','true');
  badge.appendChild(avatar);
  var name=document.createElement('span');
  name.textContent=labels[id];
  badge.appendChild(name);
  return badge;
}
function addFilter(id){
  var button=document.createElement('button');
  button.type='button';
  button.setAttribute('data-study-person',id===null?'all':String(id));
  if(id===null)button.textContent='Todos';
  else{
    button.appendChild(personBadge(id));
  }
  button.onclick=function(){selectedPerson=id;pageIndex=0;render();};
  people.appendChild(button);
  filterButtons.push(button);
}
addFilter(null);
labels.forEach(function(label,id){addFilter(id);});

function fillRow(entry){
  var item=document.createElement('li');
  var head=document.createElement('div');
  head.className='study-entry-heading';
  var when=document.createElement('time');
  var started=new Date(entry.startedAt);
  when.dateTime=started.toISOString();
  when.textContent=started.toLocaleDateString('es-AR')+' · '+started.toLocaleTimeString('es-AR',{hour:'2-digit',minute:'2-digit'});
  var state=document.createElement('span');
  var label=entry.completed?'Completada':entry.inProgress?'Parcial':'Interrumpida';
  state.textContent=duration(entry.focusSeconds)+' de foco · '+label;
  head.appendChild(when);
  head.appendChild(state);
  item.appendChild(head);
  var detail=document.createElement('p');
  var rounds=entry.completedRounds===null?entry.rounds:entry.completedRounds+'/'+entry.rounds;
  detail.textContent=duration(entry.focus)+' de foco por ronda · '+duration(entry.rest)+' de descanso · '+rounds+' rondas'+(entry.background?' · '+entry.background:'');
  item.appendChild(detail);
  var roster=document.createElement('p');
  roster.className='study-entry-people';
  if(entry.attendees.length){
    roster.textContent='Presentes · ';
    entry.attendees.forEach(function(id){
      var stats=attendanceDuration(entry,id);
      var badge=personBadge(id),time=document.createElement('small');
      time.textContent=duration(stats.present)+' ('+duration(stats.focus)+' foco)';
      badge.appendChild(time);
      roster.appendChild(badge);
    });
  }else roster.textContent='Sin presentes registrados';
  item.appendChild(roster);
  var scores=Object.keys(entry.ratings);
  if(scores.length){
    var ratings=document.createElement('p');
    ratings.className='study-entry-ratings';
    ratings.textContent=scores.map(function(round){
      var reason=entry.reasons[round];
      var peopleForRating=entry.ratingsAttendance[round]||[];
      return 'Ronda '+round+' '+entry.ratings[round]+'/5'+(reason&&reason.length?' ('+reason.join(', ')+')':'')+(peopleForRating.length?' · '+peopleForRating.map(function(id){return labels[id];}).join(', '):'');
    }).join(' · ');
    item.appendChild(ratings);
  }
  return item;
}

function focusDurationBetween(start,end,entry){
  var cursor=0,total=0;
  for(var round=0;round<entry.rounds&&cursor<end;round++){
    var focusEnd=cursor+entry.focus;
    total+=Math.max(0,Math.min(end,focusEnd)-Math.max(start,cursor));
    cursor=focusEnd+entry.rest+(entry.extra[round]||0);
  }
  return total;
}
function attendanceDuration(entry,id){
  var events=entry.attendanceEvents.slice().sort(function(a,b){return a.at-b.at;}),present=entry.initialAttendance.indexOf(id)>=0,from=0,seconds=0,focus=0,end=entry.elapsedSeconds||entry.focusSeconds;
  events.forEach(function(event){if(event.id!==id)return;var at=Math.max(from,Math.min(end,event.at));if(present){seconds+=at-from;focus+=focusDurationBetween(from+entry.phaseOffset,at+entry.phaseOffset,entry);}from=at;present=event.present;});
  if(present){seconds+=end-from;focus+=focusDurationBetween(from+entry.phaseOffset,end+entry.phaseOffset,entry);}
  return {present:Math.round(seconds),focus:Math.round(focus)};
}

function render(){
  var totalFocus=0,totalPresent=0,totalScore=0,ratingsCount=0,totalBlocks=0,reasons={};
  var matching=selectedPerson===null?entries:entries.filter(function(entry){
    return entry.attendees.indexOf(selectedPerson)>=0;
  });
  filterButtons.forEach(function(button,index){
    button.setAttribute('aria-pressed',String(index===(selectedPerson===null?0:selectedPerson+1)));
  });
  matching.forEach(function(entry){
    if(selectedPerson===null)totalFocus+=entry.focusSeconds;
    else{
      var attendance=attendanceDuration(entry,selectedPerson);
      totalFocus+=attendance.focus;
      totalPresent+=attendance.present;
    }
    var blocks=entry.focusBlocks;
    if(blocks===null)blocks=entry.completedRounds;
    if(blocks===null)blocks=entry.completed?entry.rounds:0;
    totalBlocks+=blocks;
    Object.keys(entry.ratings).forEach(function(round){
      if(selectedPerson!==null&&(entry.ratingsAttendance[round]||entry.attendees).indexOf(selectedPerson)<0)return;
      totalScore+=entry.ratings[round];
      ratingsCount++;
    });
    Object.keys(entry.reasons).forEach(function(round){
      if(selectedPerson!==null&&(entry.ratingsAttendance[round]||entry.attendees).indexOf(selectedPerson)<0)return;
      var reasonList=Array.isArray(entry.reasons[round])?entry.reasons[round]:[entry.reasons[round]];
      reasonList.forEach(function(reason){reasons[reason]=(reasons[reason]||0)+1;});
    });
  });
  sessions.textContent='';
  renderActivities(lunchEntries,lunchSummary,lunchSessions,'almuerzo','almuerzos');
  renderActivities(prayerEntries,prayerSummary,prayerSessions,'rosario','rosarios');
  renderDaily();
  var lastPage=Math.max(0,Math.ceil(matching.length/pageSize)-1);
  pageIndex=Math.min(pageIndex,lastPage);
  matching.slice(pageIndex*pageSize,(pageIndex+1)*pageSize).forEach(function(entry){
    sessions.appendChild(fillRow(entry));
  });
  if(matching.length){
    var average=ratingsCount?' · '+(Math.round(totalScore/ratingsCount*10)/10).toString().replace('.',',')+'/5 promedio':'';
    var blocks=totalBlocks+(totalBlocks===1?' bloque de foco':' bloques de foco');
    summary.textContent=matching.length+(matching.length===1?' sesión':' sesiones')+' · '+duration(totalFocus)+' de foco · '+blocks+average;
  }else{
    summary.textContent=selectedPerson===null?'Todavía no hay sesiones guardadas.':'Todavía no hay sesiones con '+labels[selectedPerson]+'.';
  }
  if(selectedPerson!==null&&matching.length)summary.textContent+=' · Presente '+duration(totalPresent);
  var common=Object.keys(reasons).sort(function(a,b){return reasons[b]-reasons[a]||a.localeCompare(b);}).slice(0,3);
  reasonSummary.hidden=common.length===0;
  reasonSummary.textContent=common.length?'Motivos más frecuentes · '+common.map(function(reason){
    return reason+' ('+reasons[reason]+')';
  }).join(' · '):'';
  notice.hidden=!storageFailed;
  previousButton.disabled=pageIndex===0;
  nextButton.disabled=pageIndex===lastPage;
  pages.hidden=lastPage===0;
  pageStatus.textContent='Página '+(pageIndex+1)+' de '+(lastPage+1);
}

function renderDaily(){
  var today=new Date(),start=new Date(today.getFullYear(),today.getMonth(),today.getDate()).getTime();
  var todayStudy=entries.filter(function(e){return e.startedAt>=start;}),todayLunch=lunchEntries.filter(function(e){return e.startedAt>=start;}),todayPrayer=prayerEntries.filter(function(e){return e.startedAt>=start;});
  var focus=todayStudy.reduce(function(n,e){return n+e.focusSeconds;},0),blocks=todayStudy.reduce(function(n,e){return n+(e.focusBlocks===null?(e.completedRounds||0):e.focusBlocks);},0);
  var rosary=todayPrayer.reduce(function(n,e){return n+e.seconds;},0),lunch=todayLunch.reduce(function(n,e){return n+e.seconds;},0);
  var cathedral=window.PomodoroCathedral?window.PomodoroCathedral.progress().blocks:0;
  dailySummary.textContent='Foco '+duration(focus)+' · '+blocks+' bloques · Rosario '+duration(rosary)+' · Almuerzo '+duration(lunch)+' · Catedral '+cathedral+'/40';
  if(!dailyOptions.childElementCount){
    [['focus','Horas de foco',true],['blocks','Bloques completos',true],['rosary','Rosarios',true],['lunch','Almuerzos',true],['cathedral','Catedral',true],['rating','Calificación',false],['reasons','Motivos más frecuentes',false],['people','Presentes',false]].forEach(function(item){var label=document.createElement('label'),check=document.createElement('input');check.type='checkbox';check.value=item[0];check.checked=item[2];label.appendChild(check);label.appendChild(document.createTextNode(item[1]));dailyOptions.appendChild(label);});
  }
  downloadDaily.onclick=function(){
    var chosen=Array.prototype.slice.call(dailyOptions.querySelectorAll('input:checked')).map(function(input){return input.value;}),ctx=document.getElementById('dailyStory').getContext('2d'),canvas=document.getElementById('dailyStory');
    ctx.fillStyle='#101b30';ctx.fillRect(0,0,1080,1920);ctx.textAlign='center';ctx.fillStyle='#f6f2e8';ctx.font='bold 64px Arial';ctx.fillText('ESTUDIO DE HOY',540,220);ctx.font='32px Arial';ctx.fillText(today.toLocaleDateString('es-AR'),540,285);
    var scores=todayStudy.reduce(function(total,e){return total+Object.keys(e.ratings).reduce(function(n,k){return n+e.ratings[k];},0);},0),scoreCount=todayStudy.reduce(function(total,e){return total+Object.keys(e.ratings).length;},0);
    var peopleIds=[],counts={};
    todayStudy.concat(todayLunch,todayPrayer).forEach(function(entry){
      entry.attendees.forEach(function(id){if(peopleIds.indexOf(id)<0)peopleIds.push(id);});
    });
    todayStudy.forEach(function(entry){
      Object.keys(entry.reasons).forEach(function(round){
        entry.reasons[round].forEach(function(reason){counts[reason]=(counts[reason]||0)+1;});
      });
    });
    var reasons=Object.keys(counts).sort(function(a,b){return counts[b]-counts[a]||a.localeCompare(b);}).slice(0,3);
    var rows={
      focus:['Foco · '+duration(focus)],
      blocks:['Bloques completos · '+blocks],
      rosary:['Rosarios · '+todayPrayer.length+' · '+duration(rosary)],
      lunch:['Almuerzos · '+todayLunch.length+' · '+duration(lunch)],
      cathedral:['Catedral · '+cathedral+'/40'],
      rating:['Calificación · '+(scoreCount?(scores/scoreCount).toFixed(1)+'/5':'sin calificaciones')],
      reasons:reasons.length?['Motivos más frecuentes'].concat(reasons.map(function(reason){return reason+' · '+counts[reason];})):['Sin motivos registrados'],
      people:peopleIds.length?['Presentes',peopleIds.map(function(id){return labels[id];}).join(' · ')]:['Sin presentes registrados']
    };
    ctx.font='bold 38px Arial';
    var y=460;
    chosen.forEach(function(key){
      rows[key].forEach(function(line){ctx.fillText(line,540,y,900);y+=65;});
      y+=38;
    });
    var date=[today.getFullYear(),('0'+(today.getMonth()+1)).slice(-2),('0'+today.getDate()).slice(-2)].join('-');
    var a=document.createElement('a');a.download='pomodoro-'+date+'.png';a.href=canvas.toDataURL('image/png');a.click();
    shareDailyStory(canvas);
  };
}

function shareDailyStory(canvas){
  if(!dailyQr||!dailyQrStatus)return;
  dailyQr.hidden=true;dailyQrStatus.textContent='Preparando QR para descargar en el celular…';
  var data=canvas.toDataURL('image/png').split(',')[1],binary=atob(data),bytes=new Uint8Array(binary.length);
  for(var i=0;i<binary.length;i++)bytes[i]=binary.charCodeAt(i);
  fetch('http://192.168.0.223:8803/story',{method:'POST',headers:{'Content-Type':'image/png'},body:bytes,cache:'no-store'}).then(function(response){
    if(!response.ok)throw Error();
    return response.json();
  }).then(function(result){
    dailyQr.src=result.qr;
    dailyQr.hidden=false;
    dailyQrStatus.textContent='Escaneá el QR desde el celular conectado a esta misma Wi‑Fi para descargar la imagen.';
    if(document.activeElement===downloadDaily)dailyQr.scrollIntoView({block:'nearest'});
  }).catch(function(){
    dailyQrStatus.textContent='No se pudo conectar con el servicio local. La historia igual quedó descargada en el tele.';
  });
}

function renderActivities(entriesForType,summaryElement,listElement,singular,plural){
  var matchingActivities=selectedPerson===null?entriesForType:entriesForType.filter(function(entry){
    return entry.attendees.indexOf(selectedPerson)>=0;
  });
  var seconds=matchingActivities.reduce(function(total,entry){return total+entry.seconds;},0);
  summaryElement.textContent=matchingActivities.length?
    matchingActivities.length+' '+(matchingActivities.length===1?singular:plural)+' · '+duration(seconds)+' en total · '+duration(Math.round(seconds/matchingActivities.length))+' promedio':
    selectedPerson===null?'Todavía no hay registros.':'Este personaje todavía no tiene registros.';
  listElement.textContent='';
  matchingActivities.slice(0,5).forEach(function(entry){
    var item=document.createElement('li'),started=new Date(entry.startedAt),when=document.createElement('time');
    when.dateTime=started.toISOString();
    when.textContent=started.toLocaleDateString('es-AR')+' · '+started.toLocaleTimeString('es-AR',{hour:'2-digit',minute:'2-digit'});
    item.appendChild(when);
    var time=document.createElement('span');
    time.textContent=' · '+duration(entry.seconds)+(entry.completed?' · Completo':' · Interrumpido');
    item.appendChild(time);
    var roster=document.createElement('p');roster.className='study-entry-people';
    if(entry.attendees.length){
      roster.textContent='Presentes · ';
      entry.attendees.forEach(function(id){roster.appendChild(personBadge(id));});
    }else roster.textContent='Sin presentes registrados';
    item.appendChild(roster);listElement.appendChild(item);
  });
}

function showHistoryPanel(name){
  if(activePanel&&activePanel.id==='constructionView')window.PomodoroCathedral.stopReplay();
  historyPanels.forEach(function(panel){
    panel.hidden=panel.getAttribute('data-history-panel')!==name;
    if(!panel.hidden)activePanel=panel;
  });
  if(name==='study'||name==='activities')activePanel.insertBefore(personFilter,activePanel.firstChild);
  historyTabs.forEach(function(tab){
    if(tab.getAttribute('data-history-tab')===(name==='construction'?'cathedral':name))tab.setAttribute('aria-current','page');
    else tab.removeAttribute('aria-current');
  });
  historyContent.scrollTop=0;
}

function openHistory(){
  pageIndex=0;
  render();
  setup.hidden=true;
  history.hidden=false;
  document.body.classList.add('history-open');
  showHistoryPanel('study');
  closeButton.focus();
}

function closeHistory(){
  if(activePanel&&activePanel.id==='constructionView')window.PomodoroCathedral.stopReplay();
  history.hidden=true;
  document.body.classList.remove('history-open');
  setup.hidden=false;
  openButton.focus();
}

function openConstruction(type,button){
  constructionReturn=button;
  showHistoryPanel('construction');
  window.PomodoroCathedral.replay(type);
  document.getElementById('constructionAction').focus();
}

function closeConstruction(){
  showHistoryPanel('cathedral');
  constructionReturn.focus();
}

function turnPage(offset){
  pageIndex+=offset;
  render();
  if(offset<0&&previousButton.disabled)nextButton.focus();
  if(offset>0&&nextButton.disabled)previousButton.focus();
}

function historyRows(){
  var rows=[[closeButton].concat(historyTabs)];
  Array.prototype.forEach.call(activePanel.querySelectorAll('[data-history-grid]'),function(group){
    if(group.closest('[hidden]'))return;
    var controls=group.tagName==='BUTTON'?[group]:group.querySelectorAll('button,input');
    var row=[],top;
    Array.prototype.forEach.call(controls,function(control){
      if(control.disabled||control.closest('[hidden]'))return;
      var bounds=control.getBoundingClientRect();
      var center=(bounds.top+bounds.bottom)/2;
      if(row.length&&Math.abs(center-top)>bounds.height*.7){rows.push(row);row=[];}
      if(!row.length)top=center;
      row.push(control);
    });
    if(row.length)rows.push(row);
  });
  if(rows.length===1||historyContent.scrollHeight>historyContent.clientHeight+1)rows.push([historyContent]);
  return rows;
}

function moveHistoryFocus(key,shift){
  var rows=historyRows(),active=document.activeElement;
  if(key===9){
    var controls=[].concat.apply([],rows),index=controls.indexOf(active),step=shift?-1:1;
    controls[(index+step+controls.length)%controls.length].focus();
    return;
  }
  var rowIndex=rows.findIndex(function(row){return row.indexOf(active)>=0;});
  if(rowIndex<0){closeButton.focus();return;}
  var row=rows[rowIndex],column=row.indexOf(active);
  if(key===37||key===39){
    var next=column+(key===37?-1:1);
    if(row[next])row[next].focus();
    return;
  }
  if(active===historyContent){
    var previousScroll=historyContent.scrollTop;
    historyContent.scrollTop+=(key===38?-1:1)*historyContent.clientHeight*.65;
    if(historyContent.scrollTop!==previousScroll)return;
  }
  var nextRow=rows[rowIndex+(key===38?-1:1)];
  if(!nextRow)return;
  if(nextRow[0]===historyContent){historyContent.focus();return;}
  if(rowIndex===0||nextRow===rows[0]){
    var selected=history.querySelector('[aria-current="page"]');
    (nextRow===rows[0]?(selected||closeButton):nextRow[0]).focus();
    return;
  }
  var activeBounds=active.getBoundingClientRect();
  var x=(activeBounds.left+activeBounds.right)/2;
  nextRow.reduce(function(nearest,button){
    var bounds=button.getBoundingClientRect();
    var best=nearest.getBoundingClientRect();
    return Math.abs((bounds.left+bounds.right)/2-x)<Math.abs((best.left+best.right)/2-x)?button:nearest;
  }).focus();
}

function dismissRating(){
  if(rating.hidden)return;
  var focusWasInside=rating.contains(document.activeElement);
  rating.hidden=true;
  ratingRound=null;
  if(focusWasInside&&returnFocus&&!returnFocus.closest('[hidden]'))returnFocus.focus();
  returnFocus=null;
}

function beginSession(){
  dismissRating();
  activeEntry=null;
  offeredRounds={};
}

function offerRating(round,attendees){
  if(!activeEntry||!isIntegerIn(round,1,activeEntry.rounds)||offeredRounds[round]||activeEntry.ratings[round])return;
  dismissRating();
  offeredRounds[round]=true;
  ratingRound=round;
  returnFocus=document.activeElement;
  ratingTitle.textContent='¿Cómo te fue en este bloque?';
  var people=Array.isArray(attendees)?attendees.slice():activeEntry.attendees.slice();
  activeEntry.ratingsAttendance[round]=people;save();
  ratingGroup.hidden=people.length===0;
  ratingGroup.textContent=ratingGroup.hidden?'':'Presentes en este bloque · '+people.map(function(id){return labels[id];}).join(', ');
  scoreStep.hidden=false;
  reasonStep.hidden=true;
  rating.hidden=false;
  rating.querySelector('[data-score="3"]').focus();
}

function rate(score){
  if(ratingRound===null||!activeEntry||scoreStep.hidden||!isIntegerIn(score,1,5))return;
  activeEntry.ratings[ratingRound]=score;
  save();
  ratingTitle.textContent='¿Qué influyó en tu '+score+' de 5?';
  reasonButtons.textContent='';
  studyReasons.forEach(function(reason){
    var button=document.createElement('button');
    button.type='button';
    button.setAttribute('data-reason',reason);
    button.textContent=reason;
    button.setAttribute('aria-pressed','false');
    button.onclick=function(){
      var selected=activeEntry.reasons[ratingRound]||[],at=selected.indexOf(reason);
      if(at>=0)selected.splice(at,1);else selected.push(reason);
      activeEntry.reasons[ratingRound]=selected;
      button.setAttribute('aria-pressed',String(at<0));
      save();
    };
    reasonButtons.appendChild(button);
  });
  scoreStep.hidden=true;
  reasonStep.hidden=false;
  reasonButtons.firstChild.focus();
}

function record(raw){
  var entry=normalize(raw);
  if(!entry)return;
  var index=entries.findIndex(function(previous){return previous.startedAt===entry.startedAt;});
  if(index>=0){
    entry.ratings=entries[index].ratings;
    entry.ratingsAttendance=entries[index].ratingsAttendance||{};
    entry.reasons=entries[index].reasons;
    if(!Array.isArray(raw.attendees))entry.attendees=entries[index].attendees;
    entries[index]=entry;
  }else{
    entries.unshift(entry);
  }
  activeEntry=entry;
  save();
}

function recordActivity(type,raw){
  var entry=normalizeActivity(raw);
  if(!entry)return;
  var entriesForType=type==='lunch'?lunchEntries:prayerEntries;
  var key=type==='lunch'?lunchStorageKey:prayerStorageKey;
  var index=entriesForType.findIndex(function(previous){return previous.startedAt===entry.startedAt;});
  if(index>=0)entriesForType[index]=entry;
  else entriesForType.unshift(entry);
  entriesForType=entriesForType.slice(0,200);
  if(type==='lunch')lunchEntries=entriesForType;else prayerEntries=entriesForType;
  saveActivities(key,entriesForType);
  render();
}

function handleKeys(event){
  var inHistory=!history.hidden;
  if(!inHistory&&rating.hidden)return;
  var key=event.keyCode;
  if(key!==9&&key!==13&&key!==27&&key!==32&&key!==10009&&!(key>=37&&key<=40))return;
  event.preventDefault();
  event.stopImmediatePropagation();
  if(key===27||key===10009){
    if(!event.repeat){
      if(inHistory&&activePanel.id==='constructionView')closeConstruction();
      else (inHistory?closeHistory:dismissRating)();
    }
    return;
  }
  if(inHistory){
    if(key===13||key===32){
      var active=document.activeElement;
      if(!event.repeat&&active&&(active.tagName==='BUTTON'||active.tagName==='INPUT'))active.click();
    }else moveHistoryFocus(key,event.shiftKey);
    return;
  }
  var buttons=Array.prototype.slice.call((scoreStep.hidden?reasonStep:scoreStep).querySelectorAll('button'));
  var position=buttons.indexOf(document.activeElement);
  if(key===13||key===32){
    if(!event.repeat&&position>=0)buttons[position].click();
    return;
  }
  var step=key===37||key===38||(key===9&&event.shiftKey)?-1:1;
  if(position<0)position=step<0?buttons.length: -1;
  buttons[(position+step+buttons.length)%buttons.length].focus();
}

historyTabs.forEach(function(tab){
  tab.onclick=function(){showHistoryPanel(tab.getAttribute('data-history-tab'));tab.focus();};
});
document.getElementById('watchGothic').onclick=function(){openConstruction('gotica',this);};
document.getElementById('watchBasilica').onclick=function(){openConstruction('basilica',this);};
document.getElementById('constructionBack').onclick=closeConstruction;
openButton.onclick=openHistory;
closeButton.onclick=closeHistory;
previousButton.onclick=function(){turnPage(-1);};
nextButton.onclick=function(){turnPage(1);};
document.getElementById('skipStudyRating').onclick=dismissRating;
skipReason.onclick=dismissRating;
Array.prototype.forEach.call(rating.querySelectorAll('[data-score]'),function(button){
  button.onclick=function(){rate(Number(button.getAttribute('data-score')));};
});
document.addEventListener('keydown',handleKeys,true);
window.PomodoroHistory={record:record,recordLunch:function(raw){recordActivity('lunch',raw);},recordPrayer:function(raw){recordActivity('prayer',raw);},beginSession:beginSession,offerRating:offerRating,dismissRating:dismissRating};
})();
