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
public class QcRc3 {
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
  @Test public void temporary()throws Exception{
    try(ActivityController<MainActivity> ctl=open()){
      MainActivity a=ctl.get();seed(a,1);
      Method m=MainActivity.class.getDeclaredMethod("masukChatSementara339");m.setAccessible(true);m.invoke(a);
      assertTrue((boolean)read(a,"chatSementara339"));
      m=MainActivity.class.getDeclaredMethod("dispatchPrompt",String.class);m.setAccessible(true);
      for(String x:new String[]{S,"@pustaka contoh"}){assertEquals(true,m.invoke(a,x));assertNull(read(a,"pdf361"));}
      assertEquals(1,new JSONArray(raw(a)).length());note("temporary chat: no PDF panel");
    }
  }
  @Test public void haltRemote()throws Exception{
     try(ActivityController<MainActivity> ctl=open()){
      MainActivity a=ctl.get();assertTrue(store(a).edit().putBoolean("agen_jeda_332",true).commit());
      View v=send(a,S);tap(v,"Baca daftar PDF di Drive");assertTrue(shown(v).contains("Koneksi luar dinonaktifkan"));
      assertEquals("[]",raw(a));note("global pause blocks Drive");
     }
  }
  @Test public void privateScreen()throws Exception{
    try(ActivityController<MainActivity> ctl=open()){
      MainActivity a=ctl.get();View v=send(a,S);
      assertTrue((a.getWindow().getAttributes().flags&WindowManager.LayoutParams.FLAG_SECURE)!=0);
      for(EditText e:find(v,EditText.class)){assertFalse(e.isSaveEnabled());assertEquals(2,e.getImportantForAutofill());}
      assertTrue(shown(v).contains("IndoPustaka_123"));ctl.pause();assertFalse(shown(v).contains("IndoPustaka_123"));
      ctl.resume();assertFalse(shown(v).contains("IndoPustaka_123"));assertFalse(raw(a).contains("IndoPustaka"));
      note("secure window; paused preview cleared");
    }
  }
  @Test public void cancelWhileQueued()throws Exception{
    try(ActivityController<MainActivity> ctl=open()){
      MainActivity a=ctl.get();View v=send(a,"@pustaka");
      final CountDownLatch latch=new CountDownLatch(1);
      ((ExecutorService)read(a,"risetExec")).submit(()->{try{latch.await(10,TimeUnit.SECONDS);}catch(Exception ignore){}});
      try{inject(a,"catatan");tap(v,"Batalkan");}finally{latch.countDown();}
      waitUI(a);assertTrue(shown(v).contains("Dibatalkan"));assertFalse(shown(v).contains("Simpan teks di HP"));
      assertEquals("[]",raw(a));note("cancel queued import; no late preview");
    }
  }
  @Test public void protectedAndInvalidFiles()throws Exception{
    try(ActivityController<MainActivity> ctl=open()){
      MainActivity a=ctl.get();seed(a,1);String old=raw(a);View v=send(a,"@pustaka");
      for(String f:new String[]{"kosong","kunci","putus","palsu","berlebih"}){
        inject(a,f);waitUI(a);String t=shown(v);assertFalse(f,t.contains("Simpan teks di HP"));
        assertEquals(old,raw(a));assertTrue(f,t.contains("Tidak bisa membaca")||t.contains("Bukan PDF")||t.contains("1–80 halaman")||t.contains("Tidak ada teks")||t.contains("dilindungi"));
      }note("blank, password, incomplete, HTML, 81 pages: old data preserved");
    }
  }
  @Test public void eightyPages()throws Exception{
    try(ActivityController<MainActivity> ctl=open()){
      MainActivity a=ctl.get();View v=send(a,"@pustaka");inject(a,"lolos");waitUI(a);
      assertTrue(shown(v).contains("80/80"));tap(v,"Simpan teks di HP");
      v=send(a,"@pustaka PRODUK");assertTrue(shown(v).contains("80 halaman cocok"));assertTrue(shown(v).contains("20 pertama"));
      long count=find(v,Button.class).stream().filter(t->t.getText().toString().equals("Baca halaman")).count();
      assertEquals(20L,count);v=send(a,"@pustaka kode080");tap(v,"Baca halaman");
      assertTrue(shown(v).contains("Halaman 80 dari 80"));tap(v,"Halaman sebelumnya");assertTrue(shown(v).contains("Kode079"));
      tap(v,"Halaman berikutnya");assertTrue(shown(v).contains("Kode080"));note("80-page limit, casefold, 20 previews, last/previous/next page");
    }
  }
  @Test public void threePages()throws Exception{
    try(ActivityController<MainActivity> ctl=open()){
      MainActivity a=ctl.get();View v=send(a,"@pustaka");inject(a,"catatan");waitUI(a);
      assertTrue(shown(v).contains("2/3"));assertTrue(shown(v).contains("Halaman 2"));tap(v,"Simpan teks di HP");
      String b=raw(a);tap(v,"Baca halaman");assertTrue(shown(v).contains("Tidak ada teks pada halaman ini"));
      tap(v,"Daftar dokumen");tap(v,"Hapus dari pustaka");android.app.AlertDialog alert=org.robolectric.shadows.ShadowAlertDialog.getLatestAlertDialog();
      assertNotNull(alert);assertTrue(alert.getButton(android.content.DialogInterface.BUTTON_NEGATIVE).performClick());Shadows.shadowOf(Looper.getMainLooper()).idle();
      assertEquals(b,raw(a));note("blank first page; deletion cancelled");
    }
  }
  @Test public void fullLibrary()throws Exception{
    try(ActivityController<MainActivity> ctl=open()){
      MainActivity a=ctl.get();seed(a,11);View v=send(a,"@pustaka");inject(a,"catatan");waitUI(a);
      tap(v,"Simpan teks di HP");assertEquals(12,new JSONArray(raw(a)).length());
      String old=raw(a);inject(a,"lolos");waitUI(a);tap(v,"Simpan teks di HP");assertEquals(old,raw(a));
      assertTrue(shown(v).contains("Belum terverifikasi"));note("12 accepted, 13 not saved, no loss of old data");
    }
  }
  @Test public void unreadableStore()throws Exception{
    try(ActivityController<MainActivity> ctl=open()){
      MainActivity a=ctl.get();assertTrue(store(a).edit().putString(PustakaPdf.KEY,"{").commit());
      View v=send(a,"@pustaka");assertTrue(shown(v).contains("Data lama tidak ditimpa"));
      inject(a,"catatan");waitUI(a);tap(v,"Simpan teks di HP");assertEquals("{",raw(a));assertTrue(shown(v).contains("Gagal menyimpan"));
      note("unreadable library preserved");
    }
  }
  @Test public void folderRows()throws Exception{
    StringBuilder s=new StringBuilder("<table><tr data-id='Folder12345'><td aria-label='bukan.mp4'>a</td></tr>");
    for(int i=0;i<35;i++)s.append("<tr data-id='SatuDokumen"+i+"'><td aria-label='Buku"+i+".PDF PDF'>txt</td></tr>".repeat(2));
    List<PustakaPdf.Source> rows=PustakaPdf.list(s.append("</table>").toString().getBytes("UTF-8"));
    assertEquals(25,rows.size());assertEquals("Buku24.PDF",rows.get(24).name);
    for(int i=0;i<25;i++)assertEquals("SatuDokumen"+i,rows.get(i).id);
    note("duplicate folder rows, video ignored, 25 max");
  }
  @Test public void exactSize()throws Exception{
    int lim=16*1024*1024;byte[] b=new byte[lim+1];
    assertEquals(lim,PustakaPdf.bounded(new ByteArrayInputStream(b,0,lim),lim,()->true).length);
    try{PustakaPdf.bounded(new ByteArrayInputStream(b),lim,()->true);fail();}catch(PustakaPdf.Problem expected){}
    note("16 MiB stream accepted, one extra byte blocked");
  }
  @Test public void editsRequireReview()throws Exception {
    try(ActivityController<MainActivity> ctl=open()){
      MainActivity a=ctl.get();View v=send(a,S);EditText input=find(v,EditText.class).get(0);
      assertEquals(S,input.getText().toString());input.setText(S+"ABC");
      for(Button b:find(v,Button.class))if(b.getText().toString().equals("Baca daftar PDF di Drive"))
        assertFalse("After editing folder URL the earlier approval button is still active",b.isEnabled());
      note("changed destination requires re-review");
    }
  }
}

