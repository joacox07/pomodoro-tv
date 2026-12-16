# Pomodoro TV

Temporizador Pomodoro con santos en pixel art. Tres formas de usarlo:

| Dónde | Carpeta | Cómo |
|---|---|---|
| **Samsung TV (Tizen)** | `samsung-tv/` | App web que corre en la tele con el control remoto. Ver `samsung-tv/LEEME.md` (modo desarrollador + Tizen Studio + certificado propio). |
| **PC (Ubuntu/Windows)** | raíz | `timer_tv.py` genera el video y lo transmite a un Chromecast/Google TV. Instalación abajo. |
| **Android** | `android/` | Proyecto Gradle (ver `android/README.md`). |

Para probar rápido sin instalar nada, abrí `samsung-tv/index.html` en un navegador (Chrome).

Notas:
- Los audios de fondo Nolan/Oppenheimer no están incluidos (derechos de autor). La app anda igual con ruido marrón o silencio.
- Certificados de Samsung no incluidos: cada uno crea el suyo (ver LEEME).

---

# Timer TV

Timer TV genera cuentas regresivas en MP4 y las transmite a Chromecast o Google TV. Incluye la cuenta clásica y un modo Pomodoro con duraciones de foco y descanso configurables en minutos y segundos. Se admiten entre 1 y 18 rondas. Cada ronda incluye su descanso; el video termina al finalizar el último descanso. «Otra variante» sortea la apariencia del próximo video y de su vista previa.

## Instalar en Ubuntu

Copiá toda esta carpeta a Ubuntu. Abrí una terminal en ella y ejecutá:

```bash
sudo apt update
sudo apt install python3 python3-gi gir1.2-gtk-3.0 python3-venv ffmpeg fontconfig fonts-dejavu-core
/usr/bin/python3 -m venv --system-site-packages venv
venv/bin/python -m pip install 'catt==0.13.3' 'av>=17'
venv/bin/python timer_tv.py
```

Para el acceso directo, copiá `timer-tv.desktop` a `~/.local/share/applications/` y editá las rutas absolutas de `Exec` e `Icon` para que apunten a esta carpeta. La PC y el Chromecast deben estar en la misma red; usá «Buscar» para elegir el televisor. Al transmitir, el botón cambia a «Cancelar» mientras se genera el video. Las opciones 720p y 1080p se aplican a ambos modos.

En el modo clásico se mantiene el mensaje final y sus 30 segundos adicionales. En Pomodoro el video dura exactamente `(foco + descanso) × rondas` y se genera a 24 cuadros por segundo. La vista previa Inicio, Aviso y Final muestra cuadros de la misma variante que se transmitirá; el botón «Otra variante» cambia esa selección.

## Verificación

El archivo `pomodoro-prueba.mp4` contiene dos rondas de foco de 3 segundos y descanso de 2 segundos. Para ejecutar las pruebas reproducibles, con Python y FFmpeg/ffprobe instalados:

```bash
python3 -m unittest discover -s tests -v
ffprobe -v error -select_streams v:0 -count_frames -show_entries stream=duration,avg_frame_rate,nb_read_frames -of default=nw=1 pomodoro-prueba.mp4
```

El video debe informar 10 segundos, 24/1 y 240 cuadros. Las pruebas crean archivos temporales y comprueban los límites de etapa, sorteos, cancelación y el render. La transmisión real requiere un Chromecast en la red.

## Sonido y aspecto

Los interruptores de Pomodoro permiten activar por separado ruido marrón sintetizado localmente y una cuenta sonora durante los últimos tres segundos de cada etapa (si la etapa es más corta, durante los segundos disponibles). También suena un pulso al comenzar la sesión. Las ilustraciones y efectos usan una estética pixel art y la fuente Press Start 2P; su licencia está en `assets/PressStart2P-OFL.txt`. Las opciones de sonido de la cuenta clásica son independientes.


## Figuras y animación pixel art

