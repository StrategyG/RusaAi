package id.rusaai.modelcheck;
import android.app.*;
import android.content.*;
import android.os.*;
import android.view.*;
import android.webkit.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicReference;

public class FlowCheck extends Instrumentation {
    volatile WebView web;
    Activity a;
    String state="start";
    public void onCreate(Bundle b){super.onCreate(b);start();}
    private String js(String code)throws Exception{
        CountDownLatch wait=new CountDownLatch(1);
        AtomicReference<String> val=new AtomicReference<>("timeout");
        runOnMainSync(()->web.evaluateJavascript(code, r->{val.set(r);wait.countDown();}));
        wait.await(45,TimeUnit.SECONDS);return val.get();
    }
    private void progress(String s){Bundle b=new Bundle(); b.putString("step",s);sendStatus(1,b);}
    private void until(String code,String step)throws Exception{
        state=step;
        long end=SystemClock.elapsedRealtime()+125000;
        while(SystemClock.elapsedRealtime()<end){
            if(js(code).equals("true")){progress(step);return;}
            Thread.sleep(1100);
        }
        throw new Exception("Not reached "+state);
    }
    private void click(String label)throws Exception{
        until("(()=>{let n=Array.from(document.querySelectorAll('button')).find(b=>b.innerText==='"+label+"' && !b.disabled && b.getClientRects().length);if(n){n.click();return true}return false})()",label);
    }
    private void skip()throws Exception{
        state="Tanpa model";
        long end=SystemClock.elapsedRealtime()+50000;
        AtomicReference<Boolean> clicked=new AtomicReference<>(false);
        while(SystemClock.elapsedRealtime()<end){
            runOnMainSync(()->{
                for(View root:android.view.inspector.WindowInspector.getGlobalWindowViews()){
                    android.widget.Button btn=root.findViewById(android.R.id.button2);
                    if(btn!=null && btn.isShown() && "Tanpa model".equalsIgnoreCase(btn.getText().toString())){
                        clicked.set(btn.performClick());break;
                    }
                }
            });
            if(clicked.get()){progress(state);waitForIdleSync();return;}
            Thread.sleep(600);
        }
        throw new Exception("No opt-out");
    }
    public void onStart(){
        Bundle b=new Bundle();
        try{
            String pkg="id.rusaai.ondevice.modeltrial01";
            a=startActivitySync(new Intent(Intent.ACTION_MAIN).addCategory(Intent.CATEGORY_LAUNCHER)
                .setClassName(pkg,"id.rusaai.ondevice.UiBaruActivity").addFlags(Intent.FLAG_ACTIVITY_NEW_TASK));
            progress("launcher");
            runOnMainSync(()->web=(WebView)((ViewGroup)a.findViewById(android.R.id.content)).getChildAt(0));
            if(a.getSharedPreferences("rusa_model_policy_v1",0).contains("wifi")){
                if(a.getSharedPreferences("rusa_model_policy_v1",0).getBoolean("wifi",false))
                    throw new Exception("Use clean or previous opt-out test device only");
                click("Kelola model");
            }
            skip();
            until("!!document.getElementById('localStatus') && document.getElementById('localStatus').textContent.includes('opsional')","UI tanpa model");
            click("Kelola model");
            skip();
            state="wifi off";
            if(a.getSharedPreferences("rusa_model_policy_v1",0).getBoolean("wifi",true))throw new Exception(state);
            progress(state);
            until("document.documentElement.scrollWidth <= window.innerWidth && document.querySelectorAll('#quickGrid button').length>0","quick actions");
            ActivityMonitor mon=addMonitor("id.rusaai.ondevice.MainActivity",null,false);
            click("Chat Model");
            state="MainActivity";
            if(mon.waitForActivityWithTimeout(90000)==null)throw new Exception(state);
            waitForIdleSync();
            b.putString("qc","PASS launcher, opt-out twice, offline UI, quick actions, width, native chat opens");
            finish(Activity.RESULT_OK,b);
        }catch(Throwable e){
            b.putString("qc","FAILED stage "+state+" "+e.getClass().getSimpleName());
            finish(Activity.RESULT_CANCELED,b);
        }
    }
}
