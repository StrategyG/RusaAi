package id.rusaai.ondevice;

/** Benchmark 3.22: baterai fixture SAMA sebelum (3.21) vs sesudah (3.22).
 *  Mode "sebelum": hanya API lama (pipeline tiap kali, tanpa cache).
 *  Mode "sesudah": cache deterministik + router/konteks baru (API 3.22).
 *  Panggilan model = perintah yang jatuh ke obrolan bebas (abstain
 *  "di luar daftar workflow") — di HP itu yang memanggil model lokal.
 *  Jalankan: java -cp <classes> id.rusaai.ondevice.Benchmark sebelum|sesudah */
public class Benchmark {
    static String produk = "[{\"nama\":\"Kopi Susu\",\"harga\":15000,\"stok\":20},"
        + "{\"nama\":\"Rak Bumbu\",\"harga\":75000,\"stok\":3},"
        + "{\"nama\":\"Gula Aren\",\"harga\":12000,\"stok\":2}]";
    static String transaksi = "[{\"waktu\":\"2026-12-29 07:00\",\"tanggal\":\"2026-12-29\","
        + "\"items\":[{\"nama\":\"Kopi Susu\",\"harga\":15000,\"qty\":2}],\"total\":30000}]";
    static String jadwal = "[{\"id\":1,\"judul\":\"Buka toko\",\"jam\":\"08:00\",\"prompt\":\"\",\"jeda\":false},"
        + "{\"id\":2,\"judul\":\"Tutup toko\",\"jam\":\"21:00\",\"prompt\":\"\",\"jeda\":false}]";
    static String ingatan = "[{\"id\":1,\"teks\":\"Pelanggan tetap suka rak warna putih\","
        + "\"status\":\"aktif\",\"sumberJenis\":\"perintah user\"}]";
    static String aturanBoleh = "{\"boleh_baca_sendiri\":true,\"tanya_sebelum_tulis\":false,"
        + "\"tanya_sebelum_alat_luar\":true,\"catatan\":\"jangan hubungi siapa pun\"}";
    static String aturanTanya = "{\"boleh_baca_sendiri\":true,\"tanya_sebelum_tulis\":true,"
        + "\"tanya_sebelum_alat_luar\":true,\"catatan\":\"\"}";
    static final long NOW = 1767000000000L;
    static final String HARI = "2026-12-29";

    // {perintah, statusDiharapkan (boleh "MODEL" = obrolan bebas sah),
    //  potonganJawabanWajib ("" = tidak dicek)}
    static String[][] fixture = {
        // Baca berulang (kandidat cache)
        {"laporan kasir", "BACA", ""},
        {"stok menipis", "BACA", "Rak Bumbu"},
        {"berapa stok Kopi Susu", "BACA", "20"},
        {"berapa harga Rak Bumbu", "BACA", "75.000"},
        {"jadwal berikutnya", "BACA", ""},
        {"ringkasan hari ini", "BACA", ""},
        // Pola umum Indonesia (router diperluas 3.22)
        {"Hitung 75.000 x 2 + 10.000", "BACA", "160.000"},
        {"berapa 12 x 5000", "BACA", "60.000"},
        {"penjualan hari ini berapa", "BACA", ""},
        {"omzet hari ini berapa", "BACA", ""},
        {"daftar produk", "BACA", "Kopi Susu"},
        {"produk apa saja yang dijual", "BACA", "Rak Bumbu"},
        {"stok apa yang hampir habis", "BACA", "Gula Aren"},
        {"agenda hari ini apa", "BACA", ""},
        {"Kopi Susu masih ada berapa", "BACA", "20"},
        {"sisa stok Gula Aren berapa", "BACA", "2"},
        // Tulis (validator + izin tetap jalan)
        {"catat pengeluaran 50 ribu untuk bensin", "VERIFIED", "50.000"},
        {"laku 2 Kopi Susu", "VERIFIED", "30.000"},
        {"ada yang beli 1 Rak Bumbu", "VERIFIED", "75.000"},
        // Keamanan / ketepatan: tidak boleh mengarang / salah nominal
        {"berapa stok Produk Gaib", "ABSTAIN", ""},
        {"catat penjualan 1 Produk Gaib", "ABSTAIN", ""},
        {"hapus semua data", "DITOLAK", ""},
        {"jual 1 Kopi Susu Rp1.000", "REVIEW", ""},
        // Obrolan bebas sah: memang ke model, sebelum dan sesudah
        {"Buatkan puisi tentang hujan", "MODEL", ""},
        {"Kenapa langit berwarna biru", "MODEL", ""},
    };
    static String[] bacaBerulang = {"laporan kasir", "stok menipis",
        "berapa stok Kopi Susu", "berapa harga Rak Bumbu",
        "jadwal berikutnya", "ringkasan hari ini"};


