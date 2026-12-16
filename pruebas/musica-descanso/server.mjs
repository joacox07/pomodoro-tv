import { createServer } from 'node:http';
import { readFile } from 'node:fs/promises';
import { randomBytes } from 'node:crypto';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { resolve, extname, sep } from 'node:path';
import QR from 'qrcode';
import {patchHtml,patchApp} from './tv-patch.mjs';

const here = fileURLToPath(new URL('.', import.meta.url));
const tvRoot = resolve(here, '../../samsung-tv');
const token = () => randomBytes(24).toString('base64url');
const types = {'.html':'text/html; charset=utf-8','.js':'application/javascript; charset=utf-8','.css':'text/css; charset=utf-8','.png':'image/png','.mp3':'audio/mpeg','.wav':'audio/wav','.ttf':'font/ttf'};
const routes = new Map([['/phone','phone.html'],['/bridge','bridge.html'],['/music-tv.js','music-tv.js'],['/music.css','music.css']]);

class HttpError extends Error {
  constructor(status, message) { super(message); this.status = status; }
}
async function body(req) {
  let content = '';
  for await (const part of req) {
    content += part;
    if (content.length > 4096) throw new HttpError(413, 'Pedido demasiado grande.');
  }
  try {
    const data = JSON.parse(content || '{}');
    if (!data || typeof data !== 'object' || Array.isArray(data)) throw Error();
    return data;
  } catch { throw new HttpError(400, 'Pedido inválido.'); }
}

