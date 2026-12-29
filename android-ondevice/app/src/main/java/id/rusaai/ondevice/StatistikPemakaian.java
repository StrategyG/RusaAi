package id.rusaai.ondevice;

/**
 * Statistik Pemakaian Lokal RusaAi 3.41.
 * Ditulis Dot (ChatGPT, sesi aktif user) 29 Des 2026 atas perintah
 * user; di-QC, diperbaiki, dan diintegrasikan Muse 29 Des 2026.
 * Verifikasi independen Muse: kode asli Dot GAGAL uji (konstanta
 * tengah malam pada StatistikPemakaianTest meleset 1 hari) dan
 * jumlah assertion nyata 45, bukan 63 seperti klaim Dot.
 * Perbaikan QC Muse pada modul ini (terdokumentasi README 3.41):
 * profil "kustom" ditambah (profil aktif nyata sesudah ubah
 * manual), cap waktu/durasi/panjang anti-overflow, validasi
 * offset zona, eksporJson ber-offset, serialisasi persistensi.
 * Privasi: hanya metadata (waktu, profil, kekuatan, panjang
 * jawaban, durasi, persen baterai). TIDAK ada isi chat, prompt,
 * jawaban, nama, atau pengenal. Tanpa jaringan/refleksi.
 */

import java.math.BigInteger;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Comparator;
import java.util.HashMap;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

public final class StatistikPemakaian {
    public static final int MAKS_KEJADIAN = 5000;

    private static final String[] PROFIL_VALID = {
            "hemat", "harian", "belajar", "kerja", "fokus", "rahasia", "kustom"
    };
    private static final String[] KEKUATAN_VALID = {
            "ringan", "seimbang", "mendalam"
    };

    private static final class Kejadian {
        final long waktuMs;
        final String profilId;
        final String kekuatan;
        final int panjangJawabanKarakter;
        final long durasiMs;
        final int bateraiPersenAwal;
        final int bateraiPersenAkhir;

        Kejadian(long waktuMs, String profilId, String kekuatan,
                 int panjangJawabanKarakter, long durasiMs,
                 int bateraiPersenAwal, int bateraiPersenAkhir) {
            this.waktuMs = waktuMs;
            this.profilId = profilId;
            this.kekuatan = kekuatan;
            this.panjangJawabanKarakter = panjangJawabanKarakter;
            this.durasiMs = durasiMs;
            this.bateraiPersenAwal = bateraiPersenAwal;
            this.bateraiPersenAkhir = bateraiPersenAkhir;
        }
    }

    public static final class RingkasanProfil {
        public final String profilId;
        public final int jumlahKejadian;
        public final long totalKarakter;
        public final double rataRataDurasiMs;
        public final double medianDurasiMs;
        public final double rataRataKarakter;
        public final long totalPenurunanBaterai;

        RingkasanProfil(String profilId, int jumlahKejadian, long totalKarakter,
                        double rataRataDurasiMs, double medianDurasiMs,
                        double rataRataKarakter, long totalPenurunanBaterai) {
            this.profilId = profilId;
            this.jumlahKejadian = jumlahKejadian;
            this.totalKarakter = totalKarakter;
            this.rataRataDurasiMs = rataRataDurasiMs;
            this.medianDurasiMs = medianDurasiMs;
            this.rataRataKarakter = rataRataKarakter;
            this.totalPenurunanBaterai = totalPenurunanBaterai;
        }
    }

    public static final class RingkasanHari {
        public final String tanggal;
        public final int jumlahKejadian;
        public final long totalKarakter;

        RingkasanHari(String tanggal, int jumlahKejadian, long totalKarakter) {
            this.tanggal = tanggal;
            this.jumlahKejadian = jumlahKejadian;
            this.totalKarakter = totalKarakter;
        }
    }

    private final List<Kejadian> kejadian = new ArrayList<Kejadian>();

