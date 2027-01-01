package id.rusaai.ondevice;

import android.content.Context;
import android.graphics.Typeface;
import android.text.Editable;
import android.text.InputType;
import android.text.TextWatcher;
import android.view.View;
import android.view.inputmethod.EditorInfo;
import android.view.inputmethod.InputMethodManager;
import android.widget.*;
import java.util.function.BooleanSupplier;

/** Private worksheet; owner clears it on navigation, lock or background. */
final class PanelRumus extends LinearLayout {
    private final int ink,muted;
    private final BooleanSupplier active;
    private final Spinner selector;
    private final EditText source;
    private final LinearLayout fields;
    private final TextView result,notice;
    private final Button calculate;
    private RumusBisnis formula;
    private EditText[] inputs=new EditText[0];

    PanelRumus(Context c,RumusBisnis first,int ink,int muted,BooleanSupplier active){
        super(c);
        this.ink=ink;this.muted=muted;this.active=active;
        setOrientation(VERTICAL);setSaveEnabled(false);
        setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
        source=input("Soal bisnis (opsional)",true);
        source.setSingleLine(false);source.setMinLines(2);source.setMaxLines(5);
        source.setHint("Tulis soal tanpa pilihan jawaban. Jangan isi data pribadi.");
        addView(source);
        addView(button("Baca angka dari soal",this::readDraft));
        notice=label("Atau pilih rumus dan isi sendiri. Tidak memakai AI atau jaringan.",false);
        selector=new Spinner(c,Spinner.MODE_DIALOG);
        selector.setContentDescription("Pilih rumus bisnis");
        selector.setMinimumHeight(dp(52));selector.setSaveEnabled(false);
        selector.setAdapter(new ArrayAdapter<>(c,android.R.layout.simple_spinner_dropdown_item,RumusBisnis.values()));
        selector.setSelection(first.ordinal());
        addView(selector);
        fields=new LinearLayout(c);fields.setOrientation(VERTICAL);addView(fields);
        calculate=button("Hitung dari isian",this::calculate);addView(calculate);
        addView(button("Bersihkan semua",this::clear));
        result=label("",true);
        result.setAccessibilityLiveRegion(ACCESSIBILITY_LIVE_REGION_POLITE);
        result.setTextIsSelectable(false);
        label("Gunakan rupiah bulat tanpa titik. Persen boleh memakai koma. Batas ROAS impas dibulatkan ke atas. Periksa semua isian. Tidak ada transaksi yang dijalankan.",false);
        choose(first,null);
        source.addTextChangedListener(watch(()->{
            // A new question invalidates both suggested and manually adjusted operands.
            for(EditText e:inputs)if(e.length()!=0)e.setText("");
            result.setText("");
            notice.setText("Soal berubah. Isian lama dihapus. Baca lagi atau isi sendiri.");
        }));
        selector.setOnItemSelectedListener(new AdapterView.OnItemSelectedListener(){
            public void onNothingSelected(AdapterView<?> p){}
            public void onItemSelected(AdapterView<?> p,View v,int pos,long id){
                if(pos!=selector.getSelectedItemPosition())return;
                RumusBisnis r=RumusBisnis.values()[pos];
                if(formula!=r)choose(r,null);
            }
        });
    }

