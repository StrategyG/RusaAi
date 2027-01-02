package id.rusaai.ondevice;

import android.app.Activity;
import android.content.Intent;
import android.os.Bundle;
import android.webkit.JavascriptInterface;
import android.webkit.WebSettings;
import android.webkit.WebView;
import android.webkit.WebViewClient;

/**
 * Launcher tampilan baru RusaAi (UI sederhana/bersih/proporsional dari
 * PR draft #165, folder rusaai-ui). Memuat aset lokal
 * assets/rusaai-ui/index.html di WebView. Chat model on-device tetap di
 * MainActivity lama, dibuka lewat tombol "Chat Model" (jembatan JS).
 * Status akun/plugin di UI tetap jujur: belum terhubung/nonaktif bawaan.
 */
public class UiBaruActivity extends Activity {
    private WebView web;

    public class Bridge {
        @JavascriptInterface
        public void openMain() {
            runOnUiThread(() -> startActivity(
                    new Intent(UiBaruActivity.this, MainActivity.class)));
        }
    }

    @Override
    protected void onCreate(Bundle savedInstanceState) {
        super.onCreate(savedInstanceState);
        web = new WebView(this);
        WebSettings s = web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(true);
        s.setAllowContentAccess(false);
        web.addJavascriptInterface(new Bridge(), "AndroidBridge");
        web.setWebViewClient(new WebViewClient() {
            @Override
            public void onPageFinished(WebView view, String url) {
                // Tombol jembatan ke chat model lama, tanpa mengubah aset UI.
                view.evaluateJavascript(
                    "(function(){if(document.getElementById('btn-chat-model'))return;"
                    + "var b=document.createElement('button');b.id='btn-chat-model';"
                    + "b.textContent='Chat Model';"
                    + "b.style.cssText='position:fixed;right:16px;bottom:92px;z-index:9999;"
                    + "background:#16324f;color:#fff;border:0;border-radius:999px;"
                    + "padding:12px 18px;font-size:15px;box-shadow:0 4px 14px rgba(0,0,0,.25)';"
                    + "b.onclick=function(){AndroidBridge.openMain();};"
                    + "document.body.appendChild(b);})();", null);
            }
        });
        setContentView(web);
        if (savedInstanceState != null) {
            web.restoreState(savedInstanceState);
        } else {
            web.loadUrl("file:///android_asset/rusaai-ui/index.html");
        }
    }

    @Override
    protected void onSaveInstanceState(Bundle outState) {
        super.onSaveInstanceState(outState);
        if (web != null) web.saveState(outState);
    }

    @Override
    public void onBackPressed() {
        if (web != null && web.canGoBack()) {
            web.goBack();
        } else {
            super.onBackPressed();
        }
    }
}