    public synchronized void catat(long waktuMs, String profilId, String kekuatan,
                                   int panjangJawabanKarakter, long durasiMs,
                                   int bateraiPersenAwal, int bateraiPersenAkhir) {
        if (!validProfil(profilId)) {
            throw new IllegalArgumentException("profilId tidak valid: " + profilId);
        }
        if (!validKekuatan(kekuatan)) {
            throw new IllegalArgumentException("kekuatan tidak valid: " + kekuatan);
        }
        if (waktuMs < 0 || waktuMs > 253402300799999L) {
            throw new IllegalArgumentException(
                    "waktuMs di luar rentang 1970-9999");
        }
        if (panjangJawabanKarakter < 0
                || panjangJawabanKarakter > 1000000) {
            throw new IllegalArgumentException(
                    "panjangJawabanKarakter tidak boleh negatif");
        }
        if (durasiMs < 0 || durasiMs > 86400000L) {
            throw new IllegalArgumentException("durasiMs tidak boleh negatif");
        }
        if (!validBaterai(bateraiPersenAwal)) {
            throw new IllegalArgumentException(
                    "bateraiPersenAwal tidak valid: " + bateraiPersenAwal);
        }
        if (!validBaterai(bateraiPersenAkhir)) {
            throw new IllegalArgumentException(
                    "bateraiPersenAkhir tidak valid: " + bateraiPersenAkhir);
        }

        kejadian.add(new Kejadian(waktuMs, profilId, kekuatan,
                panjangJawabanKarakter, durasiMs,
                bateraiPersenAwal, bateraiPersenAkhir));

        while (kejadian.size() > MAKS_KEJADIAN) {
            kejadian.remove(0);
        }
    }

    public synchronized Map<String, RingkasanProfil> ringkasanPerProfil() {
        Map<String, List<Kejadian>> perProfil =
                new LinkedHashMap<String, List<Kejadian>>();

        for (String profil : PROFIL_VALID) {
            perProfil.put(profil, new ArrayList<Kejadian>());
        }
        for (Kejadian k : kejadian) {
            List<Kejadian> daftar = perProfil.get(k.profilId);
            if (daftar != null) {
                daftar.add(k);
            }
        }

        Map<String, RingkasanProfil> hasil =
                new LinkedHashMap<String, RingkasanProfil>();

        for (Map.Entry<String, List<Kejadian>> e : perProfil.entrySet()) {
            List<Kejadian> daftar = e.getValue();
            int jumlah = daftar.size();
            long totalKarakter = 0;
            long totalDurasi = 0;
            long totalPenurunanBaterai = 0;
            List<Long> durasi = new ArrayList<Long>(jumlah);

            for (Kejadian k : daftar) {
                totalKarakter += k.panjangJawabanKarakter;
                totalDurasi += k.durasiMs;
                durasi.add(k.durasiMs);
                if (k.bateraiPersenAwal >= 0 && k.bateraiPersenAkhir >= 0
                        && k.bateraiPersenAkhir <= k.bateraiPersenAwal) {
                    totalPenurunanBaterai +=
                            (long) (k.bateraiPersenAwal - k.bateraiPersenAkhir);
                }
            }

            double rataDurasi = jumlah == 0 ? 0.0 : (double) totalDurasi / jumlah;
            double rataKarakter = jumlah == 0 ? 0.0 : (double) totalKarakter / jumlah;

            hasil.put(e.getKey(), new RingkasanProfil(
                    e.getKey(), jumlah, totalKarakter,
                    rataDurasi, median(durasi), rataKarakter,
                    totalPenurunanBaterai));
        }
        return hasil;
    }

    public synchronized Map<String, RingkasanHari> ringkasanPerHari(long zonaOffsetMs) {
        if (zonaOffsetMs < -86400000L || zonaOffsetMs > 86400000L) {
            throw new IllegalArgumentException(
                    "zonaOffsetMs di luar rentang +-24 jam");
        }
        Map<String, long[]> perHari = new HashMap<String, long[]>();

        for (Kejadian k : kejadian) {
            String tanggal = tanggalDariEpochMs(k.waktuMs + zonaOffsetMs);
            long[] nilai = perHari.get(tanggal);
            if (nilai == null) {
                nilai = new long[2];
                perHari.put(tanggal, nilai);
            }
            nilai[0]++;
            nilai[1] += k.panjangJawabanKarakter;
        }

        List<String> tanggalTerurut = new ArrayList<String>(perHari.keySet());
        Collections.sort(tanggalTerurut);

        Map<String, RingkasanHari> hasil =
                new LinkedHashMap<String, RingkasanHari>();
        for (String tanggal : tanggalTerurut) {
            long[] nilai = perHari.get(tanggal);
            hasil.put(tanggal, new RingkasanHari(
                    tanggal, (int) nilai[0], nilai[1]));
        }
        return hasil;
    }

