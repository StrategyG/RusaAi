package id.rusaai.ondevice;
import java.util.*;
public final class BantuTepatTest {
    static int n;
    static void ok(boolean v){n++;if(!v)throw new AssertionError("check #"+n);}
    static BantuTepat.Result ask(String s){return BantuTepat.answer("@tepat "+s);}
    static void eq(String s,String title,String exact){BantuTepat.Result r=ask(s);ok(title.equals(r.title)&&exact.equals(r.text));}
    public static void main(String[] args) {
        for(String s:new String[]{"@tepat","@TePat ambil"," @TEPAT","＠ｔｅｐａｔ hasil","@tepa\u200bt hasil"})ok(BantuTepat.accepts(s)&&Privasi360.privateComposer(s));
        ok(!BantuTepat.accepts(null));ok(!BantuTepat.accepts("halo @tepat"));
        for(String s:new String[]{"admin dan harga margin","jangan hitung","akses akun dan baca PDF","baca email","cek stok, kota","ambil admin","ambil stok | stok: 1;Stok: 2","ambil stok | stok: 123456","cek sandi | sandi: isi","cek lokasi | lokasi: https://test.invalid","cek nama | nama: a@example.org","ambil admin | admin: Budi; PIN: 42","draf | stok | stok gratis | Jumat","draf | retur | produk | kapan","draf | stok | produk","draf | stok | barang | Senin | token","cek nama,nama | nama: A","cek unit | unit: 4:2","cek toko | toko: Tutup;","cek kota | kota:\tBanda","cek telepon | telepon: 123-45-67"}){
            ok("Perlu diperjelas".equals(ask(s).title));
        }
        ok("Perlu diperjelas".equals(ask(String.join("",Collections.nCopies(1801,"a"))).title));
        for(String s:new String[]{"","N/A","Belum ada","null","-","  "})ok("Belum lengkap".equals(ask("cek lokasi | lokasi: "+s).title));
        eq("ambil harga | produk: sabun; harga: 0","Nilai dari isian","0");
        eq("cek warna, ukuran | warna: hijau","Belum lengkap","Perlu diisi: ukuran.");
        eq("draf | harga | kain katun | besok","Draf · belum dikirim","Mohon konfirmasi harga kain katun untuk besok. Terima kasih.");
        String[] intents={"daftar layanan","siapa editor toko","materi di PDF","berapa margin","hitung 5 + 6"};
        String[] rout={"@platform","@akun","@pustaka","@presisi","@hitung"};
        String[] day={"Senin","Selasa","Rabu","Kamis","Jumat","Sabtu","Minggu"};
        String[] type={"kondisi","harga","stok","kemasan","retur"};
        String[] item={"tas","meja","sepeda","susu","topi","kursi","termos","kertas","sabun","gelas"};
        Random rand=new Random(31577);
        for(int i=0;i<50;i++){
            int g=i%5;String name="Contoh "+i,cmd=intents[g]+" "+name;
            ok(ask(cmd).text.startsWith(rout[g]+"\n")&&ask("Bantu saya: "+cmd+"?").text.startsWith(rout[g]+"\n"));
            String x="SKU-"+(310+i);int a=rand.nextInt(60);
            eq("ambil sku | lokasi: "+name+"; jumlah: "+a+"; sku: "+x,"Nilai dari isian",x);
            eq("ambil SKU | SKU: "+x+"; jumlah: "+a+"; lokasi: "+name,"Nilai dari isian",x);
            String t=type[g],d=day[i%7],p=item[i%10],answer="Mohon konfirmasi "+t+" "+p+" untuk "+d+". Terima kasih.";
            eq("draf | "+t+" | "+p+" | "+d,"Draf · belum dikirim",answer);
            eq("DRAF|"+t.toUpperCase(Locale.ROOT)+"|"+p+"|"+d.toLowerCase(Locale.ROOT),"Draf · belum dikirim",answer);
            boolean complete=i%2==0;
            String tail=complete?"stok: "+a:"harga: "+a;
            String title=complete?"Lengkap":"Belum lengkap";
            ok(title.equals(ask("cek sku, stok | sku: "+x+"; "+tail).title)&&title.equals(ask("cek STOK, sku | "+tail+"; sku: "+x).title));
        }
        System.out.println("BANTU TEPAT: "+n+"/"+n+" PASS; 200 paired structured scenarios; synthetic, not Qwen");
    }
}
