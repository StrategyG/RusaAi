package id.rusaai.ondevice;
import android.content.SharedPreferences;
import android.content.Context;
import android.widget.*;
import android.view.*;
import android.os.*;
import java.util.*;
import java.lang.reflect.*;
import java.net.*;
import java.io.*;
import java.nio.file.*;
import java.util.concurrent.*;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.*;
import org.robolectric.android.controller.ActivityController;
import org.robolectric.annotation.Config;
import org.json.*;
import static org.junit.Assert.*;
import static id.rusaai.ondevice.DriveTest.*;

@RunWith(RobolectricTestRunner.class)
@Config(sdk={26,30,33,35},qualifiers="w360dp-h720dp-mdpi")
public class EditLinkTest {
  static final String S="https://drive.google.com/drive/folders/IndoPustaka_123";
  static void note(String s){ System.out.println("API "+Build.VERSION.SDK_INT+" "+s); }
  static byte[] fixture(String name)throws Exception{return Files.readAllBytes(Paths.get(name+".pdf"));}
  static void inject(MainActivity a,String name)throws Exception {
     android.net.Uri u=android.net.Uri.parse("content://id.rusaai.fixture/"+name+".pdf");
     Shadows.shadowOf(a.getContentResolver()).registerInputStream(u,new ByteArrayInputStream(fixture(name)));
     Method m=MainActivity.class.getDeclaredMethod("bukaUri361",android.net.Uri.class);m.setAccessible(true);m.invoke(a,u);
  }
  static ActivityController<MainActivity> open(){return Robolectric.buildActivity(MainActivity.class).setup();}
  static void seed(MainActivity a,int n)throws Exception{
    JSONArray docs=new JSONArray();for(int i=0;i<n;i++)docs.put(new JSONObject().put("name","Buku"+i).put("read",1).put("sha",String.format("%064x",i)).put("chars",17).put("pages",new JSONArray().put("contoh dokumen "+i)));
    assertTrue(store(a).edit().putString(PustakaPdf.KEY,docs.toString()).commit());
  }
  static String raw(MainActivity a){return store(a).getString(PustakaPdf.KEY,"[]");}
  @Test public void oldClickNoFetch()throws Exception {
    final ProxySelector origin=ProxySelector.getDefault();
    try(ActivityController<MainActivity> ctl=open()){
      MainActivity a=ctl.get();
      List<String> attempted=Collections.synchronizedList(new ArrayList<>());
      ProxySelector.setDefault(new ProxySelector(){
        public List<java.net.Proxy> select(URI u){
          attempted.add(u.toString().equals(S)?"OLD_URL":u.toString().equals(S+"ABC")?"NEW_URL":"OTHER");
          throw new IllegalStateException("local test only: network intentionally disabled");
        }
        public void connectFailed(URI u,SocketAddress ad,IOException e){throw new AssertionError("no traffic expected");}
      });
      View v=send(a,S); Button old=null;
      for(Button b:find(v,Button.class))if(b.getText().toString().equals("Baca daftar PDF di Drive"))old=b;
      assertNotNull(old);find(v,EditText.class).get(0).setText(S+"ABC");
      assertTrue(attempted.isEmpty());
      old.performClick();waitUI(a);
      note("stale tap: "+attempted);assertTrue("Old button must not address earlier folder "+attempted,attempted.isEmpty());
      tap(v,"Tinjau tautan");assertTrue(attempted.isEmpty());
      tap(v,"Baca daftar PDF di Drive");waitUI(a);
      note("after fresh review: "+attempted);assertEquals(Arrays.asList("NEW_URL"),attempted);
      assertEquals("[]",raw(a));
    }finally{ProxySelector.setDefault(origin);}
  }
  @Test public void editBeforeSaving()throws Exception {
    try(ActivityController<MainActivity> ctl=open()){
      MainActivity a=ctl.get();View v=send(a,"@pustaka");inject(a,"catatan");waitUI(a);
      Button old=null; for(Button b:find(v,Button.class))if(b.getText().toString().equals("Simpan teks di HP"))old=b;
      assertNotNull(old);find(v,EditText.class).get(0).setText(S);old.performClick();waitUI(a);
      assertEquals("old preview not saved",0,new JSONArray(raw(a)).length());
      assertFalse(shown(v).contains("Simpan teks di HP"));note("stale save rejected");
    }
  }
}
