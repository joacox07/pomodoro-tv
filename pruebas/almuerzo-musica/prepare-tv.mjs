import { cp, mkdir, readFile, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { patchHtml } from './tv-patch.mjs';
import { parseLanOrigin } from './lan-origin.mjs';

const args=process.argv.slice(2);
const lan=args[0]==='--lan';
if(lan)args.shift();
if(args.length!==2)throw Error('Uso: node prepare-tv.mjs [--lan] ORIGEN DESTINO');
const url=lan?parseLanOrigin(args[0]):new URL(args[0]);
if(!lan&&(url.protocol!=='https:'||url.href!==url.origin+'/'))throw Error('El origen debe ser HTTPS y sin ruta.');
const boot=process.env.ROOM_CREATE_TOKEN||'';
if(lan&&!boot)throw Error('Configurá ROOM_CREATE_TOKEN para usar el servicio local.');
const here=fileURLToPath(new URL('.',import.meta.url));
const root=resolve(here,'../../samsung-tv');
const dest=resolve(args[1]);
const discovery=lan?[]:(process.env.POMODORO_MUSIC_DISCOVERY||'').split(',').filter(Boolean);
if(dest===root||dest.startsWith(root+'/'))throw Error('Usá una carpeta separada.');
const [html,music,css]=await Promise.all([
  readFile(resolve(root,'index.html'),'utf8'),
  readFile(resolve(here,'music-tv.js'),'utf8'),
  readFile(resolve(here,'music.css'),'utf8')
]);
await mkdir(dest,{recursive:false});
await cp(root,dest,{recursive:true,filter:path=>!['e2e','test.js'].includes(path.split('/').at(-1))});
await Promise.all([
  writeFile(resolve(dest,'index.html'),patchHtml(html)),
  writeFile(resolve(dest,'music-tv.js'),
    'window.POMODORO_MUSIC_ORIGIN='+JSON.stringify(url.origin)+';\n'+
    'window.POMODORO_MUSIC_BOOT='+JSON.stringify(boot)+';\n'+
    'window.POMODORO_MUSIC_DISCOVERY='+JSON.stringify(discovery)+';\n'+music),
  writeFile(resolve(dest,'music.css'),css)
]);
console.log(dest);
