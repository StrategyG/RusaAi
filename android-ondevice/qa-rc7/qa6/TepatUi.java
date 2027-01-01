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
public class TepatUi {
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
    void sendExact(String s)throws Exception {
        Method m=MainActivity.class.getDeclaredMethod("showPage",String.class);
        m.setAccessible(true);m.invoke(a,"Chat");
        EditText field=(EditText)read(a,"input");field.setText(s);
        assertTrue(((Button)read(a,"sendBtn")).performClick());assertEquals("",field.getText().toString());
        AlertDialog d=(AlertDialog)read(a,"hasilTepat7");assertTrue(d.isShowing());
        assertTrue((d.getWindow().getAttributes().flags&WindowManager.LayoutParams.FLAG_SECURE)!=0);
        assertFalse(store(a).getAll().toString().contains(s));
    }
    String content()throws Exception{return ((TextView)read(a,"teksTepat7")).getText().toString();}
    @Test public void noLookUp()throws Exception{
        fixture2();String before=raw();sendExact("@tepat siapa admin toko saya?");
        assertTrue(content().contains("@akun"));assertFalse(content().contains("Ayu"));
        assertNull(read(a,"toko6"));assertEquals(before,raw());
    }
    @Test public void correctField()throws Exception{
        sendExact("@tepat ambil warna | nama: Pewarna; warna: hijau");
        assertTrue(content().startsWith("hijau\n"));assertFalse(content().contains("Pewarna"));
    }
    @Test public void duplicateField()throws Exception{
        sendExact("@tepat ambil unit | unit: 113; UNIT: 431");assertTrue(content().contains("ganda"));assertFalse(content().contains("113"));
    }
    @Test public void checkMissing()throws Exception{
        sendExact("@tepat cek warna, harga | warna: merah; jumlah: 0");assertTrue(content().contains("Perlu diisi: harga."));
    }
    @Test public void draftTemplate()throws Exception{
        sendExact("@tepat draf | ukuran | topi | Kamis");
        assertTrue(content().startsWith("Mohon konfirmasi ukuran topi untuk Kamis. Terima kasih."));
    }
    @Test public void noPlainEntryAfterPause()throws Exception{
        sendExact("@tepat ambil toko | toko: CanaryDemo");
        TextView old=(TextView)read(a,"teksTepat7");assertTrue(content().contains("CanaryDemo"));
        AlertDialog dialog=(AlertDialog)read(a,"hasilTepat7");
        ctl.pause();assertEquals("",old.getText().toString());assertFalse(dialog.isShowing());
        assertNull(read(a,"teksTepat7"));assertFalse(store(a).getAll().toString().contains("CanaryDemo"));ctl.resume();
    }
    @Test public void rejectSecretShape()throws Exception{
        sendExact("@tepat ambil otp | otp: 211111");assertFalse(content().contains("211111"));assertTrue(content().contains("Jangan masukkan"));
    }
    @Test public void rejectAmbiguous()throws Exception{
        sendExact("@tepat jangan hapus akun, cek margin saja");assertTrue(content().contains("Tidak ada tindakan."));
    }
}