export function createApp({key = '', origin, boot = "", demo = false, fetchImpl = fetch} = {}) {
  const rooms = new Map(), cache = new Map();
  const maxAge = 12 * 60 * 60 * 1000;
  return createServer(async (req, res) => {
    res.setHeader('Referrer-Policy', 'strict-origin-when-cross-origin');
    res.setHeader('X-Content-Type-Options','nosniff');
    res.setHeader('Cache-Control', 'no-store');
    const base = origin || `http://localhost:${req.socket.localPort}`;
    const url = new URL(req.url, base);
    const path = url.pathname;
    const send = (status, data) => {
      res.writeHead(status, {'Content-Type':'application/json; charset=utf-8'});
      res.end(JSON.stringify(data));
    };
    const snapshot = room => ({
      rest:room.rest, play:room.play, current:room.current, queue:room.queue,
      revision:room.revision, selection:room.selection, seek:room.seek
    });
    const auth = role => {
      const value = req.headers.authorization?.replace(/^Bearer /,'');
      if (!value) throw new HttpError(401, 'Escaneá el QR de Pomodoro.');
      for (const [id, room] of rooms) {
        if (room.expiry <= Date.now()) { rooms.delete(id); continue; }
        if (role !== 'phone' && room.tv === value) return room;
        if (role !== 'tv' && room.phones.has(value)) return room;
      }
      throw new HttpError(401, 'La sesión terminó. Escaneá el QR nuevo.');
    };
    try {
      if (req.method === 'POST' && path === '/api/room') {
        if (boot && (await body(req)).boot !== boot) throw new HttpError(401,'Abrí la música desde la tele.');
        for (const [id, room] of rooms) if (room.expiry <= Date.now()) rooms.delete(id);
        if (rooms.size >= 128) throw new HttpError(503, 'El servicio está ocupado.');
        const id=token(), join=token(), tv=token();
        const phoneUrl = `${base}/phone#${id}.${join}`;
        rooms.set(id,{id,join,tv,phones:new Set(),expiry:Date.now()+maxAge,rest:false,
          play:false,current:null,queue:[],revision:0,selection:0,seek:0,found:new Map(),budget:0,phase:0});
        return send(201,{tv,phoneUrl,qr:await QR.toDataURL(phoneUrl,{margin:2,width:288})});
      }
      if (req.method === 'POST' && path === '/api/join') {
        const {id,join}=await body(req),room=rooms.get(id);
        if (!room || room.join !== join || room.expiry <= Date.now()) throw new HttpError(401,'Escaneá el QR nuevo.');
        if (room.phones.size>=32) throw new HttpError(429,'Hay demasiados celus vinculados.');
        const phone=token();room.phones.add(phone);
        return send(200,{token:phone,state:snapshot(room)});
      }
      if (req.method === 'GET' && path === '/api/state') return send(200,snapshot(auth()));
      if (req.method === 'POST' && path === '/api/phase') {
        const room=auth('tv'), {rest,sequence}=await body(req);
        if (!Number.isSafeInteger(sequence) || typeof rest !== 'boolean') throw new HttpError(400,'Fase inválida.');
        if (sequence>room.phase) {
          room.phase=sequence; room.rest=rest;
          if (!rest) room.play=false;
          room.revision++;
        }
        return send(200,snapshot(room));
      }
      if (req.method === 'POST' && path === '/api/end') {
        const room=auth('tv');rooms.delete(room.id);return send(200,{ok:true});
      }
      if (req.method === 'GET' && path === '/api/search') {
        const room=auth('phone'),query=(url.searchParams.get('q')||'').trim().replace(/\s+/g,' ');
        if (query.length<2||query.length>100) throw new HttpError(400,'Escribí entre 2 y 100 caracteres.');
        if (!room.rest) throw new HttpError(409,'Esperá al descanso para buscar música.');
        const lookup=query.toLocaleLowerCase('es-AR');
        let value=cache.get(lookup);
        if (!value || value.until < Date.now()) {
          if (!key&&!demo) throw new HttpError(503,'El buscador de YouTube todavía necesita una clave.');
          if (++room.budget>30) throw new HttpError(429,'Llegaste al límite de búsquedas de esta sesión.');
          const endpoint=new URL('https://www.googleapis.com/youtube/v3/search');
          endpoint.search=new URLSearchParams({key,part:'snippet',q:query,type:'video',videoCategoryId:'10',
            videoEmbeddable:'true',maxResults:'8',regionCode:'AR',relevanceLanguage:'es'}).toString();
          let results;
          if (demo) results=[{id:'M7lc1UVf-VE',title:'Tema de prueba · '+query,channel:'Simulación',thumbnail:''},
            {id:'dQw4w9WgXcQ',title:'Otro tema · '+query,channel:'Simulación',thumbnail:''}];
          else {
            let reply;
            try { reply=await fetchImpl(endpoint,{signal:AbortSignal.timeout(6500)}); }
            catch { throw new HttpError(502,'YouTube no respondió. Probá de nuevo.'); }
            if (!reply.ok) throw new HttpError([403,429].includes(reply.status)?429:502,
              'YouTube no pudo completar la búsqueda.');
            const response=await reply.json();
            results=(response.items||[]).filter(item=>/^[\w-]{11}$/.test(item.id?.videoId||'')).map(item=>({
              id:item.id.videoId,title:item.snippet.title,channel:item.snippet.channelTitle,
              thumbnail:item.snippet.thumbnails?.medium?.url||''
            }));
          }
          value={results,until:Date.now()+120000};
          if(cache.size>=128) cache.delete(cache.keys().next().value);
          cache.set(lookup,value);
        }
        for (const song of value.results) room.found.set(song.id,song);
        return send(200,value.results);
      }
      if (req.method === 'POST' && path === '/api/action') {
        const {kind,id,selection,seconds}=await body(req), room=auth(kind==='ended'?'tv':undefined);
        if (!room.rest) throw new HttpError(409,'La música está disponible durante el descanso.');
        const song=room.found.get(id);
        if (kind==='now' || kind==='add') {
          if (!song) throw new HttpError(400,'Elegí una canción del buscador.');
          if (kind==='now' || !room.current) {
            room.current=song;room.play=kind==='now';room.selection++;room.seek=0;
          } else {
            if (room.queue.length>=40) throw new HttpError(409,'La cola ya tiene 40 canciones.');
            room.queue.push(song);
          }
        } else if (kind==='continue') {
          if (!room.current) throw new HttpError(409,'Elegí una canción primero.');
          room.play=true;
        } else if (kind==='pause') room.play=false;
        else if (kind==='seek') {
          if (!room.current||selection!==room.selection) throw new HttpError(409,'La canción cambió.');
          if (seconds!==-10&&seconds!==10) throw new HttpError(400,'Salto inválido.');
          room.seek+=seconds;
        } else if (kind==='next'||kind==='ended') {
          if (kind==='ended' && id!==room.current?.id) return send(200,snapshot(room));
          room.current=room.queue.shift()||null;
          room.play=Boolean(room.current);room.selection++;room.seek=0;
        } else throw new HttpError(400,'Acción desconocida.');
        room.revision++;
        return send(200,snapshot(room));
      }
      if (req.method !== 'GET') throw new HttpError(405,'Método inválido.');
      const mapped=routes.get(path);
      if (boot&&!mapped) throw new HttpError(404,'No encontrado.');
      let file;
      if (mapped) file=resolve(here,mapped);
      else {
        const local=path==='/'||path==='/tv'?'index.html':decodeURIComponent(path.slice(1));
        file=resolve(tvRoot,local);
        if (!file.startsWith(tvRoot+sep) || !/^(index\.html|[\w-]+\.(js|css)|assets\/.*)$/.test(local))
          throw new HttpError(404,'No encontrado.');
      }
      const ext=extname(file);
      let source;
      try { source=await readFile(file,ext==='.html'||ext==='.js'?'utf8':undefined); }
      catch { throw new HttpError(404,'No encontrado.'); }
      if (!mapped && file.endsWith('/index.html')) source=patchHtml(source)
        .replace('<script src="remotelog.js"></script>','')
        .replace('<script src="$WEBAPIS/webapis/webapis.js"></script>','');
      if (!mapped && file===resolve(tvRoot,'app.js')) source=patchApp(source);
      if (file===resolve(here,'bridge.html')) source=source.replace('__DEMO__',demo?'true':'false');
      res.writeHead(200,{'Content-Type':types[ext]||'application/octet-stream'});
      res.end(source);
    } catch (err) {
      send(err.status||500,{error:err.status?err.message:'Se produjo un error. Probá de nuevo.'});
    }
  });
}

if (import.meta.url===pathToFileURL(process.argv[1]||'').href) {
  const host=process.env.HOST||'127.0.0.1',port=Number(process.env.PORT||8796);
  const origin=process.env.PUBLIC_ORIGIN;
  if (!['127.0.0.1','::1','localhost'].includes(host) && !origin?.startsWith('https://')) {
    throw new Error('Configurá PUBLIC_ORIGIN con HTTPS para servir fuera de localhost.');
  }
  createApp({key:process.env.YOUTUBE_DATA_API_KEY,origin,boot:process.env.ROOM_CREATE_TOKEN,demo:process.env.POMODORO_DEMO==='1'})
    .listen(port,host,()=>console.log(`Pomodoro en ${origin||'http://localhost:'+port}/tv`));
}
