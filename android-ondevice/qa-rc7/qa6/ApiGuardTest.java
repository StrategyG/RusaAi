package id.rusaai.ondevice;
import android.os.*;
import android.widget.*;
import android.view.*;
import java.io.*;
import java.lang.reflect.*;
import static id.rusaai.ondevice.DriveTest.*;
import static org.junit.Assert.*;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.*;
import org.robolectric.annotation.Config;
import org.robolectric.android.controller.ActivityController;

@RunWith(RobolectricTestRunner.class)
@Config(sdk={26,27},qualifiers="w360dp-h720dp-mdpi")
public class ApiGuardTest {
 @Test public void oldDeviceRejectsBeforeLoadAndSeesTools()throws Exception{
  try(ActivityController<MainActivity> ctl=Robolectric.buildActivity(MainActivity.class).setup()){
   MainActivity a=ctl.get();
   Method m=MainActivity.class.getDeclaredMethod("showPage",String.class);m.setAccessible(true);m.invoke(a,"Chat");
   String q="Balas dengan satu kata Halo";
   EditText input=(EditText)read(a,"input"); Button b=(Button)read(a,"sendBtn");
   for(int i=0;i<2;i++){
     input.setText(q);assertTrue(b.isEnabled());assertTrue(b.performClick());
     Shadows.shadowOf(Looper.getMainLooper()).idle();
     assertEquals(q,input.getText().toString());
     assertTrue(((TextView)read(a,"meta")).getText().toString().contains("Android 9"));
     assertFalse((boolean)read(a,"chatLocalBusy"));assertFalse((boolean)read(a,"modelMemuat"));
     assertFalse((boolean)read(a,"generating"));assertNull(read(a,"llm"));
     assertEquals("",read(a,"pendingChatQ"));
     assertFalse(new File(a.getFilesDir(),"qwen25-05b-q8.task").exists());
   }
   input.setText("@hitung 123+456");assertTrue(b.performClick());
   Shadows.shadowOf(Looper.getMainLooper()).idle();
   assertTrue(shown((View)read(a,"chatBox")).contains("579"));
   View v=send(a,"@pustaka kosongxyz");assertTrue(shown(v).contains("Tidak ada kutipan"));
   System.out.println("API "+Build.VERSION.SDK_INT+": 2 blocks before initialization, draft retained, @hitung and @pustaka available");
  }
 }
 @Test public void loadingAndCancel()throws Exception{
  assertTrue(Logic.indikatorChatQc(true,false,42,42,null).contains("Pesan Anda menunggu"));
  assertFalse(Logic.indikatorChatQc(true,false,42,42,null).contains("menulis"));
  assertTrue(Logic.indikatorChatQc(true,false,-1,43,null).contains("menulis"));
  assertFalse(Logic.indikatorChatQc(false,false,-1,44,null).contains("menulis"));
  assertTrue(Logic.alasanMesinLokal(28).isEmpty());assertTrue(Logic.alasanMesinLokal(35).isEmpty());
 }
}
