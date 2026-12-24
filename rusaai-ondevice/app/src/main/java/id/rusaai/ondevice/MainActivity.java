package id.rusaai.ondevice;

import android.app.Activity;
import android.app.ActivityManager;
import android.os.Build;
import android.graphics.Color;
import android.graphics.Typeface;
import android.graphics.drawable.GradientDrawable;
import android.os.Bundle;
import android.os.Debug;
import android.view.Gravity;
import android.view.View;
import android.widget.Button;
import android.widget.EditText;
import android.widget.ImageView;
import android.widget.LinearLayout;
import android.widget.ProgressBar;
import android.widget.ScrollView;
import android.widget.TextView;
import android.widget.Toast;

import com.google.mediapipe.tasks.genai.llminference.LlmInference;
import com.google.mediapipe.tasks.genai.llminference.LlmInferenceSession;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

/** RusaAi on-device — UI disamakan dengan RusaAi web (tema gelap, composer dua baris).
 *  Mesin: Qwen2.5-0.5B-Instruct q8 via MediaPipe, model diunduh sekali + SHA256. */
public class MainActivity extends Activity {
    private static final String MODEL_URL =
        "https://huggingface.co/litert-community/Qwen2.5-0.5B-Instruct/resolve/main/Qwen2.5-0.5B-Instruct_multi-prefill-seq_q8_ekv1280.task";
    private static final String MODEL_SHA256 = "e608953f169aeb1bd7b9155fec2559825e08453fc209b84eda3a781ed0452fd2";
    private static final long MODEL_SIZE = 546660344L;
    // Token web RusaAi
    private static final int BG=0xFF000000, SURFACE=0xFF2B2B2B, SURFACE2=0xFF333333,
        BORDER=0xFF3A3A3A, TEXT=0xFFFFFFFF, MUTED=0xFFC9C9C9, ACCENT=0xFF7DB4FF, TEAL=0xFF003845;

    private TextView status, meta;
    private LinearLayout chatBox, progressCard;
    private ProgressBar progress;
    private EditText input;
    private Button sendBtn;
    private ScrollView scroll;
    private TextView currentAssistant;
    private LlmInference llm;
    private LlmInferenceSession session;
    private final ExecutorService exec = Executors.newSingleThreadExecutor();
    private volatile boolean generating = false;
    private volatile boolean flowMode = false;
    private TextView deviceInfo, modeChip, tabLocal, tabFlow, flowStatus;
    private EditText flowEndpoint;
    private LinearLayout flowCard;
    private int maxTokens = 1024;