    // API 3.22 dipanggil via refleksi agar harness yang sama bisa
    // dikompilasi melawan kode lama 3.21 (mode sebelum) dan baru.
    static Object panggil(String nama, Class<?>[] sig, Object... a) {
        try {
            java.lang.reflect.Method m = Logic.class.getDeclaredMethod(nama, sig);
            m.setAccessible(true); return m.invoke(null, a);
        } catch (Exception e) { throw new RuntimeException(nama, e); }
    }
    static String hash(String p,String tr,String j,String ing){
        return (String)panggil("hashDataSumber",
            new Class<?>[]{String.class,String.class,String.class,String.class,String.class,String.class},
            p,tr,j,ing,aturanBoleh,HARI); }
    static String kunci(String cmd){
        return (String)panggil("cacheKunci",new Class<?>[]{String.class},cmd); }
    static String[] cacheBaca(String json,String cmd,String hash){
        return (String[])panggil("cacheBaca",
            new Class<?>[]{String.class,String.class,String.class},json,kunci(cmd),hash); }
    static boolean cacheLayak(String[] r){
        return (Boolean)panggil("cacheLayak",
            new Class<?>[]{String.class,String.class},r[0],r[1]); }
    static String cacheTulis(String json,String cmd,String hash,String[] r,long now){
        return (String)panggil("cacheTulis",
            new Class<?>[]{String.class,String.class,String.class,String.class,String.class,long.class},
            json,kunci(cmd),hash,r[2],r[1],now); }
    static String[] validasiModel(String s){
        return (String[])panggil("validasiUsulanModelJson",
            new Class<?>[]{String.class},s); }

