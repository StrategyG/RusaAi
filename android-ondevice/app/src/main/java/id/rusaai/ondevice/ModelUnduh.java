package id.rusaai.ondevice;

import java.io.File;
import java.io.FileInputStream;
import java.io.FileOutputStream;
import java.io.InputStream;
import java.net.HttpURLConnection;
import java.net.URL;
import java.security.MessageDigest;

/**
 * Unduh otomatis model Qwen saat APK dijalankan (perintah user 2 Jan 2027:
 * APK tanpa model terbundel; model terdownload otomatis saat app dibuka).
 *
 * Sumber resmi pinned: GitHub Release model-rc91-q8-r1 di repo StrategyG/RusaAi
 * (manifest android-ondevice/model-rc91/model-manifest.json di branch
 * dot/model-assets-rc91). SHA-256 dan ukuran di bawah sama persis dengan
 * manifest/SHA256SUMS itu; file hanya diterima bila keduanya cocok.
 */
final class ModelUnduh {
    static final String URL_MODEL =
        "https://github.com/StrategyG/RusaAi/releases/download/model-rc91-q8-r1/qwen25-05b-q8.task";
    static final String SHA256 =
        "e608953f169aeb1bd7b9155fec2559825e08453fc209b84eda3a781ed0452fd2";
    static final long UKURAN = 546660344L;
    static final String NAMA_FILE = "qwen25-05b-q8.task";

    interface Progres { void onProgres(int persen, long byteTerunduh); }

    private static volatile boolean berjalan;
    private static volatile int persenTerakhir = -1;
    private static volatile String statusTerakhir = "belum";
    private static volatile String galatTerakhir = "";

    private ModelUnduh() {}
    private static void requireLegacy(File dir) throws java.io.IOException {
        String path=dir.getCanonicalPath();
        if(path.contains("/id.rusaai.ondevice.modeltrial01/")||path.endsWith("/id.rusaai.ondevice.modeltrial01"))
            throw new java.io.IOException("Trial requires approved ModelSetup");
    }


    static File berkasModel(File dir) { return new File(dir, NAMA_FILE); }
    static File berkasPart(File dir) { return new File(dir, NAMA_FILE + ".part"); }

    /** Siap hanya bila file ada, ukuran pas, dan SHA-256 cocok. */
    static boolean siap(File dir) {
        File f = berkasModel(dir);
        if (!f.exists() || f.length() != UKURAN) return false;
        try { return SHA256.equals(sha256(f)); }
        catch (Exception e) { return false; }
    }

    static String status() { return statusTerakhir; }
    static int persen() { return persenTerakhir; }
    static String galat() { return galatTerakhir; }
    static boolean sedangBerjalan() { return berjalan; }

    /**
     * Mulai unduh di thread latar bila belum siap dan belum berjalan.
     * Mengembalikan true bila unduhan dimulai/dilanjutkan.
     */
    static synchronized boolean mulaiOtomatis(File dir, Progres progres) {
        try{requireLegacy(dir);}catch(java.io.IOException e){return false;}
        if (berjalan) return false;
        if (siap(dir)) {
            statusTerakhir = "siap"; persenTerakhir = 100; galatTerakhir = "";
            if (progres != null) progres.onProgres(100, UKURAN);
            return false;
        }
        berjalan = true;
        statusTerakhir = "mengunduh"; galatTerakhir = "";
        Thread t = new Thread(() -> {
            try {
                unduh(dir, progres);
                statusTerakhir = "siap"; persenTerakhir = 100;
            } catch (Exception e) {
                statusTerakhir = "gagal";
                galatTerakhir = e.getClass().getSimpleName() + ": "
                    + (e.getMessage() == null ? "" : e.getMessage());
            } finally {
                berjalan = false;
            }
        }, "rusaai-unduh-model");
        t.setDaemon(true);
        t.start();
        return true;
    }

    /**
     * Unduh dengan resume (Range) ke .part, verifikasi ukuran + SHA-256,
     * lalu rename atomik ke berkas akhir. Melempar Exception bila gagal;
     * .part yang valid dipertahankan untuk resume, .part rusak dihapus.
     */
    static void unduh(File dir, Progres progres) throws Exception {
        requireLegacy(dir);
        if (!dir.exists() && !dir.mkdirs()) throw new Exception("folder model tidak bisa dibuat");
        File dest = berkasModel(dir);
        File part = berkasPart(dir);
        if (part.exists() && part.length() > UKURAN) part.delete();
        long sudah = part.exists() ? part.length() : 0L;
        if (sudah == UKURAN) {
            if (SHA256.equals(sha256(part))) { pindah(part, dest); return; }
            part.delete(); sudah = 0L;
        }
        HttpURLConnection c = (HttpURLConnection) new URL(URL_MODEL).openConnection();
        c.setInstanceFollowRedirects(true);
        c.setConnectTimeout(30000);
        c.setReadTimeout(60000);
        if (sudah > 0) c.setRequestProperty("Range", "bytes=" + sudah + "-");
        int kode = c.getResponseCode();
        boolean resume = sudah > 0 && kode == HttpURLConnection.HTTP_PARTIAL;
        if (kode != HttpURLConnection.HTTP_OK && !resume)
            throw new Exception("server menjawab HTTP " + kode);
        if (!resume) sudah = 0L;
        long done = sudah;
        try (InputStream in = c.getInputStream();
             FileOutputStream out = new FileOutputStream(part, resume)) {
            byte[] buf = new byte[1 << 20];
            int n; long lastUi = 0;
            while ((n = in.read(buf)) > 0) {
                out.write(buf, 0, n);
                done += n;
                long now = System.currentTimeMillis();
                if (now - lastUi > 500 || done == UKURAN) {
                    lastUi = now;
                    int pct = (int) Math.min(100, done * 100 / UKURAN);
                    persenTerakhir = pct;
                    if (progres != null) progres.onProgres(pct, done);
                }
            }
            out.flush();
        } finally {
            c.disconnect();
        }
        if (part.length() != UKURAN)
            throw new Exception("unduhan tidak lengkap: " + part.length()
                + " dari " + UKURAN + " byte (bisa dilanjutkan)");
        if (!SHA256.equals(sha256(part))) {
            part.delete();
            throw new Exception("checksum SHA-256 model tidak cocok; file rusak dihapus");
        }
        pindah(part, dest);
    }

    private static void pindah(File part, File dest) throws Exception {
        if (dest.exists() && !dest.delete())
            throw new Exception("gagal mengganti berkas model lama");
        if (!part.renameTo(dest)) throw new Exception("gagal menyimpan model");
    }

    static String sha256(File f) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        try (InputStream in = new FileInputStream(f)) {
            byte[] buf = new byte[1 << 20];
            int n;
            while ((n = in.read(buf)) > 0) md.update(buf, 0, n);
        }
        StringBuilder sb = new StringBuilder();
        for (byte x : md.digest())
            sb.append(String.format(java.util.Locale.ROOT, "%02x", x));
        return sb.toString();
    }
}
