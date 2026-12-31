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
@Config(sdk={26,35},qualifiers="w360dp-h720dp-mdpi")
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
}