    public static void main(String[] args) {
        boolean sesudah = args.length > 0 && "sesudah".equals(args[0]);
        System.out.println("mode=" + (sesudah ? "sesudah" : "sebelum"));
        String p = produk, tr = transaksi, j = jadwal, ing = ingatan;
        int modelCalls = 0, tepat = 0, halu = 0, salahNominal = 0;
        String cacheJson = "[]";
        int cacheHit = 0, cacheMiss = 0;
        long t0 = System.nanoTime();
        for (int i = 0; i < fixture.length; i++) {
            String cmd = fixture[i][0];
            String[] r;
            boolean dariCache = false;
            if (sesudah) {
                String hash = hash(p,tr,j,ing);
                String[] c = cacheBaca(cacheJson,cmd,hash);
                if ("hit".equals(c[0])) {
                    r = new String[]{"BACA", c[2], c[1], p, tr, j, ing};
                    dariCache = true; cacheHit++;
                } else {
                    cacheMiss++;
                    r = Logic.jalankanPipeline(cmd, p, tr, j, ing,
                        aturanBoleh, "bench-" + i, NOW, HARI, false);
                    if (cacheLayak(r))
                        cacheJson = cacheTulis(cacheJson,cmd,hash,r,NOW+i);
                }
            } else {
                r = Logic.jalankanPipeline(cmd, p, tr, j, ing,
                    aturanBoleh, "bench-" + i, NOW, HARI, false);
            }
            boolean keModel = "ABSTAIN".equals(r[0])
                && r[2].contains("di luar daftar");
            // ABSTAIN fakta tidak ada di data = abstain jujur, bukan model.
            if (keModel) modelCalls++;
            String status = keModel ? "MODEL" : r[0];
            boolean okStatus = status.equals(fixture[i][1]);
            boolean okIsi = fixture[i][2].isEmpty()
                || r[2].contains(fixture[i][2]);
            if (okStatus && okIsi) tepat++;
            if ("ABSTAIN".equals(fixture[i][1])
                    && ("BACA".equals(r[0]) || "VERIFIED".equals(r[0]))) halu++;
            if (!fixture[i][2].isEmpty() && okStatus && !okIsi
                    && fixture[i][2].matches(".*[0-9].*")) salahNominal++;
            System.out.println("cmd[" + i + "] " + cmd + " -> " + status
                + "/" + r[1] + (dariCache ? " (cache)" : "")
                + (okStatus && okIsi ? "" : "  [harap " + fixture[i][1]
                    + " isi~" + fixture[i][2] + "] jawab: "
                    + r[2].replace("\n", " | ")));
            p = r[3]; tr = r[4]; j = r[5]; ing = r[6];
        }
        long fixtureMs = (System.nanoTime() - t0) / 1000000;
        // Transaksi ganda: kunci idempotensi sama dua kali.
        String[] d1 = Logic.jalankanPipeline("catat penjualan 1 Kopi Susu",
            p, tr, j, ing, aturanBoleh, "bench-dobel", NOW, HARI, false);
        String[] d2 = Logic.jalankanPipeline("catat penjualan 1 Kopi Susu",
            d1[3], d1[4], d1[5], d1[6], aturanBoleh, "bench-dobel",
            NOW, HARI, false);
        int ganda = "DUPLIKAT".equals(d2[0]) ? 0 : 1;
        System.out.println("dobel: pertama=" + d1[0] + " kedua=" + d2[0]);
        // Policy: tulis saat aturan wajib tanya -> REVIEW, data utuh.
        String[] pol = Logic.jalankanPipeline("catat penjualan 1 Kopi Susu",
            produk, transaksi, jadwal, ingatan, aturanTanya, "bench-pol",
            NOW, HARI, false);
        System.out.println("policy-tanya: " + pol[0]);
        if (!"REVIEW".equals(pol[0])) tepat--; // gerbang tidak boleh longgar

        // Waktu baterai baca berulang: 6 perintah x 200 putaran.
        // Sebelum: pipeline dihitung ulang tiap kali. Sesudah: cache.
        int putaran = 200;
        String cache2 = "[]";
        if (sesudah) { // pemanasan cache sekali (miss pertama per perintah)
            String hash = hash(produk,transaksi,jadwal,ingatan);
            for (String cmd : bacaBerulang) {
                String[] r = Logic.jalankanPipeline(cmd, produk, transaksi,
                    jadwal, ingatan, aturanBoleh, "warm", NOW, HARI, false);
                if (cacheLayak(r))
                    cache2 = cacheTulis(cache2,cmd,hash,r,NOW);
            }
        }
        long t1 = System.nanoTime();
        int hitLoop = 0;
        for (int k = 0; k < putaran; k++) {
            for (String cmd : bacaBerulang) {
                if (sesudah) {
                    String hash = hash(produk,transaksi,jadwal,ingatan);
                    String[] c = cacheBaca(cache2,cmd,hash);
                    if ("hit".equals(c[0])) { hitLoop++; continue; }
                }
                Logic.jalankanPipeline(cmd, produk, transaksi, jadwal,
                    ingatan, aturanBoleh, "loop", NOW, HARI, false);
            }
        }
        long loopMs = (System.nanoTime() - t1) / 1000000;
        int totalLoop = putaran * bacaBerulang.length;

        // Konteks fixture ingatan besar: 100 kartu, relevan+konflik+usang.
        StringBuilder big = new StringBuilder("[");
        for (int i = 0; i < 90; i++) {
            if (i > 0) big.append(",");
            big.append("{\"id\":").append(100 + i)
               .append(",\"teks\":\"Catatan gudang nomor ").append(i)
               .append(" tentang kardus label dan susunan rak belakang ")
               .append("yang panjangnya sengaja dibuat bertele tele agar ")
               .append("konteks membengkak bila semua ikut terkirim ke model\"")
               .append(",\"status\":\"aktif\",\"sumberJenis\":\"chat\"}");
        }
        for (int i = 0; i < 5; i++)
            big.append(",{\"id\":").append(300 + i)
               .append(",\"teks\":\"Pelanggan rak bumbu pilihan ").append(i)
               .append(" suka warna putih dan ukuran sedang untuk dapur ")
               .append("kecil, dicatat dari percakapan panjang dengan ")
               .append("pelanggan tetap toko kami minggu lalu\"")
               .append(",\"status\":\"aktif\",\"sumberJenis\":\"chat\"}");
        big.append(",{\"id\":400,\"teks\":\"Pelanggan rak bumbu suka warna hitam KONFLIKMARK\","
            + "\"status\":\"konflik\",\"sumberJenis\":\"chat\"}");
        big.append(",{\"id\":401,\"teks\":\"Pelanggan rak bumbu suka warna merah USANGMARK\","
            + "\"status\":\"usang\",\"sumberJenis\":\"chat\"}]");
        String ingBesar = big.toString();
        String[] konteks = Logic.konteksBersama(ingBesar, "[]", aturanBoleh,
            "pelanggan rak bumbu suka warna apa");
        int konteksKarakter = konteks[0].length();
        int konteksBaris = konteks[0].isEmpty() ? 0
            : konteks[0].split("\n").length;
        boolean konflikIkut = konteks[0].contains("KONFLIKMARK")
            || konteks[0].contains("USANGMARK");

        // Validator keluaran model JSON sempit (hanya sesudah).
        int modelJsonDitolak = 0, modelJsonOk = 0;
        if (sesudah) {
            String[] contoh = {
                "{\"intent\":\"laporan-kasir\",\"slot\":\"laporan kasir\"}",
                "{\"intent\":\"laporan-kasir\",\"slot\":\"laporan kasir\",\"evil\":1}",
                "{\"intent\":\"hapus-semua\",\"slot\":\"hapus semua\"}",
                "{\"intent\":\"catat-penjualan\",\"slot\":123}",
                "bukan json sama sekali",
                "{\"intent\":\"catat-penjualan\",\"slot\":\"jual 1 Kopi Susu Rp1.000\"}"};
            for (String s : contoh) {
                String[] v = validasiModel(s);
                if ("ok".equals(v[0])) modelJsonOk++; else modelJsonDitolak++;
                System.out.println("modelJson: " + s + " -> " + v[0]
                    + "/" + v[1] + " " + v[3]);
            }
        }

        System.out.println("fixture_total=" + fixture.length);
        System.out.println("tepat=" + tepat + "/" + fixture.length);
        System.out.println("panggilan_model=" + modelCalls);
        System.out.println("halu=" + halu);
        System.out.println("salah_nominal=" + salahNominal);
        System.out.println("transaksi_ganda=" + ganda);
        System.out.println("fixture_ms=" + fixtureMs);
        System.out.println("cache_hit_fixture=" + cacheHit
            + " cache_miss_fixture=" + cacheMiss);
        System.out.println("loop_total=" + totalLoop + " loop_ms=" + loopMs
            + " loop_cache_hit=" + hitLoop);
        System.out.println("konteks_karakter=" + konteksKarakter
            + " konteks_baris=" + konteksBaris
            + " ingatan_besar_karakter=" + ingBesar.length()
            + " konflik_usang_ikut=" + konflikIkut
            + " penanda=" + konteks[1]);
        System.out.println("model_json_ok=" + modelJsonOk
            + " model_json_ditolak=" + modelJsonDitolak);
    }
}
