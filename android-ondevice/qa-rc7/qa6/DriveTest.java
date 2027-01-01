package id.rusaai.ondevice;
import android.app.Activity;
import android.content.SharedPreferences;
import android.widget.*;
import android.view.*;
import android.os.*;
import java.util.*;
import java.lang.reflect.*;
import java.net.*;
import java.io.*;
import java.util.concurrent.*;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.*;
import org.robolectric.android.controller.ActivityController;
import org.robolectric.annotation.Config;
import org.json.*;
import static org.junit.Assert.*;
@RunWith(RobolectricTestRunner.class)
@Config(sdk={26,30,33,35},qualifiers="w360dp-h720dp-mdpi")
public class DriveTest {
  static final String LINK=System.getProperty("test.drive.url");
  static <T extends View> List<T> find(View v,Class<T> type){
    List<T> l=new ArrayList<>(); if(type.isInstance(v))l.add(type.cast(v));if(v instanceof ViewGroup){ViewGroup g=(ViewGroup)v;for(int i=0;i<g.getChildCount();i++)l.addAll(find(g.getChildAt(i),type));}return l;}
  static void tap(View v, String s){
    for(Button b:find(v,Button.class))if(b.getText().toString().equals(s)){assertTrue(b.performClick());System.out.println("CLICK "+s);return;}
    fail(s);
  }
  static Object read(MainActivity a,String name)throws Exception{Field f=MainActivity.class.getDeclaredField(name); f.setAccessible(true);return f.get(a);}
  static View panel(MainActivity a,String name)throws Exception{
    Method m=MainActivity.class.getDeclaredMethod("showPanel",String.class);m.setAccessible(true);m.invoke(a,name);return (View)read(a,"pageBox");
  }
  static int requests=0;

  static String shown(View v){
    StringBuilder s=new StringBuilder();
    for(TextView t:find(v,TextView.class))s.append(t.getText().toString()).append(" | ");
    return s.toString();
  }
  static View send(MainActivity a,String q)throws Exception{
    Method m=MainActivity.class.getDeclaredMethod("showPage",String.class);m.setAccessible(true);m.invoke(a,"Chat");
    EditText input=(EditText)read(a,"input");input.setText(q);
    Button b=(Button)read(a,"sendBtn");assertTrue(b.isEnabled());assertTrue(b.performClick());
    assertEquals("",input.getText().toString());assertEquals("Pustaka PDF",read(a,"currentPanel"));
    return (View)read(a,"pageBox");
  }
  static void waitUI(MainActivity a)throws Exception{
    ((ExecutorService)read(a,"risetExec")).submit(()->{}).get(95,TimeUnit.SECONDS);
    Shadows.shadowOf(Looper.getMainLooper()).idle();
  }
  static SharedPreferences store(MainActivity a){return a.getSharedPreferences("rusaai_dash",0);}
  @Test public void importAndSearch()throws Exception{
    System.out.println("API "+Build.VERSION.SDK_INT+" | live test");
    final ProxySelector origin=ProxySelector.getDefault();requests=0;
    try(ActivityController<MainActivity> ctl=Robolectric.buildActivity(MainActivity.class).setup()){
      MainActivity a=ctl.get();
      System.out.println("PACKAGE="+a.getPackageName());
      assertTrue(a.getPackageName().endsWith(".rc160f"));
      List<String> targets=Collections.synchronizedList(new ArrayList<>());
      ProxySelector.setDefault(new ProxySelector(){
        public List<java.net.Proxy> select(URI u){
          if("https".equals(u.getScheme())||"http".equals(u.getScheme())){
            String label=LINK.equals(u.toString())?"EXACT_FOLDER":
              ("drive.usercontent.google.com".equals(u.getHost())?"PDF_DOWNLOAD":"OTHER");
            System.out.println("TARGET="+label);targets.add(label);requests++;
          }
          return origin.select(u);
        }
        public void connectFailed(URI u,SocketAddress ad,IOException e){origin.connectFailed(u,ad,e);}
      });
      View v=send(a,LINK);
      assertEquals(0,requests);assertFalse(shown(v).contains("@hitung"));
      assertFalse(store(a).contains(PustakaPdf.KEY));
      assertFalse(store(a).getString("draf_chat","").contains("drive.google.com"));
      tap(v,"Baca daftar PDF di Drive");waitUI(a);
      assertTrue(shown(v).substring(0,Math.min(shown(v).length(),380)),shown(v).contains(System.getProperty("test.pdf.suffix")));
      assertEquals(Arrays.asList("EXACT_FOLDER"),targets);assertFalse(store(a).contains(PustakaPdf.KEY));
      tap(v,"Baca PDF dari Drive");waitUI(a);
      assertEquals(Arrays.asList("EXACT_FOLDER","PDF_DOWNLOAD"),targets);
      assertFalse(store(a).contains(PustakaPdf.KEY));
      assertTrue(shown(v).substring(0,Math.min(shown(v).length(),300)),shown(v).contains("22/22"));
      System.out.println("PREVIEW=22/22 pages | NO_EARLY_SAVE=true");
      tap(v,"Simpan teks di HP");
      String raw=store(a).getString(PustakaPdf.KEY,"[]");
      JSONArray docs=new JSONArray(raw);assertEquals(1,docs.length());
      JSONObject doc=docs.getJSONObject(0);
      assertEquals(System.getProperty("test.pdf.sha"),doc.getString("sha"));
      assertEquals(22,doc.getInt("read"));assertEquals(22,doc.getJSONArray("pages").length());
      System.out.println("SAVED pages=22 text chars="+doc.getInt("chars")+" | PDF SHA-256 MATCH");
      assertFalse(store(a).getString("pustaka","").contains("JavaScript"));
      ProxySelector.setDefault(new ProxySelector(){
        public List<java.net.Proxy> select(URI u){requests++;throw new AssertionError("Expected offline");}
        public void connectFailed(URI u,SocketAddress ad,IOException e){throw new AssertionError("offline");}
      });
      ctl.recreate();a=ctl.get();assertEquals(raw,store(a).getString(PustakaPdf.KEY,"[]"));
      v=send(a,"@pustaka produk");
      assertTrue(shown(v).contains("Halaman 6"));
      assertTrue(shown(v).toLowerCase(Locale.ROOT).contains("digital"));
      assertTrue(doc.getJSONArray("pages").getString(5).toLowerCase(Locale.ROOT).contains("produk"));
      tap(v,"Baca halaman");assertTrue(shown(v).contains("Teks sumber"));
      v=send(a,"@pustaka zzznosuchmarker");assertTrue(shown(v).contains("Tidak ada kutipan"));
      assertEquals(2,requests);
      System.out.println("RECREATE | QUERY produk PAGE 6 | OPEN PAGE | MISSING TERM ABSTAIN | NO NETWORK");
      panel(a,"Riset");List<EditText> fields=find(v,EditText.class);fields.get(1).setText(LINK);
      tap(v,"Tambah sumber pantauan");assertEquals("Pustaka PDF",read(a,"currentPanel"));
      assertEquals("[]",store(a).getString("riset_sumber","[]"));assertEquals(2,requests);
      System.out.println("RISET routed to consent; no false saved notice.");
    }finally{ProxySelector.setDefault(origin);}
  }

