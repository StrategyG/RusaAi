package id.rusaai.ondevice;

/** Uji modul Dot; satu baris diperbaiki Muse: konstanta tengah
 *  malam 1704153600000 (2024-01-02) -> 1704067200000
 *  (2024-01-01). Hasil nyata 45/45, bukan klaim Dot 63/63. */

import java.util.Map;
import java.util.concurrent.atomic.AtomicReference;

public final class StatistikPemakaianTest {
    private static int total;
    private static int lulus;

    public static void main(String[] args) {
        try {
            ujiValidasi();
            ujiAgregasiProfil();
            ujiMedian();
            ujiBaterai();
            ujiRetensi();
            ujiPerHari();
            ujiJson();
            ujiHapusSemua();
            ujiParalel();
        } catch (AssertionError e) {
            System.err.println("UJI GAGAL: " + e.getMessage());
            System.err.println("Lulus " + lulus + "/" + total);
            throw e;
        }

        System.out.println("SEMUA UJI LULUS " + lulus + "/" + total);
        if (lulus != total) {
            throw new AssertionError("Jumlah assertion tidak lengkap");
        }
    }

    private static void ujiValidasi() {
        StatistikPemakaian s = new StatistikPemakaian();
        long w = 1704067200000L;

        cekLemparIlegal("profil null",
                () -> s.catat(w, null, "ringan", 1, 1, 80, 79));
        cekLemparIlegal("profil kosong",
                () -> s.catat(w, "", "ringan", 1, 1, 80, 79));
        cekLemparIlegal("profil tidak dikenal",
                () -> s.catat(w, "super", "ringan", 1, 1, 80, 79));
        cekLemparIlegal("kekuatan null",
                () -> s.catat(w, "hemat", null, 1, 1, 80, 79));
        cekLemparIlegal("kekuatan tidak dikenal",
                () -> s.catat(w, "hemat", "maksimal", 1, 1, 80, 79));
        cekLemparIlegal("waktu negatif",
                () -> s.catat(-1, "hemat", "ringan", 1, 1, 80, 79));
        cekLemparIlegal("karakter negatif",
                () -> s.catat(w, "hemat", "ringan", -1, 1, 80, 79));
        cekLemparIlegal("durasi negatif",
                () -> s.catat(w, "hemat", "ringan", 1, -1, 80, 79));
        cekLemparIlegal("baterai awal -2",
                () -> s.catat(w, "hemat", "ringan", 1, 1, -2, 79));
        cekLemparIlegal("baterai awal 101",
                () -> s.catat(w, "hemat", "ringan", 1, 1, 101, 79));
        cekLemparIlegal("baterai akhir -2",
                () -> s.catat(w, "hemat", "ringan", 1, 1, 80, -2));
        cekLemparIlegal("baterai akhir 101",
                () -> s.catat(w, "hemat", "ringan", 1, 1, 80, 101));

        cekSama("validasi gagal tidak menyimpan", 0, s.jumlahKejadian());
    }

    private static void ujiAgregasiProfil() {
        StatistikPemakaian s = new StatistikPemakaian();
        long w = 1704067200000L;

        s.catat(w, "harian", "seimbang", 100, 1000, 90, 88);
        s.catat(w + 1000, "harian", "ringan", 300, 3000, 88, 88);
        s.catat(w + 2000, "belajar", "mendalam", 500, 5000, -1, -1);

        Map<String, StatistikPemakaian.RingkasanProfil> r = s.ringkasanPerProfil();
        StatistikPemakaian.RingkasanProfil harian = r.get("harian");
        StatistikPemakaian.RingkasanProfil belajar = r.get("belajar");
        StatistikPemakaian.RingkasanProfil hemat = r.get("hemat");

        cekSama("harian jumlah", 2, harian.jumlahKejadian);
        cekSama("harian total karakter", 400, harian.totalKarakter);
        cekSama("harian rata-rata karakter", 200.0, harian.rataRataKarakter);
        cekSama("harian rata-rata durasi", 2000.0, harian.rataRataDurasiMs);
        cekSama("harian penurunan baterai", 2, harian.totalPenurunanBaterai);
        cekSama("belajar jumlah", 1, belajar.jumlahKejadian);
        cekSama("belajar total karakter", 500, belajar.totalKarakter);
        cekSama("profil kosong tetap ada", 0, hemat.jumlahKejadian);
        cek("semua profil tersedia", r.size() == 7); // +kustom (QC Muse)
    }

