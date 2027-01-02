package id.rusaai.ondevice;

/** Public-command regression tests. Synthetic queries only; never read device state. */
public final class Tepat9RegressionTest {
    private static int n;
    private static void check(boolean pass){
        if(!pass)throw new AssertionError("Tepat9 case "+(n+1));
        n++;
    }
    static void route(String menu,String query){
        String line="@tepat "+query;
        BantuTepat.Result r=BantuTepat.answer(line);
        check(Privasi360.privateComposer(line)&&"Saran menu".equals(r.title)
            &&r.text.startsWith("@"+menu+"\n")&&r.text.endsWith("Tidak ada tindakan otomatis.")
            &&!r.text.contains(query));
    }
    public static void main(String[] args){
        route("akun","Kapan catatan akses toko diperiksa terakhir kali?");
        route("pustaka","Mau meninjau file panduan baru");
        route("hitung","Operasi bagi: 648 dibagi 9");
        route("hitung","Hitung 256 - 123");
        route("presisi","Hitung hasil iklan dibanding pengeluarannya");
        route("presisi","Cek laba sesudah biaya kirim");
        route("platform","Lazada: apa syarat daftar sebagai penjual?");
        route("platform","Cara membuka akun baru untuk toko");
        route("pustaka","Di mana menu tambah bacaan?");
        route("pustaka","Cek folder buku, jangan diunduh.");
        check(BantuTepat.answer("@tepat Lihat folder buku tanpa impor").text.contains("Pratinjau saja"));
        for(String bad:new String[]{
            "pilih akun atau pustaka\nlihat PDF","Kirim notifikasi\npilih satu\ncek akun",
            "cek admin dan diskon","hapus file PDF tanpa impor","jangan lihat folder",
            "daftar akun dan lihat akses","ambil buku | buku: 123-456","akun 123 - 456",
            "ambil stok | stok: ١٢٣٤٥٦","ambil stok | stok: 1; STOK: 2",
            "ambil api_key | api_key: contoh","cek 123 456","nomor 1234 - 321",
            "Hitung 123-456","lihat file dan kirim","hitung 123 - 456 lalu kirim"
        }){
            BantuTepat.Result r=BantuTepat.answer("@tepat "+bad);
            check("Perlu diperjelas".equals(r.title)&&!r.text.contains(bad));
        }
        for(int i=100;i<250;i++){
            route("hitung","Tolong hitung "+(i+100)+" - "+i);
            route("presisi","Hitung omzet setelah diskon "+(i%50)+" persen");
            check("Perlu diperjelas".equals(BantuTepat.answer("@tepat ambil angka | angka: "+i+"-"+(i+100)).title));
        }
        System.out.println("TEPAT9: "+n+"/"+n+" PASS; local-only synthetic checks");
    }
}