    public synchronized String eksporJson() {
        return eksporJson(0L);
    }

    public synchronized String eksporJson(long zonaOffsetMs) {
        Map<String, RingkasanProfil> perProfil = ringkasanPerProfil();
        Map<String, RingkasanHari> perHari = ringkasanPerHari(zonaOffsetMs);

        StringBuilder b = new StringBuilder();
        b.append('{');
        b.append("\"jumlahKejadian\":").append(kejadian.size());
        b.append(",\"perProfil\":{");

        boolean pertama = true;
        for (RingkasanProfil r : perProfil.values()) {
            if (!pertama) b.append(',');
            pertama = false;
            b.append(escapeJson(r.profilId)).append(":{");
            b.append("\"jumlahKejadian\":").append(r.jumlahKejadian);
            b.append(",\"totalKarakter\":").append(r.totalKarakter);
            b.append(",\"rataRataDurasiMs\":").append(formatDouble(r.rataRataDurasiMs));
            b.append(",\"medianDurasiMs\":").append(formatDouble(r.medianDurasiMs));
            b.append(",\"rataRataKarakter\":").append(formatDouble(r.rataRataKarakter));
            b.append(",\"totalPenurunanBaterai\":").append(r.totalPenurunanBaterai);
            b.append('}');
        }

        b.append("},\"perHari\":{");
        pertama = true;
        for (RingkasanHari r : perHari.values()) {
            if (!pertama) b.append(',');
            pertama = false;
            b.append(escapeJson(r.tanggal)).append(":{");
            b.append("\"jumlahKejadian\":").append(r.jumlahKejadian);
            b.append(",\"totalKarakter\":").append(r.totalKarakter);
            b.append('}');
        }

        b.append("}}");
        return b.toString();
    }

    /** Serialisasi metadata untuk penyimpanan lokal aplikasi.
     *  Format SP1, satu kejadian per baris:
     *  waktuMs|profilId|kekuatan|karakter|durasiMs|batAwal|batAkhir
     *  Tidak ada isi chat/prompt/jawaban/nama/pengenal. */
    public synchronized String serialisasi() {
        StringBuilder b = new StringBuilder("SP1");
        for (Kejadian k : kejadian) {
            b.append('\n').append(k.waktuMs).append('|')
                    .append(k.profilId).append('|')
                    .append(k.kekuatan).append('|')
                    .append(k.panjangJawabanKarakter).append('|')
                    .append(k.durasiMs).append('|')
                    .append(k.bateraiPersenAwal).append('|')
                    .append(k.bateraiPersenAkhir);
        }
        return b.toString();
    }

    /** Muat dari serialisasi(); data rusak/baris tidak valid
     *  ditolak per baris tanpa crash, baris valid dipertahankan,
     *  retensi MAKS_KEJADIAN tetap berlaku. */
    public static StatistikPemakaian dariSerialisasi(String teks) {
        StatistikPemakaian s = new StatistikPemakaian();
        if (teks == null || teks.length() > 2000000) return s;
        String[] baris = teks.split("\n", -1);
        if (baris.length == 0 || !"SP1".equals(baris[0].trim())) return s;
        for (int i = 1; i < baris.length; i++) {
            String b = baris[i].trim();
            if (b.isEmpty()) continue;
            String[] f = b.split("\\|", -1);
            if (f.length != 7) continue;
            try {
                s.catat(Long.parseLong(f[0]), f[1], f[2],
                        Integer.parseInt(f[3]), Long.parseLong(f[4]),
                        Integer.parseInt(f[5]), Integer.parseInt(f[6]));
            } catch (RuntimeException ditolak) {
                // baris rusak ditolak aman; lanjut baris berikut
            }
        }
        return s;
    }