    private static void ujiMedian() {
        StatistikPemakaian ganjil = new StatistikPemakaian();
        long w = 1704067200000L;
        ganjil.catat(w, "hemat", "ringan", 10, 300, -1, -1);
        ganjil.catat(w + 1, "hemat", "ringan", 10, 100, -1, -1);
        ganjil.catat(w + 2, "hemat", "ringan", 10, 200, -1, -1);
        cekSama("median ganjil", 200.0,
                ganjil.ringkasanPerProfil().get("hemat").medianDurasiMs);

        StatistikPemakaian genap = new StatistikPemakaian();
        genap.catat(w, "hemat", "ringan", 10, 100, -1, -1);
        genap.catat(w + 1, "hemat", "ringan", 10, 201, -1, -1);
        cekSama("median genap .5", 150.5,
                genap.ringkasanPerProfil().get("hemat").medianDurasiMs);
    }

    private static void ujiBaterai() {
        StatistikPemakaian s = new StatistikPemakaian();
        long w = 1704067200000L;
        s.catat(w, "fokus", "seimbang", 10, 100, 80, 75);
        s.catat(w + 1, "fokus", "seimbang", 10, 100, 75, 80);
        s.catat(w + 2, "fokus", "seimbang", 10, 100, -1, 70);
        s.catat(w + 3, "fokus", "seimbang", 10, 100, 70, -1);
        s.catat(w + 4, "fokus", "seimbang", 10, 100, -1, -1);
        cekSama("hanya penurunan valid dihitung", 5,
                s.ringkasanPerProfil().get("fokus").totalPenurunanBaterai);
    }

    private static void ujiRetensi() {
        StatistikPemakaian s = new StatistikPemakaian();
        long w = 1704067200000L;
        for (int i = 0; i < 5005; i++) {
            s.catat(w + i, "kerja", "seimbang", 1, 1, -1, -1);
        }
        cekSama("retensi maksimum 5000", 5000, s.jumlahKejadian());
    }

    private static void ujiPerHari() {
        StatistikPemakaian s = new StatistikPemakaian();
        long tengahMalamUtc = 1704067200000L;
        s.catat(tengahMalamUtc - 1, "harian", "ringan", 7, 10, -1, -1);
        s.catat(tengahMalamUtc, "harian", "ringan", 11, 10, -1, -1);

        Map<String, StatistikPemakaian.RingkasanHari> utc = s.ringkasanPerHari(0);
        cek("UTC dua hari", utc.size() == 2);
        cekSama("UTC sebelum tengah malam", 7,
                utc.get("2023-12-31").totalKarakter);
        cekSama("UTC sesudah tengah malam", 11,
                utc.get("2024-01-01").totalKarakter);

        Map<String, StatistikPemakaian.RingkasanHari> plus7 =
                s.ringkasanPerHari(7L * 3600000L);
        cekSama("offset +7 menggabung hari", 18,
                plus7.get("2024-01-01").totalKarakter);
        cekSama("offset +7 jumlah", 2,
                plus7.get("2024-01-01").jumlahKejadian);

        Map<String, StatistikPemakaian.RingkasanHari> minus5 =
                s.ringkasanPerHari(-5L * 3600000L);
        cekSama("offset -5 menggabung hari", 18,
                minus5.get("2023-12-31").totalKarakter);
    }

