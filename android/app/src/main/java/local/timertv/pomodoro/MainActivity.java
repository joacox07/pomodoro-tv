package local.timertv.pomodoro;

import android.annotation.SuppressLint;
import android.app.Activity;
import android.app.AlertDialog;
import android.content.ActivityNotFoundException;
import android.content.Intent;
import android.content.pm.ActivityInfo;
import android.content.pm.PackageManager;
import android.content.res.Configuration;
import android.graphics.Color;
import android.graphics.Insets;
import android.net.Uri;
import android.os.Build;
import android.os.Bundle;
import android.provider.Settings;
import android.view.KeyEvent;
import android.view.WindowInsets;
import android.view.WindowManager;
import android.webkit.WebResourceRequest;
import android.webkit.WebResourceResponse;
import android.webkit.WebView;
import android.widget.FrameLayout;
import androidx.webkit.WebViewAssetLoader;
import androidx.webkit.WebViewClientCompat;

public final class MainActivity extends Activity {
    private static final String LOCAL_HOST = "appassets.androidplatform.net";
    private static final String HOME_PAGE = "https://" + LOCAL_HOST + "/assets/index.html";
    private static final String TV_PAGE = "https://" + LOCAL_HOST + "/assets/tv.html";
    private WebView web;
    private boolean television;

    @Override
    @SuppressLint("SetJavaScriptEnabled")
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        television = getPackageManager().hasSystemFeature(PackageManager.FEATURE_LEANBACK);
        if (television) setRequestedOrientation(ActivityInfo.SCREEN_ORIENTATION_LANDSCAPE);
        getWindow().addFlags(WindowManager.LayoutParams.FLAG_KEEP_SCREEN_ON);
        setVolumeControlStream(android.media.AudioManager.STREAM_MUSIC);

        FrameLayout root = new FrameLayout(this);
        root.setBackgroundColor(Color.rgb(16, 27, 48));
        if (Build.VERSION.SDK_INT >= 30) {
            root.setOnApplyWindowInsetsListener((view, insets) -> {
                Insets safe = insets.getInsets(WindowInsets.Type.systemBars()
                    | WindowInsets.Type.displayCutout() | WindowInsets.Type.ime());
                view.setPadding(safe.left, safe.top, safe.right, safe.bottom);
                return insets;
            });
        }
        web = new WebView(this);
        web.setBackgroundColor(Color.rgb(16, 27, 48));
        web.getSettings().setJavaScriptEnabled(true);
        web.getSettings().setDomStorageEnabled(true);
        web.getSettings().setAllowFileAccess(false);
        web.getSettings().setAllowContentAccess(false);
        web.getSettings().setMediaPlaybackRequiresUserGesture(false);
        WebViewAssetLoader local = new WebViewAssetLoader.Builder()
            .addPathHandler("/assets/", new WebViewAssetLoader.AssetsPathHandler(this))
            .build();
        web.setWebViewClient(new WebViewClientCompat() {
            @Override
            public WebResourceResponse shouldInterceptRequest(WebView view, WebResourceRequest request) {
                return local.shouldInterceptRequest(request.getUrl());
            }

            @Override
            public boolean shouldOverrideUrlLoading(WebView view, WebResourceRequest request) {
                Uri url = request.getUrl();
                if (request.isForMainFrame() && request.hasGesture() && HOME_PAGE.equals(view.getUrl())
                        && "pomodoro".equals(url.getScheme())) {
                    if ("cast".equals(url.getHost())) showCastOptions();
                    if ("rotate".equals(url.getHost())) rotate();
                }
                return true;
            }
        });
        root.addView(web, new FrameLayout.LayoutParams(-1, -1));
        setContentView(root);
        root.requestApplyInsets();
        web.loadUrl(television ? TV_PAGE : HOME_PAGE);
    }

    @Override
    public boolean dispatchKeyEvent(KeyEvent event) {
        if (!television || web == null) return super.dispatchKeyEvent(event);
        int code;
        switch (event.getKeyCode()) {
            case KeyEvent.KEYCODE_DPAD_LEFT: code = 37; break;
            case KeyEvent.KEYCODE_DPAD_UP: code = 38; break;
            case KeyEvent.KEYCODE_DPAD_RIGHT: code = 39; break;
            case KeyEvent.KEYCODE_DPAD_DOWN: code = 40; break;
            case KeyEvent.KEYCODE_DPAD_CENTER:
            case KeyEvent.KEYCODE_ENTER:
            case KeyEvent.KEYCODE_NUMPAD_ENTER: code = 13; break;
            default: return super.dispatchKeyEvent(event);
        }
        if (event.getAction() == KeyEvent.ACTION_DOWN) sendTvKey(code, event.getRepeatCount() > 0);
        return true;
    }

    @Override
    public void onBackPressed() {
        if (!television || web == null) {
            super.onBackPressed();
            return;
        }
        web.evaluateJavascript(
            "Boolean(document.querySelector('#setup[hidden], #setup .editing'))", active -> {
                if ("true".equals(active)) sendTvKey(27, false);
                else finish();
            });
    }

    private void sendTvKey(int code, boolean repeat) {
        // The TV UI uses DOM key codes for both its timer and dialog controls.
        web.evaluateJavascript("(document.activeElement || document).dispatchEvent("
            + "new KeyboardEvent('keydown',{bubbles:true,cancelable:true,keyCode:" + code
            + ",repeat:" + repeat + "}))", null);
    }

    private void showCastOptions() {
        new AlertDialog.Builder(this)
            .setTitle("Transmitir a TV")
            .setMessage("Conectá el celu y la tele a la misma red Wi-Fi. En un Samsung Galaxy, abrí los ajustes rápidos y tocá Smart View. En otros Android, buscá la tele desde los ajustes de transmisión. Si usás Chromecast, también podés duplicar desde Google Home. Volvé al Pomodoro cuando conecte.")
            .setPositiveButton("Abrir ajustes", (dialog, button) -> openCastSettings())
            .setNegativeButton("Volver", null)
            .show();
    }

    private void openCastSettings() {
        try {
            startActivity(new Intent(Settings.ACTION_CAST_SETTINGS));
        } catch (ActivityNotFoundException unavailable) {
            new AlertDialog.Builder(this)
                .setTitle("Buscá la opción en tu celu")
                .setMessage("Deslizá dos veces desde arriba y buscá Smart View, Transmitir o Duplicar pantalla. Con Chromecast también podés usar Google Home.")
                .setPositiveButton("Entendido", null)
                .show();
        }
    }

    private void rotate() {
        boolean landscape = getResources().getConfiguration().orientation == Configuration.ORIENTATION_LANDSCAPE;
        setRequestedOrientation(landscape ? ActivityInfo.SCREEN_ORIENTATION_PORTRAIT
            : ActivityInfo.SCREEN_ORIENTATION_SENSOR_LANDSCAPE);
    }
}