    public synchronized void hapusSemua() {
        kejadian.clear();
    }

    public synchronized int jumlahKejadian() {
        return kejadian.size();
    }

    private static boolean validProfil(String profilId) {
        if (profilId == null) return false;
        for (String p : PROFIL_VALID) {
            if (p.equals(profilId)) return true;
        }
        return false;
    }

    private static boolean validKekuatan(String kekuatan) {
        if (kekuatan == null) return false;
        for (String k : KEKUATAN_VALID) {
            if (k.equals(kekuatan)) return true;
        }
        return false;
    }

    private static boolean validBaterai(int baterai) {
        return baterai == -1 || (baterai >= 0 && baterai <= 100);
    }

    private static double median(List<Long> nilai) {
        if (nilai.isEmpty()) return 0.0;
        List<Long> salinan = new ArrayList<Long>(nilai);
        Collections.sort(salinan);
        int tengah = salinan.size() / 2;
        if (salinan.size() % 2 == 1) {
            return salinan.get(tengah).doubleValue();
        }
        long bawah = salinan.get(tengah - 1);
        long atas = salinan.get(tengah);
        return (bawah / 2.0) + (atas / 2.0);
    }

    static String tanggalDariEpochMs(long epochMs) {
        long hariEpoch = Math.floorDiv(epochMs, 86400000L);
        long hari = hariEpoch + 719468L;

        long era = Math.floorDiv(hari, 146097L);
        long hariEra = hari - era * 146097L;
        long tahunEra = (hariEra - hariEra / 1460 + hariEra / 36524
                - hariEra / 146096) / 365;
        long tahun = tahunEra + era * 400L;
        long hariTahun = hariEra - (365L * tahunEra + tahunEra / 4
                - tahunEra / 100);
        long bulanGeser = (5L * hariTahun + 2L) / 153L;
        long hariBulan = hariTahun - (153L * bulanGeser + 2L) / 5L + 1L;
        long bulan = bulanGeser < 10L ? bulanGeser + 3L : bulanGeser - 9L;
        long tahunFinal = bulan <= 2L ? tahun + 1L : tahun;

        return format4(tahunFinal) + "-" + format2(bulan) + "-" + format2(hariBulan);
    }

    private static String format2(long nilai) {
        return nilai < 10L ? "0" + nilai : Long.toString(nilai);
    }

    private static String format4(long nilai) {
        if (nilai < 0L) {
            String s = BigInteger.valueOf(nilai).abs().toString();
            while (s.length() < 4) s = "0" + s;
            return "-" + s;
        }
        String s = Long.toString(nilai);
        while (s.length() < 4) s = "0" + s;
        return s;
    }

    private static String formatDouble(double nilai) {
        if (Double.isNaN(nilai) || Double.isInfinite(nilai)) return "0";
        return Double.toString(nilai);
    }

    private static String escapeJson(String teks) {
        StringBuilder b = new StringBuilder();
        b.append('"');
        if (teks != null) {
            for (int i = 0; i < teks.length(); i++) {
                char c = teks.charAt(i);
                switch (c) {
                    case '"': b.append("\\\""); break;
                    case '\\': b.append("\\\\"); break;
                    case '\b': b.append("\\b"); break;
                    case '\f': b.append("\\f"); break;
                    case '\n': b.append("\\n"); break;
                    case '\r': b.append("\\r"); break;
                    case '\t': b.append("\\t"); break;
                    default:
                        if (c < 0x20 || Character.isSurrogate(c)) {
                            b.append("\\u");
                            String hex = Integer.toHexString(c);
                            for (int j = hex.length(); j < 4; j++) b.append('0');
                            b.append(hex);
                        } else {
                            b.append(c);
                        }
                }
            }
        }
        b.append('"');
        return b.toString();
    }
}
