package id.rusaai.ondevice;

import java.io.File;
import java.nio.file.Files;

/** Uji logika unduh otomatis model: konstanta pinned + status siap jujur. */
public class ModelUnduhTest {
    private static int lolos = 0, total = 0;

    private static void cek(boolean ok, String nama) {
        total++;
        if (ok) lolos++;
        else System.out.println("GAGAL: " + nama);
    }

    public static void main(String[] args) throws Exception {
        cek(ModelUnduh.URL_MODEL.startsWith(
            "https://github.com/StrategyG/RusaAi/releases/download/model-rc91-q8-r1/"),
            "URL sumber pinned GitHub Release");
        cek(ModelUnduh.SHA256.equals(
            "e608953f169aeb1bd7b9155fec2559825e08453fc209b84eda3a781ed0452fd2"),
            "SHA-256 pinned sama dengan manifest model-rc91");
        cek(ModelUnduh.UKURAN == 546660344L, "ukuran pinned 546660344");
        File dir = Files.createTempDirectory("model-unduh-test").toFile();
        cek(!ModelUnduh.siap(dir), "tanpa file = belum siap");
        Files.write(ModelUnduh.berkasModel(dir).toPath(), new byte[]{1, 2, 3});
        cek(!ModelUnduh.siap(dir), "file ukuran salah = belum siap");
        File kecil = new File(dir, "kecil.bin");
        Files.write(kecil.toPath(), "rusaai".getBytes("UTF-8"));
        cek(ModelUnduh.sha256(kecil).length() == 64, "sha256 hex 64 karakter");
        cek(ModelUnduh.berkasPart(dir).getName().endsWith(".part"),
            "berkas sementara .part untuk resume");
        File trial=new File(dir,"id.rusaai.ondevice.modeltrial01/files");
        cek(!ModelUnduh.mulaiOtomatis(trial,null),"trial legacy auto path denied");
        boolean blocked=false;
        try {ModelUnduh.unduh(trial,null);} catch(java.io.IOException ex) {
            blocked=ex.getMessage().contains("Trial requires approved ModelSetup");
        }
        cek(blocked&&!trial.exists(),"trial legacy direct path denied before file creation/network");
        System.out.println("ModelUnduhTest: " + lolos + "/" + total + " PASS");
        if (lolos != total) System.exit(1);
    }
}
