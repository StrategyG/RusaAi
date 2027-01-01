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
public class Setup7Test {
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
    // Staging states use synthetic wrapped-slot markers. The actual Keystore
    // and KDF are tested separately on a disposable Android emulator.
    final String marker="{\"slot_sandi\":\"ks1:dummyA\",\"slot_pulih\":\"ks1:dummyB\"}";
    android.content.SharedPreferences meta(){return a.getSharedPreferences("rusaai_brankas",0);}
    void begin(long epoch,long age)throws Exception{
        put("generasiSiap7",epoch);put("menyiapkan7",true);put("mulaiSiap7",android.os.SystemClock.elapsedRealtime()-age);
    }
    void offer(long epoch,String wrap,byte[] owner)throws Exception{
        Method m=MainActivity.class.getDeclaredMethod("tawarkanSiap7",long.class,String.class,byte[].class,String.class,boolean.class);
        m.setAccessible(true);m.invoke(a,epoch,wrap,owner,"DEMO-FIKTIF",true);
    }
    void stage()throws Exception {
        View p=enter("@akun");tap(p,"Buka brankas");assertTrue((Boolean)read(a,"dariToko7"));
        begin(44,120000);offer(44,marker,key);
    }
    void noSave()throws Exception {
        assertNull(read(a,"dek330"));assertFalse(meta().contains("akun330_meta"));assertNull(read(a,"kunciSementara7"));
        assertArrayEquals(new byte[32],key);assertFalse((Boolean)read(a,"menyiapkan7"));
    }
    AlertDialog active(){AlertDialog d=ShadowAlertDialog.getLatestAlertDialog();assertTrue(d.isShowing());return d;}
    void checkBox(AlertDialog d){
        assertFalse(d.getButton(-1).isEnabled());CheckBox box=find(d.getWindow().getDecorView(),CheckBox.class).get(0);
        box.setChecked(true);assertTrue(d.getButton(-1).isEnabled());
    }
    @Test public void stalePriorAppClockDoesNotLockFreshVault()throws Exception{
        put("terakhirSentuh330",System.currentTimeMillis()-600000);stage();
        assertNull(read(a,"dek330"));assertFalse(meta().contains("akun330_meta"));AlertDialog d=active();checkBox(d);dialog(-1);
        assertEquals("Akun toko",read(a,"currentPanel"));assertTrue(shown((View)read(a,"pageBox")).contains("Tambah toko"));
        assertTrue(meta().contains("akun330_meta"));assertNotNull(read(a,"dek330"));assertNull(read(a,"kunciSementara7"));
        Shadows.shadowOf(android.os.Looper.getMainLooper()).idleFor(21,java.util.concurrent.TimeUnit.SECONDS);
        assertNotNull(read(a,"dek330"));assertFalse((Boolean)read(a,"menyiapkan7"));
    }
    @Test public void cancelBeforeCommit()throws Exception{stage();dialog(-2);noSave();}
    @Test public void oldCallbackAfterPause()throws Exception{
        begin(44,1000);ctl.pause();ctl.resume();offer(44,marker,key);noSave();
    }
    @Test public void preCommitCodeClearedOnPause()throws Exception{
        stage();AlertDialog d=active();checkBox(d);Button old=d.getButton(-1);
        TextView v=(TextView)read(a,"kodeSementara7");assertTrue((d.getWindow().getAttributes().flags&WindowManager.LayoutParams.FLAG_SECURE)!=0);
        ctl.pause();assertFalse(d.isShowing());assertEquals("",v.getText().toString());ctl.resume();old.performClick();noSave();
    }
    @Test public void pastDeadlineBeforeOffer()throws Exception{begin(3,300001);offer(3,marker,key);noSave();}
    @Test public void deadlineAtConfirmation()throws Exception{
        stage();checkBox(active());put("mulaiSiap7",android.os.SystemClock.elapsedRealtime()-300000);dialog(-1);noSave();
    }
    @Test public void wrongSlotTypeCannotPersist()throws Exception{
        begin(3,1000);offer(3,"{}",key);checkBox(active());dialog(-1);noSave();
    }
    @Test public void staleOfferCannotDisplaceNewOne()throws Exception{
        byte[] old=key.clone();stage();offer(33,marker,old);
        assertArrayEquals(new byte[32],old);assertTrue((Boolean)read(a,"menyiapkan7"));
        assertSame(key,read(a,"kunciSementara7"));dialog(-2);noSave();
    }
    @Test public void activeVaultPreventsSecondSetup()throws Exception{
        fixture2();Object original=read(a,"dek330");String cipher=raw();byte[] other=key.clone();
        begin(44,100);offer(44,marker,other);assertArrayEquals(new byte[32],other);
        assertEquals(cipher,raw());assertSame(original,read(a,"dek330"));assertEquals("{}",meta().getString("akun330_meta",null));
    }
    @Test public void noSessionKeyOnIllegalByteCount()throws Exception{
        begin(55,123);byte[] wrongSize=new byte[31];java.util.Arrays.fill(wrongSize,(byte)4);offer(55,marker,wrongSize);
        assertArrayEquals(new byte[31],wrongSize);assertFalse(meta().contains("akun330_meta"));assertNull(read(a,"dek330"));
    }
}
