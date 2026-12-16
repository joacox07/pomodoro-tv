(function(){
'use strict';
// Manda los logs de la app a la compu por wifi (la TV no deja leer logs por sdb). Falla en silencio.
var URL_='http://192.168.0.223:8799/log',queue=[],sending=false,t0=Date.now();
function stamp(){return ((Date.now()-t0)/1000).toFixed(2);}
function flush(){if(sending||!queue.length||typeof XMLHttpRequest==='undefined')return;sending=true;var body=queue.join('\n');queue=[];try{var x=new XMLHttpRequest();x.open('POST',URL_,true);x.setRequestHeader('Content-Type','text/plain');x.timeout=3000;x.onloadend=function(){sending=false;};x.send(body);}catch(e){sending=false;}}
function log(msg){queue.push(stamp()+' '+msg);if(queue.length>400)queue.shift();}
window.RLog=log;
setInterval(flush,1000);
window.addEventListener('error',function(e){log('ERROR '+e.message+' @'+(e.filename||'').split('/').pop()+':'+e.lineno);});
window.addEventListener('unhandledrejection',function(e){log('REJECT '+(e.reason&&e.reason.message||e.reason));});
['log','warn','error'].forEach(function(k){var o=console[k];console[k]=function(){try{log('console.'+k+' '+Array.prototype.slice.call(arguments).join(' '));}catch(e){}if(o)try{o.apply(console,arguments);}catch(e){}};});
var ua=navigator.userAgent;log('INICIO ua='+ua);
try{var a=document.createElement('audio');log('canPlayType wav='+a.canPlayType('audio/wav')+' mp3='+a.canPlayType('audio/mpeg'));}catch(e){log('canPlayType fallo '+e);}
log('AudioContext='+(!!(window.AudioContext||window.webkitAudioContext))+' webapis='+(typeof webapis!=='undefined')+' avplay='+(typeof webapis!=='undefined'&&!!webapis.avplay)+' tizen='+(typeof tizen!=='undefined'));
window.RLogMedia=function(el,tag){['loadstart','loadedmetadata','canplay','playing','pause','ended','error','stalled','suspend','waiting','abort','emptied'].forEach(function(ev){el.addEventListener(ev,function(){var extra=ev==='error'?(' code='+(el.error&&el.error.code)+' '+(el.error&&el.error.message||'')):'';log('['+tag+'] '+ev+extra+' t='+(el.currentTime||0).toFixed(1)+' vol='+el.volume+' muted='+el.muted+' rs='+el.readyState+' ns='+el.networkState);});});};
})();
