package id.rusaai.ondevice;
import android.app.AlertDialog;
import android.widget.*;
import android.view.*;
import java.util.*;
import java.lang.reflect.*;
import org.junit.*;
import org.junit.runner.RunWith;
import org.robolectric.*;
import org.robolectric.android.controller.ActivityController;
import org.robolectric.annotation.Config;
import org.robolectric.shadows.ShadowAlertDialog;
import static org.junit.Assert.*;
import static id.rusaai.ondevice.DriveTest.*;
import static id.rusaai.ondevice.AkunToko.*;

@RunWith(RobolectricTestRunner.class)
@Config(sdk={26,27,30,33,35},qualifiers="w360dp-h720dp-mdpi")
public class TimerProbe {
    ActivityController<MainActivity> ctl;
    MainActivity a;
    byte[] key=new byte[32];
    void put(String name,Object value)throws Exception {
        Field f=MainActivity.class.getDeclaredField(name);f.setAccessible(true);f.set(a,value);
    }
    @Before public void start()throws Exception{
        ctl=Robolectric.buildActivity(MainActivity.class).setup();a=ctl.get();
        new java.security.SecureRandom().nextBytes(key);
    }
    @After public void finish()throws Exception {
        put("dek330",null);ctl.close();
    }
    // Fake vault in an isolated JVM. No real accounts, files or platform calls.
    void fixture()throws Exception {
        a.getSharedPreferences("rusaai_brankas",0).edit().putString("akun330_meta","{}").commit();
        put("dek330",key);
    }
    void fixture2()throws Exception {
        fixture();long n=System.currentTimeMillis();
        Store p=new Store(fresh(),"Toko Alpha","","",Collections.singletonList(Account.save(null,"shop_aff","Etalase",2,7,Collections.singletonList(new Holder("Ayu",1)),true,n)));
        Store q=new Store(fresh(),"Toko Beta","","",Collections.singletonList(Account.save(null,"shop_aff","Etalase",3,3,Collections.emptyList(),false,n)));
        Store x=new Store(p.key,p.name,"","",Collections.emptyList());
        Store y=new Store(q.key,q.name,"","",Collections.emptyList());
        AkunToko seeded=new AkunToko().replace(null,x).replace(null,y).replace(x,p).replace(y,q);
        assertTrue(store(a).edit().putString(KEY,seeded.seal(key)).commit());
    }
    View enter(String command)throws Exception {
        Method m=MainActivity.class.getDeclaredMethod("showPage",String.class);
        m.setAccessible(true);m.invoke(a,"Chat");
        EditText input=(EditText)read(a,"input");input.setText(command);
        Button b=(Button)read(a,"sendBtn");assertTrue(b.isEnabled());assertTrue(b.performClick());
        assertEquals("",input.getText().toString());assertEquals("Akun toko",read(a,"currentPanel"));
        return (View)read(a,"pageBox");
    }
    void row(View v,String title) {
        for(LinearLayout l:find(v,LinearLayout.class))if(String.valueOf(l.getContentDescription()).startsWith(title+". ")){assertTrue(l.performClick());return;}
        fail("missing row "+title);
    }
    void dialog(int id){
        AlertDialog d=ShadowAlertDialog.getLatestAlertDialog();assertTrue(d.isShowing());assertTrue(d.getButton(id).performClick());
        Shadows.shadowOf(android.os.Looper.getMainLooper()).idle();
    }
    String raw(){return store(a).getString(KEY,null);}
    // Two synthetic ages for the last touch; no production timer changed.
    void sample(long age,boolean expectedLocked)throws Exception{
        fixture2(); View p=enter("@akun");String before=raw();
        assertTrue(shown(p).contains("Toko Alpha"));
        put("terakhirSentuh330",System.currentTimeMillis()-age);
        Shadows.shadowOf(android.os.Looper.getMainLooper()).idleFor(21,java.util.concurrent.TimeUnit.SECONDS);
        boolean locked=read(a,"dek330")==null;
        System.out.println("api="+android.os.Build.VERSION.SDK_INT+" simulated previous touch age ms="+age+" lock="+locked);
        assertEquals(expectedLocked,locked);
        assertEquals(before,raw());
        if(locked){
            assertNull(read(a,"toko6"));assertFalse(shown(p).contains("Toko Alpha"));
            assertEquals(android.view.View.VISIBLE,((View)read(a,"kunciOverlay330")).getVisibility());
        } else assertTrue(shown(p).contains("Toko Alpha"));
    }
    @Test public void oldTouch()throws Exception{sample(330000,true);}
    @Test public void recentTouch()throws Exception{sample(30000,false);}
}