  @Test public void localOnly()throws Exception{
    System.out.println("LOCAL SDK="+Build.VERSION.SDK_INT);
    byte[] b=java.nio.file.Files.readAllBytes(java.nio.file.Paths.get("sample.pdf"));
    try(ActivityController<MainActivity> ctl=Robolectric.buildActivity(MainActivity.class).setup()){
      MainActivity a=ctl.get();View v=send(a,"@pustaka");
      android.net.Uri src=android.net.Uri.parse("content://id.rusaai.fixture/buku.pdf");
      org.robolectric.shadows.ShadowContentResolver resolver=Shadows.shadowOf(a.getContentResolver());
      Method method=MainActivity.class.getDeclaredMethod("bukaUri361",android.net.Uri.class);method.setAccessible(true);
      for(int i=0;i<3;i++){
        resolver.registerInputStream(src,new ByteArrayInputStream(b));
        method.invoke(a,src);waitUI(a);
        if(i==0){tap(v,"Buang pratinjau");assertFalse(store(a).contains(PustakaPdf.KEY));continue;}
        tap(v,"Simpan teks di HP");
        assertEquals(1,new JSONArray(store(a).getString(PustakaPdf.KEY,"[]")).length());
      }
      System.out.println("DISCARD + LOCAL_IMPORT + SAME PDF ONCE");
      v=send(a,"@pustaka produk");assertTrue(shown(v).contains("Halaman 6"));
      ctl.pause();assertFalse(shown(v).contains("Halaman 6"));ctl.resume();
      v=send(a,"@pustaka");tap(v,"Hapus dari pustaka");
      android.app.AlertDialog alert=org.robolectric.shadows.ShadowAlertDialog.getLatestAlertDialog();
      assertNotNull(alert);alert.getButton(android.content.DialogInterface.BUTTON_POSITIVE).performClick();
      Shadows.shadowOf(Looper.getMainLooper()).idle();
      assertEquals("[]",store(a).getString(PustakaPdf.KEY,"[]"));System.out.println("HIDE ON PAUSE + CONFIRMED DELETE");
    }
  }
  @Test public void guards()throws Exception{
    for(String v:new String[]{LINK.replace("https","http"),LINK+"?token=abc",LINK+"#token",LINK+" "+LINK,LINK.replace(".com/",".com.bad/"),LINK.replace(".com/",".com@host/"),"https://example.org/?u="+LINK,"https://drive.google.com/drive/folders/../X",LINK+"%2Ftest"})assertNull(v,PustakaPdf.parse(v));
    assertNotNull(PustakaPdf.parse("Pelajari "+LINK+"?usp=sharing"));
    assertTrue(Logic.kunciSensitif330(PustakaPdf.KEY));
    assertTrue(Privasi360.privateComposer(LINK));assertTrue(Privasi360.privateComposer("@pustaka test"));
    assertTrue(Deterministik353.critical("2-1"));
    try {PustakaPdf.list("<html>Login</html>".getBytes());fail();}catch(PustakaPdf.Problem e){}
    try {PustakaPdf.bounded(new ByteArrayInputStream(new byte[100]),99,()->true);fail();}catch(PustakaPdf.Problem e){}
    try {PustakaPdf.bounded(new ByteArrayInputStream(new byte[100]),100,()->false);fail();}catch(InterruptedIOException e){}
    try {PustakaPdf.extract(RuntimeEnvironment.getApplication(),"<html>Sign in</html>".getBytes(),"x",()->true);fail();}catch(PustakaPdf.Problem e){}
  }
}
