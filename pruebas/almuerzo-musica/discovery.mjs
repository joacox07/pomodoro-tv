import { spawn } from 'node:child_process';
import { createHmac } from 'node:crypto';
import { createServer } from 'node:http';
import { randomBytes } from 'node:crypto';
import QR from 'qrcode';
import { setTimeout as delay } from 'node:timers/promises';
import { parseLanOrigin } from './lan-origin.mjs';
import { createApp } from './server.mjs';

const { ROOM_CREATE_TOKEN: boot, PUBLIC_ORIGIN: initial, POMODORO_TUNNEL_BIN: tunnelBin,
  POMODORO_MUSIC_LAN_ORIGIN: local } = process.env;
if (!boot || (!local && !tunnelBin)) throw new Error('Falta configurar el servicio de música');
const lan = local ? parseLanOrigin(local) : null;
const relayPort = 8805;
const originPattern = /^https:\/\/[a-z0-9-]+\.trycloudflare\.com$/;
let origin;
const stories = new Map();

createServer(async (req, res) => {
  const path = new URL(req.url, 'http://localhost').pathname;
  res.setHeader('Access-Control-Allow-Origin', '*');
  res.setHeader('Access-Control-Allow-Methods', 'GET, POST, OPTIONS');
  res.setHeader('Access-Control-Allow-Headers', 'Content-Type');
  res.setHeader('Access-Control-Allow-Private-Network', 'true');
  res.setHeader('Cache-Control', 'no-store');
  if (req.method === 'OPTIONS') {
    res.writeHead(204).end();
    return;
  }
  if (req.method === 'POST' && path === '/story') {
    try {
      const parts = [];
      let size = 0;
      for await (const part of req) {
        size += part.length;
        if (size > 8 * 1024 * 1024) { res.writeHead(413).end(); return; }
        parts.push(part);
      }
      const image = Buffer.concat(parts);
      if (req.headers['content-type'] !== 'image/png' || image.length < 8 || image.subarray(0, 8).toString('hex') !== '89504e470d0a1a0a') {
        res.writeHead(400).end();
        return;
      }
      for (const [id, item] of stories) if (item.expires <= Date.now()) stories.delete(id);
      if (stories.size >= 30) stories.delete(stories.keys().next().value);
      const id = randomBytes(18).toString('base64url');
      stories.set(id, { image, expires: Date.now() + 60 * 60 * 1000 });
      const shareUrl = `http://${req.headers.host}/story/${id}`;
      const qr = await QR.toDataURL(shareUrl, { margin: 2, width: 256 });
      res.writeHead(201, { 'Content-Type': 'application/json; charset=utf-8' }).end(JSON.stringify({ qr }));
    } catch {
      if (!res.headersSent) res.writeHead(500).end();
    }
    return;
  }
  const storyMatch = path.match(/^\/story\/([A-Za-z0-9_-]{20,30})$/);
  if (req.method === 'GET' && storyMatch) {
    const item = stories.get(storyMatch[1]);
    if (!item || item.expires <= Date.now()) {
      stories.delete(storyMatch[1]);
      res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' }).end('La historia venció. Generá un QR nuevo desde el tele.');
      return;
    }
    res.writeHead(200, { 'Content-Type': 'image/png', 'Content-Disposition': 'attachment; filename="pomodoro-hoy.png"' }).end(item.image);
    return;
  }
  if (path !== '/music-origin' || !['GET'].includes(req.method)) {
    res.writeHead(404).end();
    return;
  }
  res.setHeader('Content-Type', 'application/json; charset=utf-8');
  if (!origin) {
    res.writeHead(503).end('{}');
    return;
  }
  const signature = createHmac('sha256', boot).update(origin).digest('hex');
  res.end(JSON.stringify({ origin, signature }));
}).listen(8803, '0.0.0.0');

async function reachable(candidate) {
  try {
    const res = await fetch(candidate + '/bridge', { signal: AbortSignal.timeout(5000) });
    return res.ok && (await res.text()).includes('playerVisible');
  } catch {
    return false;
  }
}

async function monitor(candidate) {
  let failures = 0;
  while (failures < 3) {
    if (await reachable(candidate)) {
      origin = candidate;
      failures = 0;
    } else failures++;
    if (failures < 3) await delay(15000);
  }
  origin = undefined;
}

function openTunnel() {
  const child = spawn(tunnelBin, ['tunnel', '--url', 'http://127.0.0.1:' + relayPort,
    '--no-autoupdate', '--protocol', 'http2'], { stdio: ['ignore', 'pipe', 'pipe'] });
  const address = new Promise((resolve, reject) => {
    const timeout = setTimeout(() => reject(new Error('El túnel no publicó un enlace')), 45000);
    const fail = error => { clearTimeout(timeout); reject(error); };
    child.once('error', fail);
    child.once('exit', () => fail(new Error('El túnel se cerró antes de publicar un enlace')));
    function output(bytes) {
      const match = bytes.toString().match(/https:\/\/[a-z0-9-]+\.trycloudflare\.com/);
      if (match && originPattern.test(match[0])) { clearTimeout(timeout); resolve(match[0]); }
    }
    child.stdout.on('data', output);
    child.stderr.on('data', output);
  });
  return { child, address };
}

if (lan) {
  createApp({ key: process.env.YOUTUBE_DATA_API_KEY, origin: lan.origin, boot })
    .listen(Number(lan.port), lan.hostname, () => console.log('Música en ' + lan.origin));
} else {
  if (initial && originPattern.test(initial)) await monitor(initial);
  while (true) {
    const tunnel = openTunnel();
    let backend;
    try {
      const next = await tunnel.address;
      backend = spawn(process.execPath, [new URL('./server.mjs', import.meta.url).pathname], {
        env: { ...process.env, HOST: '127.0.0.1', PORT: String(relayPort), PUBLIC_ORIGIN: next },
        stdio: 'inherit'
      });
      await monitor(next);
    } catch (error) {
      console.error(error.message);
    } finally {
      backend?.kill();
      tunnel.child.kill();
    }
    await delay(10000);
  }
}