Cada etapa sortea una de doce figuras: san José, san Francisco de Asís, la Virgen María, san Miguel Arcángel, el Espíritu Santo representado por una paloma, san Josemaría Escrivá, santa Teresa de Jesús, san Agustín, el beato Álvaro del Portillo, Pedro Ballester, santo Tomás de Aquino y san Francisco de Sales. Pedro Ballester **no está canonizado ni beatificado**; su causa de beatificación se abrió en 2026. [Diócesis de Salford](https://dioceseofsalford.org.uk/?p=40723). [Beato Álvaro del Portillo](https://opusdei.org/es-es/article/don-alvaro-siervo-bueno-y-fiel).

Cada figura tiene una escena de foco y otra de descanso. La etapa activa utiliza una hoja de cuatro sprites de 96 píxeles por cuadro, con gestos distintos según la figura: pasar una página, un sorbo de una taza, un ave o un movimiento leve de alas, por ejemplo. La animación se determina por el cuadro y la semilla de la variante: la vista previa y el video muestran la misma pose. La figura inactiva permanece quieta. Se sortea el momento de los gestos y se recorre la lista de figuras antes de repetirla.

Las hojas, sus fuentes y los criterios de producción están en `assets/sprites/README.md`. La prueba anterior de san José se conserva en `experimentos/animacion_san_jose.py`.

## Frases verificadas

El interruptor «Frases espirituales» activa o desactiva los fragmentos en Pomodoro. Las pestañas «Frase foco» y «Frase descanso» permiten ver los mismos fragmentos seleccionados para el video. Hay una frase visible durante toda la etapa. En 50 minutos de foco se muestran cuatro, distribuidas uniformemente; en 5 minutos de descanso se muestra una. Al cambiar de frase se alterna su posición entre arriba y abajo, los títulos pasan al lado contrario y un fundido cruzado gradual de hasta dos segundos marca el cambio.

El archivo `frases.py` contiene una selección de citas textuales breves, con autor, obra, punto y enlace al texto original; los puntos suspensivos indican un fragmento. Las fuentes comprenden [Camino 335](https://escriva.org/es/camino/335/), [Camino 15](https://escriva.org/es/camino/15/), [Camino 815](https://escriva.org/es/camino/815/), [Surco 619](https://escriva.org/es/surco/619/), [Surco 523](https://escriva.org/es/surco/523/), [Surco 514](https://escriva.org/es/surco/514/), [Forja 332](https://escriva.org/es/forja/332/), [Forja 263](https://escriva.org/es/forja/263/), y citas de [santa Teresa](https://www.vatican.va/content/john-paul-ii/es/audiences/1999/documents/hf_jp-ii_aud_24031999.html) y [san Agustín](https://www.vatican.va/content/john-paul-ii/es/audiences/1999/documents/hf_jp-ii_aud_13011999.html). No pretende ser una recopilación completa.


### Cargar puntos completos propios

La aplicación incluye fragmentos breves con sus fuentes. Para usar un texto completo que tengas, copiá `puntos-completos.ejemplo.json`, abrilo con un editor de texto y pegá el texto exacto junto a la referencia correspondiente. Guardalo en UTF-8 y elegilo con «Cargar puntos completos...» en la sección Pomodoro. Los campos vacíos se ignoran y los puntos que no estén en el archivo conservan sus fragmentos incluidos. «Quitar» vuelve a usar los fragmentos.

Los textos largos se muestran por páginas numeradas de hasta tres líneas, cada una con el autor y la referencia, y se recorren automáticamente sin omitir palabras. En etapas muy cortas las páginas avanzan más rápido para poder recorrer el texto. El video y la vista previa toman una copia del archivo al comenzar; si lo editás, volvé a generar la vista o el video.

Las claves pueden ser referencias incluidas en `frases.py` o puntos adicionales `Camino, 332` a `Camino, 359`, `Surco, 482` a `Surco, 531` y `Forja, 1` a `Forja, 1055`. Los puntos nuevos que aportes entran en el sorteo de foco con la referencia y el enlace de la obra. La aplicación no verifica automáticamente el texto aportado, por eso conviene copiarlo de la fuente original. Los derechos sobre los textos de san Josemaría corresponden a sus titulares: [información de copyright de escriva.org](https://escriva.org/es/page/legal/).

## Windows: ventana de escritorio

Ejecutá `TimerTV.exe`: todos los controles están en la ventana, sin navegador. Es posible configurar Pomodoro y la cuenta clásica, previsualizar, buscar Chromecast, generar o cancelar, transmitir y guardar el MP4. La ventana debe seguir abierta mientras el televisor accede al archivo. La interfaz GTK de Ubuntu conserva opciones clásicas adicionales.

Las etapas Pomodoro se dividen en tramos y se procesan en paralelo. Se usa PyAV para armar el MP4 sin codificar dos veces los cuadros idénticos. El pixel art se compone a menor resolución y se amplía sin suavizado a 720p o 1080p. El archivo conserva 24 cuadros por segundo: las imágenes únicas de las animaciones se calculan a 12 cuadros por segundo y cada una se presenta durante dos cuadros. El contador y las transiciones entre etapas siguen ajustados al cuadro. La mejora depende de la CPU, la resolución y los efectos; generar videos de larga duración puede seguir tardando. Elegí 720p para una generación más rápida.

## Instalación de Ubuntu con acceso directo

Copiá y descomprimí el ZIP, abrí una terminal dentro de la carpeta y ejecutá:

```bash
sudo apt update
sudo apt install python3 python3-gi gir1.2-gtk-3.0 python3-venv python3-tk ffmpeg fontconfig fonts-dejavu-core
sh instalar-ubuntu.sh
```

Abrí Timer TV desde el menú de aplicaciones, o con `venv/bin/python timer_tv.py`. El instalador genera el acceso directo usando la ubicación donde descomprimiste la carpeta; si la movés, volvé a ejecutar el instalador. También podés abrir la ventana de escritorio alternativa con `venv-portable/bin/python portable_app.py`.

## Samsung Tizen

La carpeta `samsung-tv` contiene una app independiente para Tizen, con instrucciones propias. No depende de la PC durante una sesión, pero requiere SDK, firma y prueba en el televisor antes de poder instalarla; el proyecto no es un paquete firmado.

FFmpeg para Windows se incluye con su licencia en el ejecutable; la distribución original y el código fuente se encuentran en https://www.gyan.dev/ffmpeg/builds/ y https://ffmpeg.org/download.html.


## Rendimiento y espacio

La generación rápida usa PyAV y codifica el audio en paralelo. Los archivos de dos horas pueden ocupar varios gigabytes; si falta espacio en la unidad principal, Windows busca otra unidad fija con espacio y usa una carpeta `TimerTV-Cache`. El tiempo de generación depende del equipo, la resolución, los efectos, los textos y el disco: las mediciones de esta PC no son una garantía para otros equipos.
