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

        @JavascriptInterface
        public void retryModel() {
            runOnUiThread(UiBaruActivity.this::mulaiUnduhModel);
        }
    }

    /**
     * Perintah user: APK tanpa model terbundel; saat app dibuka model
     * otomatis terdownload (sumber pinned GitHub Release, SHA-256
     * terverifikasi). Berjalan di latar, UI baru tidak terblokir.
     */
    private void mulaiUnduhModel() {
        ModelUnduh.mulaiOtomatis(getFilesDir(), (pct, done) ->
            runOnUiThread(() -> tampilStatusModel()));
        tampilStatusModel();
        // Pantau sampai siap/gagal agar status akhir selalu tampil jujur.
        if (web != null) web.postDelayed(new Runnable() {
            @Override public void run() {
                tampilStatusModel();
                if (ModelUnduh.sedangBerjalan()
                        || "mengunduh".equals(ModelUnduh.status()))
                    web.postDelayed(this, 2000);
            }
        }, 2000);
    }

    private void tampilStatusModel() {
        if (web == null) return;
        String status = ModelUnduh.status();
        int pct = ModelUnduh.persen();
        String teks;
        boolean gagal = "gagal".equals(status);
        if ("siap".equals(status)) {
            teks = "Model AI siap (terverifikasi).";
        } else if (gagal) {
            teks = "Unduh model gagal: " + ModelUnduh.galat()
                + " Periksa jaringan, lalu coba lagi.";
        } else if ("mengunduh".equals(status)) {
            teks = "Mengunduh model AI otomatis\u2026 " + Math.max(0, pct)
                + "% dari 547 MB. Disarankan Wi-Fi agar kuota aman.";
        } else {
            teks = "Model AI belum terunduh (547 MB).";
        }
        String js = "(function(){var el=document.getElementById('status-model');"
            + "if(!el){el=document.createElement('div');el.id='status-model';"
            + "el.style.cssText='position:fixed;left:16px;right:16px;bottom:152px;z-index:9998;"
            + "background:#16324f;color:#fff;border-radius:16px;padding:12px 16px;"
            + "font-size:14px;box-shadow:0 4px 14px rgba(0,0,0,.25)';"
            + "document.body.appendChild(el);}"
            + "el.textContent=" + kutipJs(teks) + ";"
            + (gagal
                ? "var b=document.createElement('button');b.textContent='Coba lagi';"
                  + "b.style.cssText='margin-left:10px;background:#fff;color:#16324f;border:0;"
                  + "border-radius:999px;padding:6px 14px;font-size:14px';"
                  + "b.onclick=function(){AndroidBridge.retryModel();};el.appendChild(b);"
                : "")
            + "})();";
        web.evaluateJavascript(js, null);
    }

    private static String kutipJs(String teks) {
        return "'" + teks.replace("\\", "\\\\").replace("'", "\\'")
            .replace("\n", " ") + "'";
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
                tampilStatusModel();
            }
        });
        setContentView(web);
        mulaiUnduhModel();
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
