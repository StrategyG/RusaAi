package id.rusaai.ondevice;

import android.app.Activity;
import android.content.Intent;
import android.os.Build;
import android.os.Bundle;
import android.webkit.*;
import id.rusaai.models.ModelSetup;

/** Only packaged UI can invoke these two native screens. No model, file or network bridge. */
public class UiBaruActivity extends Activity {
    private static final String HOME="file:///android_asset/rusaai-ui/index.html";
    private WebView web;
    private boolean available(){
        return LocalEngine.split(this) && Build.VERSION.SDK_INT>=28;
    }
    private void startLegacy(){
        if(LocalEngine.split(this)||Build.VERSION.SDK_INT<28)return;
        // Preserve the pre-existing non-trial update path; its policy is unchanged.
        ModelUnduh.mulaiOtomatis(getFilesDir(), (pct,done)->runOnUiThread(this::refresh));
        if(web!=null)web.postDelayed(new Runnable(){
            public void run(){
                if(web==null||LocalEngine.split(UiBaruActivity.this))return;
                refresh();
                if(ModelUnduh.sedangBerjalan())web.postDelayed(this,2000);
            }
        },2000);
    }
    private void refresh(){
        if(web==null || isFinishing() || !HOME.equals(web.getUrl())) return;
        String label=!LocalEngine.split(this)?(ModelUnduh.sedangBerjalan()?
            "Mengunduh model… "+Math.max(0,ModelUnduh.persen())+"%":("siap".equals(ModelUnduh.status())?
            "Model terverifikasi. Muat saat digunakan.":("gagal".equals(ModelUnduh.status())?
            "Unduh gagal. Buka Kelola model untuk coba lagi.":"Perintah cepat dan Pustaka"))):!available()?"Perintah cepat dan Pustaka":
            LocalEngine.file(this)==null?"Model opsional · Perintah cepat tetap tersedia":"Berkas model terverifikasi · Muat saat digunakan";
        web.evaluateJavascript("if(document.getElementById('localStatus'))document.getElementById('localStatus').textContent="+
            org.json.JSONObject.quote(label)+";if(document.getElementById('modelSettings'))document.getElementById('modelSettings').hidden="+(Build.VERSION.SDK_INT<28)+";",null);
    }
    public class Bridge {
        @JavascriptInterface public void openMain(){
            runOnUiThread(()->{
                if(web!=null && HOME.equals(web.getUrl()))
                    startActivity(new Intent(UiBaruActivity.this,MainActivity.class));
            });
        }
        @JavascriptInterface public void manage(){
            runOnUiThread(()->{
                if(web!=null && HOME.equals(web.getUrl()) && Build.VERSION.SDK_INT>=28){
                    if(available())LocalEngine.manage(UiBaruActivity.this,UiBaruActivity.this::refresh);
                    else startLegacy();
                }
            });
        }
    }

    @Override protected void onCreate(Bundle state){
        super.onCreate(state);
        web=new WebView(this);
        WebSettings s=web.getSettings();
        s.setJavaScriptEnabled(true);
        s.setDomStorageEnabled(true);
        s.setAllowFileAccess(false);
        s.setAllowContentAccess(false);
        s.setBlockNetworkLoads(true);
        s.setAllowFileAccessFromFileURLs(false);
        s.setAllowUniversalAccessFromFileURLs(false);
        web.addJavascriptInterface(new Bridge(),"AndroidBridge");
        web.setWebViewClient(new WebViewClient(){
            @Override public boolean shouldOverrideUrlLoading(WebView v,WebResourceRequest request){
                return !HOME.equals(request.getUrl().toString());
            }
            @Override public void onPageFinished(WebView v,String url){refresh();}
        });
        setContentView(web);
        web.setOnApplyWindowInsetsListener((v,insets)->{
            v.setPadding(insets.getSystemWindowInsetLeft(),insets.getSystemWindowInsetTop(),
                insets.getSystemWindowInsetRight(),insets.getSystemWindowInsetBottom());
            return insets;
        });
        if(state==null || web.restoreState(state)==null) web.loadUrl(HOME);
        if(available()) ModelSetup.offer(this,"task",this::refresh);
        else if(!LocalEngine.split(this))startLegacy();
    }

    @Override protected void onResume(){super.onResume();refresh();}
    @Override protected void onSaveInstanceState(Bundle state){
        super.onSaveInstanceState(state);
        if(web!=null)web.saveState(state);
    }
    @Override protected void onDestroy(){
        if(web!=null){
            web.removeJavascriptInterface("AndroidBridge");
            web.destroy();web=null;
        }
        super.onDestroy();
    }
}
