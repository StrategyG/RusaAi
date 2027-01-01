package id.rusaai.ondevice;

import android.app.Activity;
import android.view.View;
import android.view.ViewGroup;
import android.widget.*;
import java.util.*;
import java.util.concurrent.atomic.AtomicBoolean;
import org.junit.Test;
import org.junit.runner.RunWith;
import org.robolectric.Robolectric;
import org.robolectric.RobolectricTestRunner;
import org.robolectric.android.controller.ActivityController;
import org.robolectric.annotation.Config;
import static org.junit.Assert.*;

@RunWith(RobolectricTestRunner.class)
@Config(sdk={26,30,33,35},qualifiers="w360dp-h720dp-mdpi")
public class PanelRumusTest {
    static <T extends View> List<T> find(View v,Class<T> type){
        List<T> out=new ArrayList<>();
        if(type.isInstance(v))out.add(type.cast(v));
        if(v instanceof ViewGroup){
            ViewGroup g=(ViewGroup)v;
            for(int i=0;i<g.getChildCount();i++)out.addAll(find(g.getChildAt(i),type));
        }
        return out;
    }
    static boolean text(View v,String s){
        for(TextView t:find(v,TextView.class))if(t.getText().toString().contains(s))return true;
        return false;
    }
    static void tap(View root,String s){
        for(Button b:find(root,Button.class))if(b.getText().toString().equals(s)){
            assertTrue(b.performClick());return;
        }
        fail(s);
    }
    static PanelRumus panel(Activity a,AtomicBoolean enabled){
        PanelRumus v=new PanelRumus(a,RumusBisnis.MARGIN,0xff111111,0xff555555,enabled::get);
        a.setContentView(v);return v;
    }
    @Test public void manualMarginAndInvalidation(){
        try(ActivityController<Activity> c=Robolectric.buildActivity(Activity.class).setup()){
            AtomicBoolean enabled=new AtomicBoolean(true);
            PanelRumus v=panel(c.get(),enabled);
            List<EditText> fields=find(v,EditText.class);
            assertEquals(5,fields.size());
            for(EditText field:fields)assertFalse(field.isSaveEnabled());
            String[] data={"1000000","15","10","612000"};
            for(int i=0;i<data.length;i++)fields.get(i+1).setText(data[i]);
            tap(v,"Hitung dari isian");
            assertTrue(text(v,"20%")&&text(v,"25%")&&text(v,"Rp765.000"));
            fields.get(2).setText("10");assertFalse(text(v,"Rp765.000"));
            enabled.set(false);tap(v,"Hitung dari isian");assertFalse(text(v,"Harga akhir Rp"));
            v.clear();for(EditText e:fields)assertEquals(0,e.length());
        }
    }
    @Test public void draftReviewAndClear(){
        try(ActivityController<Activity> c=Robolectric.buildActivity(Activity.class).setup()){
            PanelRumus v=panel(c.get(),new AtomicBoolean(true));
            EditText source=find(v,EditText.class).get(0);
            source.setText("Uji dua kelompok sama besar: 320 order dengan mitra dan 240 tanpa mitra. Kontribusi sebelum komisi Rp35 ribu. Tarif Rp10 ribu untuk seluruh order.");
            tap(v,"Baca angka dari soal");
            assertTrue(text(v,"Usulan saja"));assertFalse(text(v,"−Rp400.000"));
            tap(v,"Hitung dari isian");assertTrue(text(v,"−Rp400.000"));
            source.setText("Pendapatan tidak diketahui.");
            assertFalse(text(v,"−Rp400.000"));
            tap(v,"Baca angka dari soal");assertTrue(text(v,"manual"));
            for(EditText e:find(v,EditText.class))if(e!=source)assertEquals(0,e.length());
            c.get().setContentView(new TextView(c.get()));assertEquals(0,source.length());
        }
    }
    @Test public void sendFromChatAndBackground() throws Exception {
        try(ActivityController<MainActivity> c=Robolectric.buildActivity(MainActivity.class).setup()){
            MainActivity app=c.get();
            java.lang.reflect.Field input=MainActivity.class.getDeclaredField("input");
            input.setAccessible(true);
            EditText composer=(EditText)input.get(app);
            composer.setText("@presisi Harga daftar Rp1.000.000 dipotong 15%, lalu 10% dari sisa. Biaya barang Rp612.000. Margin?");
            java.lang.reflect.Method send=MainActivity.class.getDeclaredMethod("onSend");
            send.setAccessible(true);send.invoke(app);
            assertEquals(0,composer.length());
            View root=app.getWindow().getDecorView();
            assertTrue((app.getWindow().getAttributes().flags&android.view.WindowManager.LayoutParams.FLAG_SECURE)!=0);
            List<PanelRumus> panel=find(root,PanelRumus.class);
            assertEquals(1,panel.size());
            PanelRumus calc=panel.get(0);
            assertTrue(text(calc,"Usulan saja"));
            tap(calc,"Hitung dari isian");
            assertTrue(text(calc,"Harga akhir Rp765.000"));
            c.pause();
            for(EditText field:find(calc,EditText.class))assertEquals(0,field.length());
            assertFalse(text(calc,"Rp765.000"));
        }
    }

