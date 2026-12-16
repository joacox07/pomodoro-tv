export function patchHtml(html) {
  const marker='<script src="app.js"></script>';
  if(!html.includes(marker))throw Error('No se encontró el punto de integración de Pomodoro.');
  return html.replace(marker,'<link rel="stylesheet" href="music.css"><script src="music-tv.js"></script>'+marker);
}