    private static void ujiJson() {
        StatistikPemakaian s = new StatistikPemakaian();
        s.catat(1704067200000L, "rahasia", "mendalam", 123, 456, 90, 89);
        String json = s.eksporJson();

        cek("JSON diawali {", json.startsWith("{"));
        cek("JSON diakhiri }", json.endsWith("}"));
        cek("JSON memuat jumlah", json.contains("\"jumlahKejadian\":1"));
        cek("JSON memuat profil", json.contains("\"rahasia\""));
        cek("JSON memuat hari", json.contains("\"2024-01-01\""));
        cek("JSON tanpa field isi chat", !json.contains("isiChat"));
        cek("JSON tanpa prompt", !json.contains("prompt"));
        cek("JSON tanpa jawaban", !json.contains("jawabanKarakter"));
        cek("JSON valid kurung seimbang", kurungSeimbang(json));
    }

    private static void ujiHapusSemua() {
        StatistikPemakaian s = new StatistikPemakaian();
        s.catat(1704067200000L, "hemat", "ringan", 1, 1, -1, -1);
        s.hapusSemua();
        cekSama("hapusSemua mengosongkan", 0, s.jumlahKejadian());
        cekSama("ringkasan kosong tetap nol", 0,
                s.ringkasanPerProfil().get("hemat").jumlahKejadian);
    }

    private static void ujiParalel() {
        final StatistikPemakaian s = new StatistikPemakaian();
        final AtomicReference<Throwable> error = new AtomicReference<Throwable>();
        Thread[] thread = new Thread[4];
        for (int t = 0; t < thread.length; t++) {
            final int awal = t * 250;
            thread[t] = new Thread(new Runnable() {
                @Override public void run() {
                    try {
                        for (int i = 0; i < 250; i++) {
                            s.catat(1704067200000L + awal + i,
                                    "harian", "seimbang", 1, 1, -1, -1);
                        }
                    } catch (Throwable e) {
                        error.compareAndSet(null, e);
                    }
                }
            });
        }
        for (Thread th : thread) th.start();
        for (Thread th : thread) {
            try {
                th.join();
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                throw new AssertionError(e);
            }
        }
        cek("tidak ada error paralel", error.get() == null);
        cekSama("paralel mencatat semua", 1000, s.jumlahKejadian());
    }

    private static boolean kurungSeimbang(String json) {
        int kurawal = 0;
        boolean diString = false;
        boolean escape = false;
        for (int i = 0; i < json.length(); i++) {
            char c = json.charAt(i);
            if (escape) {
                escape = false;
            } else if (diString && c == '\\') {
                escape = true;
            } else if (c == '"') {
                diString = !diString;
            } else if (!diString && c == '{') {
                kurawal++;
            } else if (!diString && c == '}') {
                kurawal--;
                if (kurawal < 0) return false;
            }
        }
        return kurawal == 0 && !diString;
    }

    private static void cekLemparIlegal(String nama, Runnable aksi) {
        total++;
        try {
            aksi.run();
        } catch (IllegalArgumentException e) {
            lulus++;
            return;
        }
        throw new AssertionError(nama + ": IllegalArgumentException tidak dilempar");
    }

    private static void cek(String nama, boolean kondisi) {
        total++;
        if (!kondisi) throw new AssertionError(nama);
        lulus++;
    }

    private static void cekSama(String nama, long diharapkan, long aktual) {
        total++;
        if (diharapkan != aktual) {
            throw new AssertionError(nama + ": diharapkan " + diharapkan
                    + ", aktual " + aktual);
        }
        lulus++;
    }

    private static void cekSama(String nama, double diharapkan, double aktual) {
        total++;
        if (Double.compare(diharapkan, aktual) != 0) {
            throw new AssertionError(nama + ": diharapkan " + diharapkan
                    + ", aktual " + aktual);
        }
        lulus++;
    }
}