    private int dp(int n){return Math.round(n*getResources().getDisplayMetrics().density);}
    private TextView label(String s,boolean strong){
        TextView t=new TextView(getContext());t.setText(s);t.setSaveEnabled(false);
        t.setTextColor(strong?ink:muted);t.setTextSize(strong?16:14);
        if(strong)t.setTypeface(Typeface.DEFAULT_BOLD);
        t.setPadding(0,dp(8),0,dp(6));addView(t);return t;
    }
    private EditText input(String name,boolean decimal){
        EditText e=new EditText(getContext());e.setSaveEnabled(false);e.setContentDescription(name);
        e.setTextColor(ink);e.setHintTextColor(muted);e.setMinHeight(dp(48));e.setTextSize(16);
        e.setImeOptions(EditorInfo.IME_FLAG_NO_PERSONALIZED_LEARNING);
        e.setImportantForAutofill(View.IMPORTANT_FOR_AUTOFILL_NO_EXCLUDE_DESCENDANTS);
        e.setInputType(InputType.TYPE_CLASS_TEXT|InputType.TYPE_TEXT_FLAG_NO_SUGGESTIONS);
        if(!decimal)e.setRawInputType(InputType.TYPE_CLASS_NUMBER);
        return e;
    }
    private Button button(String name,Runnable action){
        Button b=new Button(getContext());b.setText(name);b.setAllCaps(false);b.setTextColor(ink);
        b.setMinHeight(dp(48));b.setFilterTouchesWhenObscured(true);
        b.setOnClickListener(v->{if(active.getAsBoolean())action.run();});return b;
    }
    private static TextWatcher watch(Runnable action){
        return new TextWatcher(){
            public void beforeTextChanged(CharSequence s,int a,int b,int c){}
            public void onTextChanged(CharSequence s,int a,int b,int c){}
            public void afterTextChanged(Editable s){action.run();}
        };
    }
    private void choose(RumusBisnis r,String[] data){
        for(EditText e:inputs)e.setText("");
        fields.removeAllViews();formula=r;
        selector.setSelection(r.ordinal());result.setText("");
        notice.setText(data!=null?"Usulan saja. Cocokkan rumus dan tiap nilai dengan soal sebelum menghitung."
            :"Isi semua kolom. Untuk nol, tulis 0. Jangan menebak data yang tidak ada.");
        inputs=new EditText[r.size()];
        for(int i=0;i<inputs.length;i++){
            String name=r.field(i);
            TextView label=new TextView(getContext());label.setText(name);label.setTextColor(ink);label.setTextSize(15);
            label.setPadding(0,dp(9),0,0);fields.addView(label);
            EditText e=input(name,r.percent(i));e.setSingleLine(true);
            e.setHint(r.percent(i)?"0–100":name.startsWith("Tanggal")?"TTTTBBHH atau hari di bulan yang sama":"Angka bulat");
            if(data!=null)e.setText(data[i]);
            e.addTextChangedListener(watch(()->result.setText("")));
            inputs[i]=e;fields.addView(e);
        }
    }
    void prefill(String command){
        if(!active.getAsBoolean())return;
        clear();
        if(command==null||Bisnis361.calculator(command)<0)return;
        String text=Bisnis361.argument(command);
        if(text.isEmpty()){notice.setText("Pilih rumus dan isi kolom, atau tempel soal bisnis.");return;}
        if(text.length()>600){notice.setText("Soal terlalu panjang. Gunakan maksimal 600 karakter.");return;}
        if(!text.isEmpty()){
            source.setText(text);
            readDraft();
        }
    }
    private void readDraft(){
        if(source.length()>600){
            choose(formula,null);
            notice.setText("Soal terlalu panjang. Gunakan maksimal 600 karakter.");
            return;
        }
        try{
            UsulRumus d=UsulRumus.baca(source.getText().toString());
            choose(d.rumus,d.isi);
        }catch(IllegalArgumentException e){
            choose(formula,null);
            notice.setText(e.getMessage());
        }
    }
    private void calculate(){
        if(selector.getSelectedItemPosition()!=formula.ordinal()){result.setText("Pilih ulang rumus.");return;}
        String[] data=new String[inputs.length];
        for(int i=0;i<data.length;i++)data[i]=inputs[i].getText().toString();
        try{result.setText(formula.hitung(data).show());}
        catch(IllegalArgumentException e){result.setText("Periksa data: "+e.getMessage());}
        InputMethodManager im=(InputMethodManager)getContext().getSystemService(Context.INPUT_METHOD_SERVICE);
        if(im!=null)im.hideSoftInputFromWindow(getWindowToken(),0);
        result.post(()->{if(active.getAsBoolean())result.requestRectangleOnScreen(
            new android.graphics.Rect(0,0,result.getWidth(),result.getHeight()),true);});
    }
    void clear(){
        source.setText("");
        for(EditText e:inputs)e.setText("");
        result.setText("");notice.setText("Data dibersihkan.");
        clearFocus();
    }
    @Override protected void onDetachedFromWindow(){clear();super.onDetachedFromWindow();}
}
