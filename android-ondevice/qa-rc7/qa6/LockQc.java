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
public class LockQc {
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
    void lockNow() throws Exception {
        Method m=MainActivity.class.getDeclaredMethod("kunciSekarang330");
        m.setAccessible(true); m.invoke(a);
    }
    void secure(){assertTrue((a.getWindow().getAttributes().flags&WindowManager.LayoutParams.FLAG_SECURE)!=0);}
    @Test public void lockWipesActiveSession() throws Exception{
        fixture2();View p=enter("@akun");String orig=raw();
        row(p,"Toko Alpha");row(p,"Shopee Affiliate · Etalase");tap(p,"Ubah akun dan akses");
        EditText field=find(p,EditText.class).get(0);field.setText("Demo Draft");
        lockNow();assertNull(read(a,"toko6"));assertNull(read(a,"dek330"));assertArrayEquals(new byte[32],key);
        assertEquals("",field.getText().toString());assertFalse(shown(p).contains("Alpha"));assertFalse(shown(p).contains("Ayu"));
        assertFalse(shown(p).contains("Demo Draft"));assertEquals(orig,raw());
        assertEquals(View.VISIBLE,((View)read(a,"kunciOverlay330")).getVisibility()); secure();
    }
    @Test public void relaunchLocked()throws Exception {
        fixture2();enter("@akun");String orig=raw();lockNow();
        ctl.pause().stop().destroy();ctl=Robolectric.buildActivity(MainActivity.class).setup();a=ctl.get();
        assertEquals(View.VISIBLE,((View)read(a,"kunciOverlay330")).getVisibility());secure();
        assertEquals(orig,raw());assertNull(read(a,"dek330"));assertNull(read(a,"toko6"));
        assertFalse(shown(a.getWindow().getDecorView()).contains("Toko Alpha"));
    }
    @Test public void reviewDismissedOnLock()throws Exception {
        fixture2();View p=enter("@akun");row(p,"Toko Beta");row(p,"Shopee Affiliate · Etalase");
        String orig=raw();tap(p,"Konfirmasi pemeriksaan");
        AlertDialog d=ShadowAlertDialog.getLatestAlertDialog();assertTrue(d.isShowing());
        assertTrue((d.getWindow().getAttributes().flags&WindowManager.LayoutParams.FLAG_SECURE)!=0);
        Button old=d.getButton(-1);lockNow();assertFalse(d.isShowing());old.performClick();
        Shadows.shadowOf(android.os.Looper.getMainLooper()).idle();assertEquals(orig,raw());assertNull(read(a,"toko6"));secure();
    }
    @Test public void deletionDismissedWhenPaused()throws Exception {
        fixture2();View p=enter("@akun");row(p,"Toko Alpha");tap(p,"Ubah profil toko");String orig=raw();tap(p,"Hapus toko");
        AlertDialog d=ShadowAlertDialog.getLatestAlertDialog();assertTrue(d.isShowing());Button old=d.getButton(-1);
        ctl.pause();assertFalse(d.isShowing());assertFalse(shown(p).contains("Alpha"));ctl.resume();old.performClick();
        Shadows.shadowOf(android.os.Looper.getMainLooper()).idle();assertEquals(orig,raw());assertTrue(shown(p).contains("Alpha"));secure();
    }
    @Test public void editDuringOtherCommit()throws Exception{
        fixture2();View p=enter("@akun");row(p,"Toko Alpha");tap(p,"Ubah profil toko");
        find(p,EditText.class).get(0).setText("Toko Gamma");
        AkunToko book=AkunToko.open(key,raw());Store s=book.stores.get(1);
        String current=book.replace(s,s.profile("Toko Baru","","")).seal(key);assertTrue(store(a).edit().putString(KEY,current).commit());
        tap(p,"Simpan toko");assertEquals(current,raw());assertTrue(shown(p).contains("tidak terverifikasi"));
        p=panel(a,"Akun toko");assertTrue(shown(p).contains("Toko Baru"));assertFalse(shown(p).contains("Toko Gamma"));
    }
    @Test public void differentSyntheticKeyRefusesBook()throws Exception{
        fixture2();String orig=raw();put("dek330",new byte[32]);View p=enter("@akun");
        assertTrue(shown(p).contains("Catatan tidak bisa dibaca"));assertFalse(shown(p).contains("Toko Beta"));
        assertFalse(shown(p).contains("Tambah toko"));tap(p,"Periksa ulang");assertEquals(orig,raw());
    }
    @Test public void isolatedStoreRemovalDoesNotTouchOldSettings()throws Exception{
        fixture2();String original=Profil361.seal(key,"Toko Umum","toko@example.org","");
        store(a).edit().putString(Profil361.KEY,original).commit();
        View p=enter("@akun");row(p,"Toko Alpha");tap(p,"Ubah profil toko");tap(p,"Hapus toko");dialog(-1);
        assertFalse(shown(p).contains("Alpha"));assertTrue(shown(p).contains("Beta"));
        AkunToko b=AkunToko.open(key,raw());assertEquals(1,b.stores.size());assertEquals("Toko Beta",b.stores.get(0).name);
        assertEquals(1,b.stores.get(0).accounts.size());assertEquals(original,store(a).getString(Profil361.KEY,""));
    }
    @Test public void editedAccountForcesNewCheck()throws Exception{
        fixture2();View p=enter("@akun");row(p,"Toko Alpha");row(p,"Shopee Affiliate · Etalase");tap(p,"Ubah akun dan akses");
        find(p,EditText.class).get(0).setText("Toko Pusat");tap(p,"Simpan akun");
        assertTrue(shown(p).contains("Belum dikonfirmasi"));assertEquals(0,AkunToko.open(key,raw()).stores.get(0).accounts.get(0).checked);
        assertFalse(raw().contains("Toko Pusat"));assertTrue(shown(p).contains("Ayu · Admin"));
    }
    @Test public void noSecretsInComposerOrPrefs()throws Exception{
        fixture2();String orig=raw();View p=enter("@akun DemoRahasiaUji");
        assertTrue(shown(p).contains("Tambah toko"));assertFalse(shown(p).contains("DemoRahasiaUji"));
        ctl.pause();String all=store(a).getAll().toString();assertFalse(all.contains("DemoRahasiaUji"));assertFalse(all.contains("Toko Alpha"));
        assertFalse(all.contains("Toko Beta"));assertFalse(all.contains("Etalase"));assertEquals(orig,raw());ctl.resume();
    }
    @Test public void multipleBackgroundCycles()throws Exception{
        fixture2();View p=enter("@akun");String orig=raw();
        for(int i=0;i<10;i++){
            row(p,"Toko Alpha");row(p,"Shopee Affiliate · Etalase");assertTrue(shown(p).contains("Ayu · Admin"));
            ctl.pause();assertNull(read(a,"toko6"));assertFalse(shown(p).contains("Ayu"));ctl.resume();
            assertEquals(orig,raw());assertTrue(shown(p).contains("Toko Beta"));secure();
        }
    }
}
