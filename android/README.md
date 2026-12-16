# Pomodoro para Android

La app para Android reutiliza el motor, los sprites y las citas de `../samsung-tv`. Empaqueta estos archivos dentro del APK y guarda en el teléfono las duraciones, las rondas y el fondo elegidos. Algunos sonidos ambientales requieren internet.

## Transmitir a la tele

Conectá ambos equipos a la misma red Wi-Fi. Abrí **Transmitir a TV** y elegí la pantalla desde los ajustes de Android. En un Samsung Galaxy, usá **Smart View** en los ajustes rápidos. Con un Chromecast o una tele con Google Cast, también podés duplicar la pantalla desde Google Home. Volvé al Pomodoro y usá **Girar pantalla** si querés verlo en horizontal.

La transmisión usa la duplicación del teléfono. El Pomodoro sigue corriendo en Android y se ve en la tele mientras se comparte la pantalla.

## Compilar y probar

Con JDK 21 y Android SDK 36, ejecutá `./gradlew :app:assembleRelease`. El resultado queda en `app/build/outputs/apk/release/`. Firmalo con la misma clave de publicación de Android si vas a distribuir una actualización.

La prueba táctil usa Chromium con Playwright. Ejecutá `python3 tests/mobile.py app/build/generated/pomodoro-web` después de compilar.
