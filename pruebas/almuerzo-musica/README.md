# Almuerzo y música compacta de Pomodoro

La vista previa combina el código de Samsung con el servicio de cola en modo de demostración. La música simulada permite verificar el tamaño del reproductor, la navegación y la cola sin una clave de YouTube.

- Desde esta carpeta, ejecutá `npm ci` y `POMODORO_DEMO=1 HOST=127.0.0.1 PORT=8798 npm start`.
- La vista previa está en `http://127.0.0.1:8798/tv`.
- `npm test` prueba la API. Con el servidor de demo activo, `python3 browser_test.py` prueba la tele y dos celulares simulados.
- Para una futura instalación, prepará el widget con `node prepare-tv.mjs ORIGEN_HTTPS DESTINO` y el `ROOM_CREATE_TOKEN` correspondiente al servicio HTTPS. Probá el QR con un celular y un tema real en el Samsung antes de dar la instalación por verificada.
- Para usar la cola en la misma Wi-Fi, configurá `POMODORO_MUSIC_LAN_ORIGIN` en el servicio `discovery.mjs` y prepará el widget con `node prepare-tv.mjs --lan "$POMODORO_MUSIC_LAN_ORIGIN" DESTINO`. Usá la misma IPv4 privada, puerto y `ROOM_CREATE_TOKEN` en ambos.
- El servicio de descubrimiento de la red local también genera el QR de la historia diaria. La imagen queda en memoria por una hora y se descarga directamente desde esa misma red; no se sube a internet.
