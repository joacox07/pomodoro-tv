# Pomodoro para Samsung Tizen — revisión 1.9.1

Esta versión se ejecuta directamente en el televisor con el control remoto. Incluye agua, lluvia y nieve dentro o fuera del círculo; aro, quema de píxeles y una barra recta de progreso, también dentro o fuera. La quema afecta únicamente el fondo, nunca al santo. El estudio y el descanso de cada ronda muestran el mismo santo; al comenzar otra ronda, los santos se cruzan con un fundido suave. Al final del foco suena un tic por segundo durante diez segundos y una melodía cuando empieza el descanso. La cuenta previa y los últimos diez segundos antes de volver al foco empiezan con tics, cambian a tres notas graves y suenan con una nota aguda al arrancar. El descanso final termina en silencio. Los recortes salen del [video de referencia](https://www.youtube.com/watch?v=CoEehyzlSFg). El efecto de píxeles se propaga de forma estable a celdas vecinas, sin parpadeo, y solo afecta el fondo. El ruido marrón se reproduce desde un búfer de audio con los extremos empalmados para que el bucle no tenga silencios ni cortes; la pausa del temporizador conserva su posición. Los controles se ocultan y aparecen al usar el mando.

Es una implementación independiente de la versión que exporta MP4: no genera videos, no tiene cuenta clásica, no incluye textos completos importados y sus animaciones son una adaptación, no cuadros idénticos al video. La versión anterior se instaló y abrió en un Samsung Q70F con Tizen 9.0. Esta revisión actualiza los avisos sonoros para que coincidan con el video de referencia. El manifiesto solicita Tizen 4.0 o posterior; verificar el modelo/año del televisor.

## Preparación e instalación en el televisor

1. Instalar Tizen Studio desde https://developer.samsung.com/smarttv/develop/tools/tizen-studio.html y, en Package Manager, instalar TV Extensions y Samsung Certificate Extension. Guía: https://developer.samsung.com/smarttv/develop/getting-started/setting-up-sdk/installing-tv-sdk.html
2. Conectar la PC y la TV a la misma red. En Ubuntu usar `ip -4 -brief address` y en Windows `ipconfig` para ver la IPv4 de la PC. En la TV anotar también su propia IP desde los ajustes de red.
3. En la TV abrir Smart Hub > Apps > Configuración de aplicaciones e ingresar `12345`. Activar Developer Mode, ingresar la IP **de la computadora**, aceptar y reiniciar la TV. Los nombres exactos pueden variar según modelo. Guía oficial: https://developer.samsung.com/smarttv/develop/getting-started/using-sdk/tv-device.html
4. En Tizen Studio abrir Tools > Device Manager > Remote Device Manager, agregar la IP **de la TV** y activar la conexión. Anotar el DUID del dispositivo; Samsung también indica dónde encontrarlo en la información del televisor.
5. En Tools > Certificate Manager crear un perfil Samsung > TV. Hace falta iniciar sesión con una cuenta Samsung Developer y agregar el DUID de la TV al certificado distribuidor. Guardar el certificado de autor de forma segura. https://developer.samsung.com/smarttv/develop/getting-started/setting-up-sdk/creating-certificates.html
6. Importar esta carpeta como proyecto Tizen existente en Tizen Studio (File > Import > Tizen > Tizen Project). Seleccionar el perfil de certificados, hacer clic derecho en el proyecto y elegir Run As > Tizen Web Application con la TV conectada. Tizen Studio construye, firma e instala el paquete correspondiente.
7. Abrir Pomodoro desde las aplicaciones del televisor y probar una sesión corta de dos rondas de 3/2 segundos, sonido, pausa y control remoto. Revisar configuración de ahorro de energía o salvapantallas si interrumpe la sesión.

El paquete de revisión 1.4.0 se entrega aparte como `Pomodoro-Samsung-Q70F-revision1.wgt`; no se instaló en el televisor. El proyecto fuente permite compilar otras versiones con certificados propios. No subir certificados ni contraseñas al repositorio.

El nombre visible de esta versión es Pomodoro y el icono muestra a San Josemaría estudiando.

## Rendimiento

La TV dibuja la animación en un lienzo de 1280 × 720 con hasta 30 cuadros por segundo. El reloj y los avisos siguen su propio tiempo. El audio del video está incluido localmente y se pausa y continúa junto con el temporizador. Los gráficos, el sonido y las frases se cargan desde la propia app. Las imágenes se ajustan conservando su proporción original.

## Pruebas locales

Con Node instalado ejecutar `node test.js`. Comprueba límites de etapa, duración, treinta sorteos sin combinación repetida dentro de la sesión e inicio/pausa/final mediante un entorno simulado. Esto no sustituye la prueba en Tizen ni en un televisor real.


## Novedades de la 1.6.0
- **+5 min de descanso:** botón "+5 min" (solo visible en descanso) o flecha arriba del control. Suma al descanso actual, funciona también en pausa, no afecta otros descansos y topa en +2 h por descanso.
- **Fondo de audio:** el botón "Fondo" de la pantalla de inicio y del reproductor recorre Ruido marrón, Nolan (focus), Oppenheimer, Silencio y diez ambientes de Google Home. Los ambientes se reproducen en bucle desde el servidor de Google y requieren internet. Se recuerda la elección.
- **Motor de audio:** botón "Motor" en la pantalla de inicio: HTML5 `<audio>` (por defecto), WebAudio o AVPlay (Samsung). Existe porque en el Q70F el audio por WebAudio no sonaba; "Probar sonido" suena dos beeps y el fondo con el motor elegido, y la línea `audio:` informa qué pasó.
- **Cuenta previa:** la pausa la congela y +10 s la acorta. Cada cambio de etapa reproduce un solo aviso.
- **Logs remotos:** la TV no permite leer logs por sdb. `remotelog.js` los manda por wifi a `herramientas/logserver.py` (puerto 8799, IP de la PC dentro de `remotelog.js`).
- **Pruebas:** `node test.js` (lógica) y `python3 e2e/run.py` (Chrome real, necesita playwright; 55 comprobaciones).
- **Compilar/instalar:** `../../herramientas/deploy.sh build|install`. No instalar durante un bloque de estudio: reinicia el temporizador.