    private int dp(int v){ return Math.round(v*getResources().getDisplayMetrics().density); }
    private GradientDrawable round(int color,int radius,int stroke){
        GradientDrawable g=new GradientDrawable(); g.setColor(color);
        g.setCornerRadius(dp(radius)); if(stroke!=0) g.setStroke(dp(1),stroke); return g;
    }
    private TextView tv(String s,float size,int color,boolean bold){
        TextView t=new TextView(this); t.setText(s); t.setTextSize(size); t.setTextColor(color);
        if(bold) t.setTypeface(Typeface.DEFAULT_BOLD); return t;
    }

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        LinearLayout root=new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL); root.setBackgroundColor(BG);

        // Header seperti web: ikon rusa + Chat Orchestrator
        LinearLayout header=new LinearLayout(this);
        header.setOrientation(LinearLayout.HORIZONTAL); header.setGravity(Gravity.CENTER_VERTICAL);
        header.setPadding(dp(16),dp(14),dp(16),dp(10));
        ImageView logo=new ImageView(this);
        logo.setImageResource(getResources().getIdentifier("ic_launcher_foreground","drawable",getPackageName()));
        logo.setBackground(round(TEAL,12,0)); logo.setClipToOutline(true);
        header.addView(logo,new LinearLayout.LayoutParams(dp(40),dp(40)));
        LinearLayout titles=new LinearLayout(this); titles.setOrientation(LinearLayout.VERTICAL);
        titles.setPadding(dp(12),0,0,0);
        titles.addView(tv("Chat Orchestrator",16,TEXT,true));
        titles.addView(tv("RusaAi On-Device · chipset HP ini",12,MUTED,false));
        header.addView(titles,new LinearLayout.LayoutParams(0,-2,1f));
        TextView chip=tv("Lokal saja · Rp0",12,ACCENT,false);
        chip.setBackground(round(SURFACE,999,BORDER)); chip.setPadding(dp(10),dp(6),dp(10),dp(6));
        header.addView(chip);
        root.addView(header);
        View div=new View(this); div.setBackgroundColor(BORDER);
        root.addView(div,new LinearLayout.LayoutParams(-1,dp(1)));
        LinearLayout tabs=new LinearLayout(this); tabs.setOrientation(LinearLayout.HORIZONTAL);
        tabs.setPadding(dp(16),dp(12),dp(16),0);
        tabLocal=tv("● Mode Lokal",13.5f,TEXT,true); tabLocal.setGravity(Gravity.CENTER);
        tabLocal.setBackground(round(SURFACE,999,ACCENT)); tabLocal.setPadding(0,dp(10),0,dp(10));
        tabFlow=tv("Mode Flow",13.5f,MUTED,false); tabFlow.setGravity(Gravity.CENTER);
        tabFlow.setBackground(round(BG,999,BORDER)); tabFlow.setPadding(0,dp(10),0,dp(10));
        LinearLayout.LayoutParams tlp=new LinearLayout.LayoutParams(0,-2,1f); tlp.setMargins(0,0,dp(8),0);
        tabs.addView(tabLocal,tlp); tabs.addView(tabFlow,new LinearLayout.LayoutParams(0,-2,1f));
        root.addView(tabs);
        tabLocal.setOnClickListener(v->setMode(false));
        tabFlow.setOnClickListener(v->setMode(true));
        // Kartu Mode Flow (server Colab) — status jujur
        flowCard=new LinearLayout(this); flowCard.setOrientation(LinearLayout.VERTICAL);
        flowCard.setBackground(round(SURFACE,16,BORDER));
        LinearLayout.LayoutParams fcp=new LinearLayout.LayoutParams(-1,-2);
        fcp.setMargins(dp(16),dp(12),dp(16),0); flowCard.setLayoutParams(fcp);
        flowCard.setPadding(dp(16),dp(14),dp(16),dp(14)); flowCard.setVisibility(View.GONE);
        flowCard.addView(tv("Mode Flow · RusaAi server (Colab/VPS)",13.5f,TEXT,true));
        flowStatus=tv("Status: BELUM TERHUBUNG — endpoint Mode Flow belum terbukti. Tempel URL backend lalu cek koneksi.",12,MUTED,false);
        flowStatus.setPadding(0,dp(4),0,dp(8)); flowCard.addView(flowStatus);
        flowEndpoint=new EditText(this); flowEndpoint.setHint("https://… URL backend Mode Flow");
        flowEndpoint.setHintTextColor(0xFF888888); flowEndpoint.setTextColor(TEXT); flowEndpoint.setTextSize(13);
        flowEndpoint.setBackground(round(0xFF1A1A1A,12,BORDER)); flowEndpoint.setPadding(dp(12),dp(10),dp(12),dp(10));
        flowCard.addView(flowEndpoint);
        Button check=new Button(this); check.setText("Cek koneksi Mode Flow");
        check.setTextColor(TEXT); check.setBackground(round(SURFACE2,999,0));
        check.setOnClickListener(v->checkFlow());
        LinearLayout.LayoutParams chk=new LinearLayout.LayoutParams(-1,dp(44)); chk.setMargins(0,dp(10),0,0);
        flowCard.addView(check,chk);
        root.addView(flowCard);

        // Kartu status/unduhan profesional
        progressCard=new LinearLayout(this); progressCard.setOrientation(LinearLayout.VERTICAL);
        progressCard.setBackground(round(SURFACE,16,BORDER));
        LinearLayout.LayoutParams pc=new LinearLayout.LayoutParams(-1,-2);
        pc.setMargins(dp(16),dp(12),dp(16),0); progressCard.setLayoutParams(pc);
        progressCard.setPadding(dp(16),dp(14),dp(16),dp(14));
        progressCard.addView(tv("Model lokal Qwen2.5-0.5B",13.5f,TEXT,true));
        status=tv("Menyiapkan…",12,MUTED,false); status.setPadding(0,dp(4),0,dp(8));
        progressCard.addView(status);
        progress=new ProgressBar(this,null,android.R.attr.progressBarStyleHorizontal);
        progress.setMax(100); progress.setProgress(0);
        progressCard.addView(progress,new LinearLayout.LayoutParams(-1,dp(6)));
        deviceInfo=tv(deviceProfile(),11.5f,MUTED,false); deviceInfo.setPadding(0,dp(8),0,0);
        progressCard.addView(deviceInfo);
        root.addView(progressCard);

        // Area chat gelembung
        scroll=new ScrollView(this);
        chatBox=new LinearLayout(this); chatBox.setOrientation(LinearLayout.VERTICAL);
        chatBox.setPadding(dp(16),dp(16),dp(16),dp(8));
        scroll.addView(chatBox);
        root.addView(scroll,new LinearLayout.LayoutParams(-1,0,1f));

        meta=tv("",11,MUTED,false); meta.setPadding(dp(16),0,dp(16),dp(4));
        root.addView(meta);

        // Composer dua baris seperti web
        LinearLayout composer=new LinearLayout(this); composer.setOrientation(LinearLayout.VERTICAL);
        composer.setBackground(round(SURFACE,22,BORDER));
        LinearLayout.LayoutParams cp=new LinearLayout.LayoutParams(-1,-2);
        cp.setMargins(dp(16),dp(4),dp(16),dp(8)); composer.setLayoutParams(cp);
        composer.setPadding(dp(16),dp(12),dp(12),dp(10));
        input=new EditText(this);
        input.setHint("Tanya RusaAi"); input.setHintTextColor(0xFF888888);
        input.setTextColor(TEXT); input.setTextSize(15); input.setBackground(null);
        input.setMinLines(1); input.setMaxLines(4);
        composer.addView(input,new LinearLayout.LayoutParams(-1,-2));
        LinearLayout row=new LinearLayout(this); row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL); row.setPadding(0,dp(8),0,0);
        TextView plus=tv("＋",16,MUTED,false); plus.setGravity(Gravity.CENTER);
        plus.setBackground(round(SURFACE2,999,0));
        plus.setOnClickListener(v->Toast.makeText(this,"Lampiran belum tersedia di on-device",Toast.LENGTH_SHORT).show());
        row.addView(plus,new LinearLayout.LayoutParams(dp(36),dp(36)));
        TextView at=tv("@",15,MUTED,false); at.setGravity(Gravity.CENTER);
        at.setBackground(round(SURFACE2,999,0));
        LinearLayout.LayoutParams alp=new LinearLayout.LayoutParams(dp(36),dp(36)); alp.setMargins(dp(8),0,0,0);
        at.setLayoutParams(alp);
        at.setOnClickListener(v->Toast.makeText(this,"Mention agent belum tersedia di on-device",Toast.LENGTH_SHORT).show());
        row.addView(at);
        modeChip=tv("▤  Mode Lokal · Rp0",12.5f,TEXT,false); TextView mode=modeChip;
        mode.setBackground(round(0xFF1A1A1A,999,0)); mode.setPadding(dp(12),dp(8),dp(12),dp(8));
        LinearLayout.LayoutParams mlp=new LinearLayout.LayoutParams(-2,-2); mlp.setMargins(dp(8),0,0,0);
        mode.setLayoutParams(mlp); row.addView(mode);
        View spacer=new View(this); row.addView(spacer,new LinearLayout.LayoutParams(0,1,1f));
        sendBtn=new Button(this); sendBtn.setText("↑"); sendBtn.setTextSize(18);
        sendBtn.setTextColor(TEXT); sendBtn.setBackground(round(SURFACE2,999,0));
        sendBtn.setEnabled(false); sendBtn.setAlpha(0.4f); sendBtn.setPadding(0,0,0,0);
        sendBtn.setOnClickListener(v->onSend());
        row.addView(sendBtn,new LinearLayout.LayoutParams(dp(44),dp(44)));
        composer.addView(row);
        root.addView(composer);
        TextView hint=tv("Kirim nonaktif sampai model siap · tanpa mikrofon atau voice chat",11,MUTED,false);
        hint.setPadding(dp(16),0,dp(16),dp(6)); root.addView(hint);

        // Nav bawah seperti web
        LinearLayout nav=new LinearLayout(this); nav.setOrientation(LinearLayout.HORIZONTAL);
        nav.setBackgroundColor(BG); nav.setPadding(0,dp(6),0,dp(10));
        String[][] items={{"⌂","Beranda"},{"▦","Worker"},{"▤","Pustaka"},{"☰","Menu"}};
        for(int i=0;i<items.length;i++){
            LinearLayout it=new LinearLayout(this); it.setOrientation(LinearLayout.VERTICAL);
            it.setGravity(Gravity.CENTER);
            TextView ic=tv(items[i][0],16,i==0?ACCENT:MUTED,false); ic.setGravity(Gravity.CENTER);
            if(i==0) ic.setBackground(round(SURFACE,999,0));
            it.addView(ic,new LinearLayout.LayoutParams(dp(48),dp(28)));
            TextView lb=tv(items[i][1],11,i==0?TEXT:MUTED,i==0); lb.setGravity(Gravity.CENTER);
            it.addView(lb);
            final String name=items[i][1];
            if(i!=0) it.setOnClickListener(v->Toast.makeText(this,name+" belum tersedia di on-device",Toast.LENGTH_SHORT).show());
            nav.addView(it,new LinearLayout.LayoutParams(0,-2,1f));
        }
        root.addView(nav);
        setContentView(root);
        exec.execute(this::prepareModel);
    }

    private void setStatus(String s){ runOnUiThread(()->status.setText(s)); }
    private void updateProgress(int p){ runOnUiThread(()->progress.setProgress(p)); }
    private void showProgress(boolean show){ runOnUiThread(()->progress.setVisibility(show?View.VISIBLE:View.GONE)); }
    private void setMeta(String s){ runOnUiThread(()->meta.setText(s)); }
    private void scrollDown(){ scroll.post(()->scroll.fullScroll(ScrollView.FOCUS_DOWN)); }

    private void addUser(String q){
        runOnUiThread(()->{
            TextView t=tv(q,15,TEXT,false);
            t.setBackground(round(SURFACE,18,0)); t.setPadding(dp(14),dp(10),dp(14),dp(10));
            LinearLayout wrap=new LinearLayout(this); wrap.setGravity(Gravity.END);
            LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-2,-2);
            lp.setMargins(dp(48),dp(6),0,dp(6)); wrap.addView(t,lp);
            chatBox.addView(wrap); scrollDown();
        });
    }
    private TextView addAssistant(String s){
        final TextView[] holder=new TextView[1];
        Runnable create=()->{
            LinearLayout rowA=new LinearLayout(this); rowA.setOrientation(LinearLayout.HORIZONTAL);
            ImageView av=new ImageView(this);
            av.setImageResource(getResources().getIdentifier("ic_launcher_foreground","drawable",getPackageName()));
            av.setBackground(round(TEAL,999,0)); av.setClipToOutline(true);
            rowA.addView(av,new LinearLayout.LayoutParams(dp(28),dp(28)));
            TextView t=tv(s,15,TEXT,false); t.setPadding(dp(10),dp(4),0,dp(4));
            t.setLineSpacing(0,1.25f);
            rowA.addView(t,new LinearLayout.LayoutParams(0,-2,1f));
            LinearLayout.LayoutParams lp=new LinearLayout.LayoutParams(-1,-2);
            lp.setMargins(0,dp(8),dp(24),dp(8)); rowA.setLayoutParams(lp);
            chatBox.addView(rowA); holder[0]=t; scrollDown();
        };
        if(android.os.Looper.myLooper()==android.os.Looper.getMainLooper()) create.run();
        else { runOnUiThread(create); while(holder[0]==null){ try{Thread.sleep(10);}catch(Exception ignored){} } }
        return holder[0];
    }
    private void appendAssistant(String s){
        runOnUiThread(()->{ if(currentAssistant!=null) currentAssistant.append(s); scrollDown(); });
    }

    private String deviceProfile(){
        ActivityManager am=(ActivityManager)getSystemService(ACTIVITY_SERVICE);
        ActivityManager.MemoryInfo mi=new ActivityManager.MemoryInfo(); am.getMemoryInfo(mi);
        double ramGb=mi.totalMem/1073741824.0;
        String soc=Build.VERSION.SDK_INT>=31?Build.SOC_MODEL:Build.HARDWARE;
        maxTokens = ramGb>=5 ? 1024 : (ramGb>=3 ? 768 : 512);
        String rec = ramGb>=7 ? "kelas 1,5B layak dicoba" : "0,5B q8 pilihan aman";
        return "Device: "+Build.MANUFACTURER+" "+Build.MODEL+" · chipset "+soc+" · RAM "
            +String.format("%.1f",ramGb)+" GB\nModel terpilih: Qwen2.5-0.5B q8 ("+rec+") · konteks "+maxTokens+" token";
    }
    private void setMode(boolean flow){
        flowMode=flow;
        tabLocal.setText(flow?"Mode Lokal":"● Mode Lokal");
        tabFlow.setText(flow?"● Mode Flow":"Mode Flow");
        tabLocal.setTextColor(flow?MUTED:TEXT); tabFlow.setTextColor(flow?TEXT:MUTED);
        tabLocal.setBackground(round(flow?BG:SURFACE,999,flow?BORDER:ACCENT));
        tabFlow.setBackground(round(flow?SURFACE:BG,999,flow?ACCENT:BORDER));
        flowCard.setVisibility(flow?View.VISIBLE:View.GONE);
        progressCard.setVisibility(flow?View.GONE:View.VISIBLE);
        modeChip.setText(flow?"▤  Mode Flow · server":"▤  Mode Lokal · Rp0");
        boolean ready=!flow && session!=null && !generating;
        sendBtn.setEnabled(ready); sendBtn.setAlpha(ready?1f:0.4f);
        if(flow) setMeta("Mode Flow aktif — chat server belum terhubung, kirim nonaktif sampai endpoint terbukti sehat.");
        else setMeta("");
    }
    private void checkFlow(){
        String base=flowEndpoint.getText().toString().trim();
        if(base.isEmpty()){ flowStatus.setText("Status: BELUM TERHUBUNG — URL backend kosong."); return; }
        flowStatus.setText("Mengecek "+base+" …");
        exec.execute(()->{
            String[] paths={"/api/health","/health","/"};
            for(String path:paths){
                try{
                    HttpURLConnection c=(HttpURLConnection)new URL(base.replaceAll("/$","")+path).openConnection();
                    c.setConnectTimeout(8000); c.setReadTimeout(8000);
                    int code=c.getResponseCode();
                    if(code>=200&&code<400){
                        runOnUiThread(()->flowStatus.setText("Endpoint menjawab HTTP "+code+" di "+path
                            +" — server hidup, tetapi jalur chat Mode Flow belum terhubung di app ini. Kirim tetap nonaktif."));
                        return;
                    }
                }catch(Exception ignored){}
            }
            runOnUiThread(()->flowStatus.setText("Status: BELUM TERHUBUNG — endpoint tidak menjawab health check."));
        });
    }
    private File modelFile() { return new File(getFilesDir(), "qwen25-05b-q8.task"); }

    private void prepareModel() {
        try {
            File f = modelFile();
            if (!f.exists() || f.length() != MODEL_SIZE) {
                setStatus("Mengunduh model · sekali saja"); showProgress(true);
                download(f);
            }
            setStatus("Memverifikasi SHA256 model…"); updateProgress(100);
            String sha = sha256(f);
            if (!MODEL_SHA256.equals(sha)) {
                setStatus("FAIL: checksum model tidak cocok. Hapus data aplikasi lalu coba lagi.");
                return;
            }
            setStatus("Memuat model ke chipset…");
            long t0 = System.currentTimeMillis();
            LlmInference.LlmInferenceOptions opts = LlmInference.LlmInferenceOptions.builder()
                .setModelPath(f.getAbsolutePath())
                .setMaxTokens(maxTokens)
                .setMaxTopK(40)
                .build();
            llm = LlmInference.createFromOptions(this, opts);
            newSession();
            long loadMs = System.currentTimeMillis() - t0;
            setStatus("Siap · dimuat " + (loadMs / 1000.0) + " dtk · RAM " + ramMb() + " MB");
            runOnUiThread(() -> { showProgress(false); if(!flowMode){sendBtn.setEnabled(true); sendBtn.setAlpha(1f);} });
            addAssistant("Halo, Tuan Muda. Saya berjalan sepenuhnya di chipset HP ini — tanpa server, tanpa API key. Silakan bertanya.");
        } catch (Exception e) {
            setStatus("FAIL memuat model: " + e.getMessage());
        }
    }

    private void newSession() {
        LlmInferenceSession.LlmInferenceSessionOptions so =
            LlmInferenceSession.LlmInferenceSessionOptions.builder()
                .setTopK(40).setTemperature(0.7f).setRandomSeed(42).build();
        session = LlmInferenceSession.createFromOptions(llm, so);
    }

    private void download(File dest) throws Exception {
        File part = new File(dest.getAbsolutePath() + ".part");
        HttpURLConnection c = (HttpURLConnection) new URL(MODEL_URL).openConnection();
        c.setInstanceFollowRedirects(true);
        c.setConnectTimeout(30000); c.setReadTimeout(60000);
        try (InputStream in = c.getInputStream(); FileOutputStream out = new FileOutputStream(part)) {
            byte[] buf = new byte[1 << 20];
            long done = 0; int n; long lastUi = 0;
            while ((n = in.read(buf)) > 0) {
                out.write(buf, 0, n); done += n;
                long now = System.currentTimeMillis();
                if (now - lastUi > 500) {
                    lastUi = now;
                    int pct=(int)(done*100/MODEL_SIZE); updateProgress(pct);
                    setStatus("Mengunduh model… " + pct + "% (" + (done/1048576) + " / 521 MB)");
                }
            }
        }
        if (part.length() != MODEL_SIZE) throw new Exception("unduhan tidak lengkap: " + part.length());
        if (!part.renameTo(dest)) throw new Exception("gagal menyimpan model");
    }

    private String sha256(File f) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        try (InputStream in = new FileInputStream(f)) {
            byte[] buf = new byte[1 << 20]; int n;
            while ((n = in.read(buf)) > 0) md.update(buf, 0, n);
        }
        StringBuilder sb = new StringBuilder();
        for (byte x : md.digest()) sb.append(String.format("%02x", x));
        return sb.toString();
    }

    private long ramMb() {
        Debug.MemoryInfo mi = new Debug.MemoryInfo();
        Debug.getMemoryInfo(mi);
        return mi.getTotalPss() / 1024;
    }

    private void onSend() {
        String q = input.getText().toString().trim();
        if (q.isEmpty() || generating || session == null || flowMode) return;
        input.setText("");
        generating = true;
        sendBtn.setEnabled(false); sendBtn.setAlpha(0.4f);
        addUser(q); currentAssistant = addAssistant("");
        String prompt = "<|im_start|>system\nKamu RusaAi, asisten berbahasa Indonesia yang ringkas dan jujur.<|im_end|>\n"
            + "<|im_start|>user\n" + q + "<|im_end|>\n<|im_start|>assistant\n";
        final long t0 = System.currentTimeMillis();
        final int[] chars = {0};
        final long[] firstMs = {0};
        exec.execute(() -> {
            try {
                session.addQueryChunk(prompt);
                session.generateResponseAsync((partial, done) -> {
                    if (firstMs[0] == 0 && partial != null && !partial.isEmpty())
                        firstMs[0] = System.currentTimeMillis() - t0;
                    if (partial != null) { chars[0] += partial.length(); appendAssistant(partial); }
                    if (done) {
                        double sec = (System.currentTimeMillis() - t0) / 1000.0;
                        double estTok = chars[0] / 4.0;
                        setMeta("[on-device · token pertama " + (firstMs[0]/1000.0) + " dtk · ±" + String.format("%.1f", estTok/Math.max(sec,0.1)) + " tok/dtk · RAM " + ramMb() + " MB]");
                        generating = false;
                        runOnUiThread(() -> { sendBtn.setEnabled(true); sendBtn.setAlpha(1f); });
                    }
                });
            } catch (Exception e) {
                appendAssistant("[FAIL: " + e.getMessage() + "]");
                generating = false;
                runOnUiThread(() -> { sendBtn.setEnabled(true); sendBtn.setAlpha(1f); });
            }
        });
    }

    @Override protected void onDestroy() {
        super.onDestroy();
        exec.execute(() -> { if (session != null) session.close(); if (llm != null) llm.close(); });
    }
}
