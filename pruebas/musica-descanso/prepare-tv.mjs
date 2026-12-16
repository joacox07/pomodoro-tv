import { cp, mkdir, readFile, writeFile } from 'node:fs/promises';
import { resolve } from 'node:path';
import { fileURLToPath } from 'node:url';
import { patchApp,patchHtml } from './tv-patch.mjs';

if(process.argv.length!==4)throw Error('Uso: node prepare-tv.mjs https://servicio.example /tmp/pomodoro-musica');
const url=new URL(process.argv[2]);
if(url.protocol!=='https:'||url.href!==url.origin+'/')throw Error('El origen debe ser HTTPS y sin ruta.');
const here=fileURLToPath(new URL('.',import.meta.url));
const root=resolve(here,'../../samsung-tv');
const dest=resolve(process.argv[3]);
if(dest===root||dest.startsWith(root+'/'))throw Error('Usá una carpeta separada.');
const [html,app,music,css]=await Promise.all([
  readFile(resolve(root,'index.html'),'utf8'),readFile(resolve(root,'app.js'),'utf8'),
  readFile(resolve(here,'music-tv.js'),'utf8'),readFile(resolve(here,'music.css'),'utf8')
]);
await mkdir(dest,{recursive:false});
await cp(root,dest,{recursive:true,filter:path=>!['e2e','test.js'].includes(path.split('/').at(-1))});
await Promise.all([
  writeFile(resolve(dest,'index.html'),patchHtml(html)),
  writeFile(resolve(dest,'app.js'),patchApp(app)),
  writeFile(resolve(dest,'music-tv.js'),'window.POMODORO_MUSIC_ORIGIN='+JSON.stringify(url.origin)+';\nwindow.POMODORO_MUSIC_BOOT='+JSON.stringify(process.env.ROOM_CREATE_TOKEN||'')+';\n'+music),
  writeFile(resolve(dest,'music.css'),css)
]);
console.log(dest);
