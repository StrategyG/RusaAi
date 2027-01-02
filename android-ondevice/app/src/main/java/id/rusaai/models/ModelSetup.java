package id.rusaai.models;

import android.app.Activity;
import android.app.AlertDialog;
import android.content.Context;
import android.content.SharedPreferences;
import android.net.ConnectivityManager;
import android.net.Network;
import android.net.NetworkCapabilities;
import android.os.Build;
import android.os.Handler;
import android.os.Looper;
import android.os.SystemClock;
import android.widget.TextView;
import android.widget.Toast;

import java.io.*;
import java.net.URL;
import java.util.concurrent.Executors;
import java.util.concurrent.ExecutorService;
import javax.net.ssl.HttpsURLConnection;

/** Optional native consent/status view. No JS, model or chat data is sent to the network. */
public final class ModelSetup {
    private static final Handler UI=new Handler(Looper.getMainLooper());
    private static final ExecutorService IO=Executors.newSingleThreadExecutor();
    private static final String PREF="rusa_model_policy_v1";
    private static ModelStore store;
    private static volatile boolean busy,restored,waiting;
    private static volatile String status="Model belum dipasang.";
    private static ConnectivityManager.NetworkCallback watcher;
    private static Runnable notifyReady;
    private static java.lang.ref.WeakReference<Activity> host=new java.lang.ref.WeakReference<>(null);
    private static java.lang.ref.WeakReference<TextView> progress=new java.lang.ref.WeakReference<>(null);
    private ModelSetup(){}
    private static synchronized ModelStore core(Context c,String kind){
        if(store==null)store=new ModelStore(c.getApplicationContext().getNoBackupFilesDir(),kind);
        if(!store.kind.equals(kind))throw new IllegalArgumentException();
        return store;
    }
    private static SharedPreferences prefs(Context c){return c.getSharedPreferences(PREF,0);}
    public static File current(Context c,String kind){return core(c,kind).current();}
    public static String status(){return status;}
    private static boolean alive(Activity a){return a!=null&&!a.isFinishing()&&!a.isDestroyed();}
    private static void report(String text){
        status=text;
        UI.post(()->{TextView v=progress.get();if(v!=null)v.setText(text);});
    }
    private static void deliver(){
        UI.post(()->{
            if(alive(host.get())&&notifyReady!=null)notifyReady.run();
        });
    }
    private static void set(Activity a,String kind,Runnable callback){
        core(a,kind);host=new java.lang.ref.WeakReference<>(a);notifyReady=callback;
        a.getApplication().registerActivityLifecycleCallbacks(new Life(a));
    }
    private static final class Life implements android.app.Application.ActivityLifecycleCallbacks {
        final Activity owner;
        Life(Activity a){owner=a;}
        public void onActivityDestroyed(Activity a){
            if(a!=owner)return;
            a.getApplication().unregisterActivityLifecycleCallbacks(this);
            if(host.get()==a){notifyReady=null;host.clear();progress.clear();}
        }
        public void onActivityCreated(Activity a,android.os.Bundle b){}
        public void onActivityResumed(Activity a){}
        public void onActivityPaused(Activity a){}
        public void onActivityStarted(Activity a){}
        public void onActivityStopped(Activity a){}
        public void onActivitySaveInstanceState(Activity a,android.os.Bundle b){}
    }
    private static boolean supported(String kind) {
        if(Build.VERSION.SDK_INT<28)return false;
        for(String abi:Build.SUPPORTED_ABIS)
            if("arm64-v8a".equals(abi)||"x86_64".equals(abi))return true;
        return false;
    }
    public static void offer(Activity a,String kind,Runnable onReady){
        set(a,kind,onReady);
        if(!supported(kind)){report("Perlu Android 9+ dan prosesor yang didukung. Fitur tanpa model tetap tersedia.");return;}
        Context c=a.getApplicationContext();
        if(!prefs(c).contains("wifi")){
            UI.post(()->{if(alive(a)&&host.get()==a&&!prefs(c).contains("wifi"))manage(a,kind,onReady);});
        }
        if(restored&&store.current()!=null)deliver();
        check(c,false);
    }
    public static void manage(Activity a,String kind,Runnable onReady){
        if(!alive(a))return;
        if(host.get()!=a)set(a,kind,onReady);else notifyReady=onReady;
        releaseDialog(a,kind);
    }
    private static void releaseDialog(Activity a,String kind){
        Context c=a.getApplicationContext();
        boolean ok=supported(kind), consent=prefs(c).getBoolean("wifi",false);
        Release base=Release.base(kind);
        TextView label=new TextView(a);
        int p=(int)(18*a.getResources().getDisplayMetrics().density);
        label.setPadding(p,p,p,p/2);
        label.setTextSize(15);label.setText(status);
        progress=new java.lang.ref.WeakReference<>(label);
        AlertDialog.Builder d=new AlertDialog.Builder(a).setTitle("Model lokal • Qwen 0.5B")
            .setMessage("Versi uji · "+("gguf".equals(kind)?"GGUF Q4":"MediaPipe Q8")+
                " · awal "+((base.bytes+999999)/1000000)+" MB.\n\n"+
                "Jika diizinkan, aplikasi memeriksa versi yang disetujui di GitHub saat dibuka (maks. sekali sehari) "+
                "dan mengambil model dari Hugging Face lewat Wi-Fi tanpa batas kuota. Maks. 600 MB per versi. Kedua layanan dapat melihat alamat IP.\n\n"+
                "Teks chat tidak ikut diunduh atau dikirim. Model disimpan khusus di aplikasi ini. Menu tetap bisa dipakai tanpa model.").setView(label);
        if(ok){
            d.setPositiveButton(consent?"Periksa sekarang":"Izinkan Wi-Fi", (v,k)->{
                prefs(c).edit().putBoolean("wifi",true).apply();
                if(!busy)check(c,true);
                UI.post(()->{if(alive(a))showProgress(a,kind);});
            });
            d.setNegativeButton(consent?"Matikan otomatis":"Tanpa model",(v,k)->disable(c));
            if(store.current()!=null)d.setNeutralButton("Pulihkan",(v,k)->{
                if(!alive(a))return;
                new AlertDialog.Builder(a).setMessage("Matikan unduhan otomatis dan kembali ke model cadangan yang pernah diuji?")
                    .setPositiveButton("Pulihkan",(x,y)->{
                        disable(c);
                        IO.execute(()->{
                            try {store.rollback();report("Model sebelumnya dipulihkan.");deliver();}
                            catch(IOException ex){report("Belum ada cadangan yang valid.");}
                            UI.post(()->{if(alive(a))Toast.makeText(a,status,Toast.LENGTH_LONG).show();});
                        });
                    }).setNegativeButton("Batal",null).show();
            });
            else if(consent)d.setNeutralButton("Tutup",null);
        }else d.setPositiveButton("Tutup",null);
        d.setOnCancelListener(x->{if(!prefs(c).contains("wifi"))disable(c);});
        d.show();
    }
    private static void showProgress(Activity a,String kind){
        TextView v=new TextView(a);
        int p=(int)(20*a.getResources().getDisplayMetrics().density);
        v.setPadding(p,p,p,p);v.setText(status);v.setTextSize(16);
        progress=new java.lang.ref.WeakReference<>(v);
        new AlertDialog.Builder(a).setTitle("Pembaruan model").setView(v)
            .setPositiveButton("Kembali ke aplikasi",null)
            .setNegativeButton("Jeda otomatis",(dlg,w)->disable(a.getApplicationContext())).show();
    }
    private static void disable(Context c){
        prefs(c).edit().putBoolean("wifi",false).apply();
        unwatch(c);waiting=false;
        IO_CANCEL.execute(()->store.cancel());
        report(store.current()==null?"Tanpa unduhan. Menu tetap tersedia.":"Otomatis mati. Model lokal tetap tersedia.");
    }
    private static final ExecutorService IO_CANCEL=Executors.newSingleThreadExecutor();
    private static boolean unmetered(ConnectivityManager cm,Network n){
        if(n==null)return false;
        NetworkCapabilities cap=cm.getNetworkCapabilities(n);
        return cap!=null && cap.hasTransport(NetworkCapabilities.TRANSPORT_WIFI)
            && cap.hasCapability(NetworkCapabilities.NET_CAPABILITY_VALIDATED)
            && cap.hasCapability(NetworkCapabilities.NET_CAPABILITY_NOT_METERED)
            && !cap.hasTransport(NetworkCapabilities.TRANSPORT_VPN)
            && !cap.hasTransport(NetworkCapabilities.TRANSPORT_CELLULAR);
    }
    private static void unwatch(Context c){
        if(watcher==null)return;
        try{c.getSystemService(ConnectivityManager.class).unregisterNetworkCallback(watcher);}
        catch(RuntimeException ignored){}
        watcher=null;
    }
    private static void watch(Context c){
        if(!prefs(c).getBoolean("wifi",false)||watcher!=null)return;
        ConnectivityManager cm=c.getSystemService(ConnectivityManager.class);
        watcher=new ConnectivityManager.NetworkCallback(){
            @Override public void onCapabilitiesChanged(Network n,NetworkCapabilities cap){
                UI.post(()->{if(this==watcher&&waiting&&unmetered(cm,n)&&n.equals(cm.getActiveNetwork())&&!busy)check(c,true);});
            }
        };
        try{cm.registerDefaultNetworkCallback(watcher);}catch(RuntimeException ex){watcher=null;}
    }
    private static void check(Context c,boolean force){
        if(busy)return;
        busy=true;
        IO.execute(()->{
            try{
                if(!restored){
                    report("Memeriksa berkas lokal…");store.restore();restored=true;
                    if(store.current()!=null){report("Berkas terverifikasi.");deliver();}
                    else report("Model belum dipasang.");
                }
                SharedPreferences settings=prefs(c);
                if(!settings.getBoolean("wifi",false))return;
                long age=System.currentTimeMillis()-settings.getLong("checked",0);
                if(!force&&store.current()!=null&&age>=0&&age<86400000)return;
                ConnectivityManager cm=c.getSystemService(ConnectivityManager.class);
                Network pinned=cm.getActiveNetwork();
                if(!unmetered(cm,pinned)){
                    waiting=true;report("Menunggu Wi-Fi tanpa batas kuota. Menu tetap tersedia.");return;
                }
                waiting=false;UI.post(()->unwatch(c));
                store.reset();long start=SystemClock.elapsedRealtime();
                ModelStore.Link link=new ModelStore.Link(){
                    public void check()throws IOException{
                        if(!settings.getBoolean("wifi",false)||!pinned.equals(cm.getActiveNetwork())||
                            !unmetered(cm,pinned)||SystemClock.elapsedRealtime()-start>1800000)
                            throw new IOException("Unduhan dijeda.");
                    }
                    public HttpsURLConnection open(URL u)throws IOException{
                        check();return (HttpsURLConnection)pinned.openConnection(u,java.net.Proxy.NO_PROXY);
                    }
                    public void progress(long n,long total){
                        report(n==total?"Memeriksa SHA-256…":"Mengunduh "+(n*100/total)+"% · "+(total+999999)/1000000+" MB");
                    }
                };
                report("Memeriksa versi model…");
                Release release=store.latest(link);
                boolean changed=store.update(link,release);
                settings.edit().putLong("checked",System.currentTimeMillis()).apply();
                report("Model v"+release.generation+" terverifikasi. "+(changed?"Menunggu uji mesin.":"Tidak ada pembaruan."));
                if(changed||force)deliver();
            }catch(IOException|RuntimeException ex){
                if(prefs(c).getBoolean("wifi",false)){
                    ConnectivityManager cm=c.getSystemService(ConnectivityManager.class);
                    waiting=cm!=null&&!unmetered(cm,cm.getActiveNetwork());
                    report(waiting?"Wi-Fi terputus. Unduhan dijeda.":(store.current()!=null?
                        "Pembaruan gagal. Model lama dipertahankan.":"Model belum siap. Periksa Wi-Fi dan ruang kosong, lalu coba lagi."));
                }
            }finally{
                busy=false;
                UI.post(()->{if(waiting)watch(c);});
            }
        });
    }
    public static void testing(Context c,String kind,File f){
        try{core(c,kind).testing(f);}catch(IOException error){throw new IllegalStateException("Uji belum bisa dimulai.");}
    }
    public static void unavailable(Context c,String kind,File f){
        ModelStore s=core(c,kind);
        IO.execute(()->{
            try{s.interrupted(f);}catch(IOException ignored){}
            report("Mesin belum siap. Buka kembali aplikasi untuk mencoba lagi.");
        });
    }
    public static void accepted(Context c,String kind,File f){
        try {
            ModelStore s=core(c,kind);s.accepted(f);
            if(f!=null&&f.equals(s.current()))report("Model lokal lulus uji mesin.");
        } catch(IOException error){report("Status model belum dapat disimpan.");}
    }
    public static void rejected(Context c,String kind,File f){
        ModelStore s=core(c,kind);
        IO.execute(()->{
            try{s.rejected(f);report(s.current()!=null?"Model cadangan dipulihkan.":"Mesin tidak cocok. Fitur tanpa model tetap tersedia.");}
            catch(IOException error){report("Model gagal. Menu tetap tersedia.");}
            deliver();
        });
    }
}
