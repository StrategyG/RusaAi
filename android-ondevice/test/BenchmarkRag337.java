package id.rusaai.ondevice;
import java.nio.file.*;
import java.util.*;
/** Benchmark JVM korpus terbundel rag6 nyata: muat bundle terverifikasi
 *  hash dari assets, 8 mode PCKB + unanswerable abstain. Bukan dummy:
 *  shard dibaca dari disk dan diverifikasi Logic.rag337Load. */
public class BenchmarkRag337 {
    public static void main(String[] args) throws Exception {
        Path dir = Path.of(args.length > 0 ? args[0]
            : "app/src/main/assets/rag6");
        String manifest = Files.readString(dir.resolve("manifest-v6.json"));
        Map<String, byte[]> shards = new HashMap<>();
        for (String n : Logic.RAG337_SHARDS_WAJIB)
            shards.put(n, Files.readAllBytes(dir.resolve(n)));
        shards.put("gate0-report.json.gz",
            Files.readAllBytes(dir.resolve("gate0-report.json.gz")));
        long t0 = System.nanoTime();
        Logic.Rag337Bundle b = Logic.rag337Load(manifest, shards);
        long loadMs = (System.nanoTime() - t0) / 1_000_000;
        System.out.println("bundle generation=" + b.generation
            + " objects=" + b.objects.size()
            + " conflicts=" + b.conflictCount
            + " causal=" + b.causalCount
            + " pmi_terms=" + b.pmiTerms + " load_ms=" + loadMs);
        String[][] q = {
            {"analytical", "faktor adopsi pemasaran media sosial UMKM"},
            {"comparative", "pemasaran media sosial kinerja UMKM"},
            {"strategic", "strategi pemasaran media sosial UMKM"},
            {"problem_solving", "hambatan adopsi teknologi UMKM"},
            {"research", "teori adopsi teknologi UMKM"},
            {"predictive", "kinerja penjualan UMKM persen penelitian"},
            {"critical", "limitations sample size deletion research methods"},
            {"implementation", "langkah implementasi pemasaran digital UMKM"},
        };
        int ok = 0;
        for (String[] x : q) {
            long s = System.nanoTime();
            String[] r = Logic.rag337Navigasi(b, x[0], "semua", x[1], 8);
            long ms = (System.nanoTime() - s) / 1_000_000;
            boolean good = "ok".equals(r[0]) && r[1].contains("KN-")
                && !r[2].isEmpty();
            if (good) ok++;
            System.out.println("mode=" + x[0] + " status=" + r[0]
                + " items=" + r[3] + " ms=" + ms
                + " sitasi1=" + (r[2].isEmpty() ? "-"
                    : r[2].split(";")[0]));
            if ("predictive".equals(x[0]))
                System.out.println("  label_proyeksi="
                    + r[1].contains("PROYEKSI_BUKAN_FAKTA"));
            if ("critical".equals(x[0]))
                System.out.println("  konflik_tampil="
                    + r[1].contains("Konflik tercatat"));
        }
        String[] unans = {
            "dosis vaksin anak jadwal imunisasi",
            "resep rendang sapi bumbu kelapa",
            "jadwal kereta api jakarta surabaya tiket",
            "cara merawat kucing persia bulu rontok",
            "harga tiket pesawat bali liburan",
        };
        int abstain = 0;
        for (String u : unans) {
            String[] r = Logic.rag337Navigasi(b, "analytical", "semua", u, 8);
            if ("needs_evidence".equals(r[0])) abstain++;
            System.out.println("unanswerable status=" + r[0] + " q=" + u);
        }
        System.out.println("HASIL BENCHMARK RAG337: mode_ok=" + ok + "/8"
            + " unanswerable_abstain=" + abstain + "/" + unans.length
            + " objects=" + b.objects.size());
        if (ok < 8 || abstain < unans.length) System.exit(1);
    }
}
