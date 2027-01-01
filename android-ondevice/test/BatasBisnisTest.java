package id.rusaai.ondevice;

import java.util.Locale;
import static id.rusaai.ondevice.RumusBisnis.*;

/** Black-box regressions for money, language, privacy and safe defaults. */
public final class BatasBisnisTest {
    private static int runs,failed;
    static void ok(String item,boolean check){
        runs++;
        if(!check)failed++;
        System.out.println((check?"PASS ":"FAIL ")+item);
    }
    static void block(String label,String raw){
        try{UsulRumus.baca(raw);ok(label,false);}catch(IllegalArgumentException refused){ok(label,true);}
    }
    static void read(String label,String raw,String expected){
        try{
            UsulRumus u=UsulRumus.baca(raw);
            ok(label, u.rumus.hitung(u.isi).utama.equals(expected));
        }catch(IllegalArgumentException refused){ok(label,false);}
    }
    public static void main(String[] args){
        String target=ROAS.hitung("100","100","30").utama;
        String report=Bisnis361.analyze(new String[]{"1000000","700000","300001","1000000","700000","","",""},null,"").marketing;
        System.out.println("ROAS example: "+target+"; "+report.split("\\n")[1]);
        ok("ROAS lower bound",target.equals("3,34×"));
        ok("ROAS exact",ROAS.hitung("500","400","25").utama.equals("5×"));
        ok("ROAS report bound",report.contains("impas 3,34×"));
        ok("ROAS small loss",report.contains("−Rp1"));
        ok("zero ad",Bisnis361.analyze(new String[]{"0","0","0","","","","",""},null,"").marketing.contains("tidak dihitung"));
        ok("loss not disguised as zero",MARGIN.hitung("1000000","0","0","1000001").utama.contains("−"));
        ok("gain not disguised as zero",!MARGIN.hitung("1000000","0","0","999999").utama.equals("0%"));
        ok("break-even remains zero",MARGIN.hitung("1000000","0","0","1000000").utama.equals("0%"));
        ok("approval threshold retains precision",POTONGAN.hitung("18,9999","10","10").detail.contains("18,9999%"));
        ok("threshold comparison not rounded",POTONGAN.hitung("18,9999","10","10").utama.startsWith("Perlu"));
        ok("signed rupiah",KANIBAL.hitung("3","5","4","2").detail.contains("−Rp2"));
        ok("fullwidth calculator",Bisnis361.calculator("＠ｐｒｅｓｉｓｉ \u00a0Harga")==0);
        ok("NBSP leading",Bisnis361.calculator("\u00a0@affiliate data")==1);
        ok("format within keyword",Bisnis361.calculator("@afi\u200Bliasi data")==2);
        ok("sales command normalized",Bisnis361.mode("＠ＳＡＬＥＳ   data")==3);
        ok("unknown keyword not matched",Bisnis361.calculator("@presisiX data")==-1);
        ok("ordinary chat not command",Bisnis361.calculator("halo @presisi angka")==-1);
        String q="Harga daftar Rp1.000.000 dipotong 15%, lalu 10% dari sisa. Biaya barang Rp612.000. Margin?";
        read("baseline margin",q,"20%");
        read("rupiah shorthand",q.replace("Rp1.000.000","1 jt").replace("Rp612.000","612 rb"),"20%");
        read("percentage word",q.replace("%"," persen"),"20%");
        read("simple final price","Harga jual bersih Rp100.000, HPP Rp75.000. Margin?","25%");
        read("final price reverse","HPP Rp75.000, harga jual akhir Rp100.000. Berapa margin?","25%");
        read("non-breaking space",q.replace("Rp612.000","Rp\u00a0612.000"),"20%");
        read("old second case","Harga Rp500 ribu diskon 5% kemudian 20% dari sisa. HPP Rp190 ribu. Margin?","50%");
        block("foreign unit",q.replace("Rp1.000.000","1 juta dolar"));
        block("foreign symbol",q.replace("Rp612.000","€612 ribu"));
        block("accounting negative",q.replace("Rp612.000","(Rp612.000)"));
        block("ambiguous decimal",q.replace("Rp1.000.000","Rp1,000"));
        block("repeated unit",q.replace("Rp1.000.000","Rp1 juta ribu"));
        block("negated cost",q.replace("Biaya barang","Biaya barang bukan"));
        block("ambiguous input",q.replace("Rp1.000.000","Rp1.000.000 – Rp2.000.000"));
        block("bad grouping",q.replace("Rp612.000","Rp61.2.000"));
        block("extra digits",q+" Biaya 2.");
        block("mixed digits",q+" Tambah ٧.");
        block("hidden text",q.replace("Rp612.000","\u202eRp612.000"));
        block("negative dash",q.replace("Rp612.000","–Rp612.000"));
        block("missing original price",q.replace("Harga daftar Rp1.000.000","Ongkir Rp1.000.000. Harga daftar"));
        block("ambiguous currency quantity",q.replace("Rp612.000","Rp612.000 kg"));
        block("revised price",q+" Ralat.");
        block("wrong expense order","Biaya Rp1.000.000, harga diskon 15% lalu 10% dari sisa. Biaya kirim Rp612.000. Margin?");
        block("wrong simple semantics","Harga beli Rp100.000 HPP Rp75.000 margin?");
        block("wrong simple fee","Harga jual bersih Rp100.000, ongkir Rp75.000. Margin?");
        block("unknown discount","Harga jual bersih Rp100.000, diskon belum tahu. HPP Rp75.000. Margin?");
        block("unpriced change",q+" Kurangi ongkir.");
        block("partial rounding",q.replace("Rp612.000","Rp612.000,01"));
        block("large input","x".repeat(601));
        block("bad extra whitespace",q+"\n\n987");
        String mitra="Uji dua kelompok sama besar: 320 order dengan mitra dan 240 tanpa mitra. Kontribusi sebelum komisi Rp35 ribu. Tarif Rp10 ribu untuk seluruh order.";
        read("affiliate stays local",mitra,"−Rp400.000");
        block("unequal groups",mitra.replace("sama besar","tidak sama besar"));
        block("partial commission",mitra.replace("untuk seluruh","tidak untuk seluruh"));
        block("wrong fee scope",mitra.replace("seluruh order","seluruh order pertama saja"));
        block("currency discount conflict",mitra.replace("Rp10 ribu","Rp10 ribu bukan tarif final"));
        block("buyer rather than order",mitra.replace("320 order","320 klik"));
        block("ambiguous gross net",mitra.replace("sebelum komisi","bukan sebelum komisi"));
        block("incomplete experiment",mitra.replace("240 tanpa mitra","240 tanpa mitra masih perkiraan"));
        read("proportional fee not order count","Komisi 10% dengan batas Rp30 ribu per pesanan. Pesanan sah: Rp100 ribu, Rp200 ribu dan Rp600 ribu.","Rp60.000");
        String p="100 klik, 0 tidak sah, 10 order, 0 dibatalkan, 0 diretur, komisi ";
        String ask=". Penghasilan per klik?";
        String correct=p+"Rp10.000 per order"+ask;
        read("EPC unit after amount",correct,"Rp1.000");
        read("EPC unit first",p+"per order Rp10.000"+ask,"Rp1.000");
        read("EPC aliases",p.replace("order","pesanan")+"per pesanan: 10 rb"+ask,"Rp1.000");
        read("EPC distinct returns","Dari 2.500 klik, 500 tidak sah. Ada 100 order, 15 dibatalkan dan 5 lainnya diretur penuh. Komisi final Rp18 ribu per order tersisa. Berapa penghasilan per klik sah?","Rp720");
        read("EPC explicit zero",p+"Rp0 per order"+ask,"Rp0");
        block("EPC total",p+"total Rp100.000"+ask);
        block("EPC total for all",p+"Rp100.000 untuk semua order"+ask);
        block("EPC missing unit",p+"Rp10.000"+ask);
        block("EPC pending",p+"per order Rp10.000 masih pending. Sudah cair berapa per klik?");
        block("EPC not paid",p+"per order Rp10.000 belum cair. Penghasilan cair per klik?");
        block("EPC payout not confirmed",p+"Rp10.000 per order. Pendapatan cair per klik?");
        block("EPC costs unknown",correct.replace("klik?","klik setelah biaya?"));
        block("EPC different cohorts",correct+" Biaya periode lain.");
        block("EPC reversal",correct+" Terdapat pembalikan sebagian.");
        block("EPC cancellation overlap",correct.replace("0 dibatalkan, 0 diretur","1 dibatalkan, 1 diretur"));
        block("EPC invalid clicks",correct.replace("0 tidak sah","100 tidak sah"));
        block("EPC no clicks",correct.replace("100 klik","0 klik"));
        block("EPC missing denominator",correct.replace("100 klik, ",""));
        block("EPC wrong binding",correct.replace("100 klik, 0 tidak sah","100 klik tidak sah, 0 klik sah"));
        block("EPC refunded more than orders",correct.replace("0 diretur","11 diretur"));
        block("EPC ledger unsupported","Komisi cair Rp120.000, pembalikan terkonfirmasi Rp20.000, tertunda Rp30.000, biaya kohor Rp35.000, 100 klik sah. Berapa komisi bersih, kontribusi dan EPC cair?");
        ok("EPC warning",EPC.hitung("100","0","10","0","0","10000").detail.contains("bukan bukti pencairan"));
        Locale before=Locale.getDefault();
        try{for(Locale loc:new Locale[]{Locale.FRANCE,Locale.US,Locale.forLanguageTag("ar-EG"),Locale.forLanguageTag("id-ID")}){
            Locale.setDefault(loc);read("locale "+loc,q,"20%");
        }}finally{Locale.setDefault(before);}
        System.out.printf("BOUNDARIES: %d/%d PASS, %d FAIL%n",runs-failed,runs,failed);
        if(failed>0)throw new AssertionError(failed+" checks failed");
    }
}