    @Test public void changeQuestionInvalidatesManualAndOverlongDraft(){
        try(ActivityController<Activity> c=Robolectric.buildActivity(Activity.class).setup()){
            PanelRumus v=panel(c.get(),new AtomicBoolean(true));
            List<EditText> e=find(v,EditText.class);
            String[] x={"100000","0","0","75000"};
            for(int i=0;i<x.length;i++)e.get(i+1).setText(x[i]);
            tap(v,"Hitung dari isian");
            assertTrue(text(v,"25%"));
            e.get(0).setText("Data periode lain");
            for(int i=1;i<e.size();i++)assertEquals(0,e.get(i).length());
            assertFalse(text(v,"25%"));
            v.prefill("@presisi Harga jual bersih Rp100.000, HPP Rp75.000. Margin?");
            assertTrue(text(v,"Usulan saja"));
            tap(v,"Hitung dari isian");assertTrue(text(v,"25%"));
            v.prefill("@presisi "+new String(new char[601]).replace('\0','X'));
            assertTrue(text(v,"600 karakter"));
            for(EditText t:find(v,EditText.class))assertEquals(0,t.length());
            assertFalse(text(v,"25%"));
        }
    }
    @Test public void rejectAmbiguityAndRetryLocally(){
        try(ActivityController<Activity> c=Robolectric.buildActivity(Activity.class).setup()){
            PanelRumus v=panel(c.get(),new AtomicBoolean(true));
            v.prefill("@presisi Harga daftar 1 juta dolar dipotong 15%, lalu 10% dari sisa. Biaya barang Rp612.000. Margin?");
            assertTrue(text(v,"manual"));
            List<EditText> fields=find(v,EditText.class);
            for(int i=1;i<fields.size();i++)assertEquals(0,fields.get(i).length());
            fields.get(0).setText("Harga daftar 1 jt dipotong 15 persen, lalu 10 persen dari sisa. Biaya barang 612 rb. Margin?");
            tap(v,"Baca angka dari soal");assertTrue(text(v,"Usulan saja"));
            assertFalse(text(v,"Rp765.000"));
            tap(v,"Hitung dari isian");assertTrue(text(v,"Rp765.000"));
            tap(v,"Bersihkan semua");
            for(EditText t:find(v,EditText.class))assertEquals(0,t.length());
            assertFalse(text(v,"Rp765.000"));
        }
    }
    @Test public void marketingFloorAndDeniedOperation(){
        try(ActivityController<Activity> c=Robolectric.buildActivity(Activity.class).setup()){
            AtomicBoolean active=new AtomicBoolean(true);
            PanelRumus v=new PanelRumus(c.get(),RumusBisnis.ROAS,0xff111111,0xff555555,active::get);
            c.get().setContentView(v);
            List<EditText> e=find(v,EditText.class);
            e.get(1).setText("1000000");e.get(2).setText("1000000");e.get(3).setText("30");
            active.set(false);tap(v,"Hitung dari isian");assertFalse(text(v,"3,34×"));
            active.set(true);tap(v,"Hitung dari isian");assertTrue(text(v,"3,34×"));
            e.get(3).setText("0");tap(v,"Hitung dari isian");
            assertTrue(text(v,"Periksa data"));assertFalse(text(v,"3,34×"));
        }
    }
    @Test public void fullwidthAliasChatNoPersistentDraft()throws Exception{
        try(ActivityController<MainActivity> c=Robolectric.buildActivity(MainActivity.class).setup()){
            MainActivity app=c.get();
            java.lang.reflect.Field input=MainActivity.class.getDeclaredField("input");
            input.setAccessible(true);EditText box=(EditText)input.get(app);
            box.setText("\u00a0＠ｐｒｅｓｉｓｉ\u00a0HPP Rp75.000, harga jual bersih Rp100.000. Margin?");
            java.lang.reflect.Method send=MainActivity.class.getDeclaredMethod("onSend");
            send.setAccessible(true);send.invoke(app);
            View root=app.getWindow().getDecorView();
            assertEquals(0,box.length());
            assertTrue((app.getWindow().getAttributes().flags&android.view.WindowManager.LayoutParams.FLAG_SECURE)!=0);
            assertEquals(1,find(root,PanelRumus.class).size());
            PanelRumus v=find(root,PanelRumus.class).get(0);
            assertTrue(text(v,"Usulan saja"));tap(v,"Hitung dari isian");
            assertTrue(text(v,"25%"));
            c.pause();
            for(EditText field:find(v,EditText.class))assertEquals(0,field.length());
            java.lang.reflect.Method prefs=MainActivity.class.getDeclaredMethod("dashPrefs");
            prefs.setAccessible(true);
            android.content.SharedPreferences p=(android.content.SharedPreferences)prefs.invoke(app);
            assertFalse(p.contains("draf_chat"));
        }
    }


    @Test public void ordinaryDraftSurvivesAndPrivateDraftIsNotRestored() throws Exception {
        try(ActivityController<MainActivity> c=Robolectric.buildActivity(MainActivity.class).setup()){
            MainActivity app=c.get();
            java.lang.reflect.Field input=MainActivity.class.getDeclaredField("input");
            input.setAccessible(true);
            EditText box=(EditText)input.get(app);
            java.lang.reflect.Method prefs=MainActivity.class.getDeclaredMethod("dashPrefs");
            prefs.setAccessible(true);
            android.content.SharedPreferences p=(android.content.SharedPreferences)prefs.invoke(app);
            box.setText("catatan biasa");c.pause();
            assertEquals("catatan biasa",p.getString("draf_chat",""));
            c.resume();box.setText("@presisi Harga jual bersih Rp500.000");
            assertFalse(p.contains("draf_chat"));
            c.pause();
            assertEquals(0,box.length());assertFalse(p.contains("draf_chat"));
            c.resume();
            p.edit().putString("draf_chat","@affiliate data contoh").commit();
            java.lang.reflect.Method restore=MainActivity.class.getDeclaredMethod("restoreDraftCart");
            restore.setAccessible(true);restore.invoke(app);
            assertEquals(0,box.length());assertFalse(p.contains("draf_chat"));
            box.setText("biasa");box.setText("");assertFalse(p.contains("draf_chat"));
        }
    }
}
