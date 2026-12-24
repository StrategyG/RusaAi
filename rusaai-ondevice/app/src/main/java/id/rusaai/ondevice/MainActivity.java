package id.rusaai.ondevice;

import android.app.Activity;
import android.app.ActivityManager;
import android.graphics.Color;
import android.os.Bundle;
import android.os.Debug;
import android.text.method.ScrollingMovementMethod;
import android.view.Gravity;
import android.widget.Button;
import android.widget.EditText;
import android.widget.LinearLayout;
import android.widget.ScrollView;
import android.widget.TextView;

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

/** RusaAi on-device: Qwen2.5-0.5B-Instruct q8 (.task, Apache-2.0) via MediaPipe LLM Inference.
 *  Model diunduh sekali saat pertama jalan dari Hugging Face resmi litert-community,
 *  diverifikasi SHA256, sesudah itu inferensi 100% di chipset HP tanpa server/API key. */
public class MainActivity extends Activity {
    private static final String MODEL_URL =
        "https://huggingface.co/litert-community/Qwen2.5-0.5B-Instruct/resolve/main/Qwen2.5-0.5B-Instruct_multi-prefill-seq_q8_ekv1280.task";
    private static final String MODEL_SHA256 = "e608953f169aeb1bd7b9155fec2559825e08453fc209b84eda3a781ed0452fd2";
    private static final long MODEL_SIZE = 546660344L;

    private TextView status, chat;
    private EditText input;
    private Button sendBtn;
    private ScrollView scroll;
    private LlmInference llm;
    private LlmInferenceSession session;
    private final ExecutorService exec = Executors.newSingleThreadExecutor();
    private volatile boolean generating = false;

    @Override protected void onCreate(Bundle b) {
        super.onCreate(b);
        LinearLayout root = new LinearLayout(this);
        root.setOrientation(LinearLayout.VERTICAL);
        root.setBackgroundColor(Color.BLACK);
        root.setPadding(32, 48, 32, 32);

        TextView title = new TextView(this);
        title.setText("RusaAi On-Device");
        title.setTextColor(Color.WHITE); title.setTextSize(21);
        root.addView(title);

        status = new TextView(this);
        status.setTextColor(Color.parseColor("#c9c9c9")); status.setTextSize(13);
        status.setPadding(0, 12, 0, 12);
        root.addView(status);

        chat = new TextView(this);
        chat.setTextColor(Color.WHITE); chat.setTextSize(15);
        chat.setMovementMethod(new ScrollingMovementMethod());
        scroll = new ScrollView(this);
        scroll.addView(chat);
        root.addView(scroll, new LinearLayout.LayoutParams(-1, 0, 1f));

        LinearLayout row = new LinearLayout(this);
        row.setOrientation(LinearLayout.HORIZONTAL);
        row.setGravity(Gravity.CENTER_VERTICAL);
        input = new EditText(this);
        input.setHint("Tanya RusaAi (jalan di HP ini)");
        input.setHintTextColor(Color.parseColor("#888888"));
        input.setTextColor(Color.WHITE);
        row.addView(input, new LinearLayout.LayoutParams(0, -2, 1f));
        sendBtn = new Button(this);
        sendBtn.setText("Kirim");
        sendBtn.setEnabled(false);
        sendBtn.setOnClickListener(v -> onSend());
        row.addView(sendBtn);
        root.addView(row);
        setContentView(root);

        exec.execute(this::prepareModel);
    }

    private File modelFile() { return new File(getFilesDir(), "qwen25-05b-q8.task"); }

    private void setStatus(String s) { runOnUiThread(() -> status.setText(s)); }
    private void appendChat(String s) {
        runOnUiThread(() -> { chat.append(s); scroll.post(() -> scroll.fullScroll(ScrollView.FOCUS_DOWN)); });
    }

    private void prepareModel() {
        try {
            File f = modelFile();
            if (!f.exists() || f.length() != MODEL_SIZE) {
                setStatus("Mengunduh model Qwen2.5-0.5B q8 (546 MB, sekali saja)…");
                download(f);
            }
            setStatus("Memverifikasi SHA256 model…");
            String sha = sha256(f);
            if (!MODEL_SHA256.equals(sha)) {
                setStatus("FAIL: checksum model tidak cocok. Hapus data aplikasi lalu coba lagi.");
                return;
            }
            setStatus("Memuat model ke chipset…");
            long t0 = System.currentTimeMillis();
            LlmInference.LlmInferenceOptions opts = LlmInference.LlmInferenceOptions.builder()
                .setModelPath(f.getAbsolutePath())
                .setMaxTokens(1024)
                .setMaxTopK(40)
                .build();
            llm = LlmInference.createFromOptions(this, opts);
            newSession();
            long loadMs = System.currentTimeMillis() - t0;
            setStatus("Siap. Model dimuat dalam " + (loadMs / 1000.0) + " dtk · RAM app " + ramMb()
                + " MB · inferensi 100% on-device, tanpa server.");
            runOnUiThread(() -> sendBtn.setEnabled(true));
            appendChat("RusaAi: Halo, Tuan Muda. Saya berjalan sepenuhnya di chipset HP ini. Silakan bertanya.\n\n");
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
                    setStatus("Mengunduh model… " + (done * 100 / MODEL_SIZE) + "% ("
                        + (done / 1048576) + " / 521 MB)");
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
        if (q.isEmpty() || generating || session == null) return;
        input.setText("");
        generating = true;
        sendBtn.setEnabled(false);
        appendChat("Anda: " + q + "\nRusaAi: ");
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
                    if (partial != null) { chars[0] += partial.length(); appendChat(partial); }
                    if (done) {
                        double sec = (System.currentTimeMillis() - t0) / 1000.0;
                        double estTok = chars[0] / 4.0;
                        appendChat("\n[on-device · token pertama " + (firstMs[0] / 1000.0)
                            + " dtk · ±" + String.format("%.1f", estTok / Math.max(sec, 0.1))
                            + " tok/dtk (perkiraan) · RAM app " + ramMb() + " MB]\n\n");
                        generating = false;
                        runOnUiThread(() -> sendBtn.setEnabled(true));
                    }
                });
            } catch (Exception e) {
                appendChat("\n[FAIL: " + e.getMessage() + "]\n\n");
                generating = false;
                runOnUiThread(() -> sendBtn.setEnabled(true));
            }
        });
    }

    @Override protected void onDestroy() {
        super.onDestroy();
        exec.execute(() -> { if (session != null) session.close(); if (llm != null) llm.close(); });
    }
}
