# Música del descanso · prueba local

El prototipo sirve el Pomodoro del Samsung en una ruta separada y agrega el panel de música al descanso. La instalación del Samsung se prepara aparte.

## Demo y pruebas

- Instalá dependencias con `npm ci`.
- Ejecutá `POMODORO_DEMO=1 npm start` y abrí `http://localhost:8796/tv`. El modo demo simula el catálogo y el reproductor. Con el servidor activo, ejecutá `python3 browser_test.py` para probar con Chromium y dos navegadores de celular.
- Ejecutá `npm test` para comprobar la API, los permisos de cada dispositivo, la cola y el cambio de fase.
- Para la búsqueda real, configurá `YOUTUBE_DATA_API_KEY` en el entorno del servidor y ejecutá `npm start`. La búsqueda va a YouTube al confirmar, con caché de dos minutos. Probá con una lista y videos que admitan embedding.

## Antes de instalar

Serví este proyecto en un proceso Node disponible por HTTPS. Configurá `HOST=0.0.0.0`, `PUBLIC_ORIGIN=https://tu-dominio` y la clave de YouTube. El QR apunta a ese origen. Las sesiones y las colas son temporales y se guardan en memoria del servidor. Un reinicio del servicio requiere volver a vincular.

Generá una carpeta independiente para Tizen con `node prepare-tv.mjs https://tu-dominio /tmp/pomodoro-musica-tv`. El comando copia y adapta el código, y no empaqueta ni instala. Antes de cualquier actualización, verificá QR desde un teléfono real, reproducción real en Samsung, botón del control y regreso al foco. Si Tizen bloquea el autoplay, el reproductor muestra **Reproducir**.
