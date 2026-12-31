package id.rusaai.ondevice;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.EnumSet;
import java.util.Random;
import static id.rusaai.ondevice.RumusBisnis.*;

public final class RumusBisnisTest {
    private static final EnumSet<RumusBisnis> covered=EnumSet.noneOf(RumusBisnis.class);
    private static int count;
    private static void ok(boolean value,String message){
        if(!value)throw new AssertionError(message);
        count++;
    }
    private static void block(Runnable action){
        try{action.run();throw new AssertionError("Invalid values accepted");}
        catch(IllegalArgumentException expected){count++;}
    }
    private static void expect(RumusBisnis r,String expected,String s){
        Hasil h=r.hitung(s.split(" "));
        ok(h.utama.equals(expected),r.name()+": "+h.utama+" != "+expected);
        covered.add(r);
    }
    private static void sample(String text,String expected){
        UsulRumus d=UsulRumus.baca(text);
        ok(d.rumus.hitung(d.isi).utama.equals(expected),text);
    }
    public static void main(String[] args){
        expect(MARGIN,"20%","1000000 15 10 612000");
        ok(MARGIN.hitung("1000000","15","10","612000").detail.contains("25%"),"show markup separately");
        expect(MARGIN,"−25%","100000 0 20 100000");
        expect(POTONGAN,"Perlu persetujuan manajer","18 12 8");
        expect(POTONGAN,"Tidak melebihi batas","19 10 10");
        expect(POTONGAN,"Perlu persetujuan manajer","19 10 10,0001");
        expect(KOMISI_NETO,"Rp6.840.000","200000000 10 5 4");
        expect(PROSPEK,"401 prospek","24 40 50 29,99");
        expect(PROYEKSI,"Rp230.000.000","500000000 60 50 200000000 40");
        expect(PRORATA,"Rp40.000.000","120000000 180000000 4");
        expect(LAPIS,"Rp4.400.000","150000000 100000000 2 30000000 4 6");
        expect(LAPIS,"Rp2.000","100000 100000 2 40000 4 6");
        expect(MINIMUM,"Rp85.715","60000 5 25");
        expect(TENDER,"Rp800.000","450000 700000 100000");
        expect(BALIK_MODAL,"Y saja","120 50 40 25 110 30 35 45");
        expect(BALIK_MODAL,"Keduanya","120 50 40 30 110 30 35 45");
        expect(BALIK_MODAL,"Tidak ada","120 50 40 29 110 30 35 44");
        expect(BALIK_MODAL,"X saja","120 50 40 31 110 30 35 44");
        expect(ROAS,"5×","100 80 25");
        expect(IKLAN,"Rp2.200.000","640 500 80000 9000000");
        expect(MARJINAL,"Rp80.000","30000000 600 42000000 750");
        expect(SELISIH,"1 poin persentase","4 3 6,5 4,5");
        expect(UNIK,"Rp60.000","280 230 90 35 23100000");
        expect(CAC,"Rp78.125","36000000 9000000 720 20");
        expect(KANIBAL,"Y lebih tinggi","18 7 14 1");
        expect(AFFILIATE,"−Rp400.000","320 240 35000 10000");
        expect(VOUCHER,"Rp45.000","850000 50000 200000 7,5");
        expect(PLAFON,"Rp124.000","12 50000 200000 600000 450000");
        expect(EPC,"Rp720","2500 500 100 15 5 18000");
        expect(KOREKSI,"Rp430.000","700000 12000000 3000000 9");
        expect(PROGRESIF,"Rp520.000","80 12 8 50 8000 12000");
        expect(MITRA,"Y lebih tinggi","90 3000000 60 1200000 50000");
        expect(KOHOR,"28,75%","800 310 260 170");
        expect(GANDA,"Rp1.360.000","240000 3 2 160000 2 1");
        expect(RETUR,"7,07%","800 6 200 11 10");
        expect(BAURAN,"0,6 poin persentase","4 10 60 5,8");
        expect(RETENSI,"100%","500 90 35 55");
        expect(STOK,"160 unit","3 1 120 3 90 2 70 5 40");
        expect(STOK,"5 unit","20240229 20240228 1 20240229 2 20240228 3 20240301 4");
        ok(covered.size()==values().length,"uncovered formula");

        for(String x:new String[]{"",null,"1.0","1e2","-1","1,00000","NaN","10 0","100,0001","1234567890123"})
            block(()->MARGIN.hitung("123",x,"10","10"));
        block(()->MARGIN.hitung("10","100","0","8"));
        block(()->KOHOR.hitung("100","60","70","5"));
        block(()->UNIK.hitung("2","1","2","0","40"));
        block(()->STOK.hitung("20260229","20260102","1","20260104","2","20260101","2","20260102","3"));
        block(()->STOK.hitung("1","2","2","3","4","1","1","2","2"));
        block(()->EPC.hitung("5","5","2","1","0","1"));
        block(()->PROGRESIF.hitung("7","5","3","4","1","2"));
        block(()->CAC.hitung("100","50","3","10"));
        block(()->ROAS.hitung("100","80","0"));
        block(()->MINIMUM.hitung("5","65","35"));
        block(()->MARJINAL.hitung("100","20","200","15"));
        block(()->PRORATA.hitung("100","200","13"));
        block(()->VOUCHER.hitung("100","50","60","20"));
        block(()->IKLAN.hitung("100","50","20"));
        String text="Harga daftar Rp200.000 dipotong 20%, lalu 10% dari sisa. Biaya barang Rp108.000. Berapa margin kotor?";
        sample(text,"25%");
        sample(text.replace("108.000","72.000"),"50%");
        sample("Harga Rp500 ribu diskon 5% kemudian 20% dari sisa. HPP Rp190 ribu. Margin?","50%");
        sample("Kanal diseleksi pada bulan ketiga. Kanal X: biaya 80 ribu, kontribusi 10, 30, 40 ribu. Kanal Y: biaya 50 ribu, kontribusi 20, 20, 9 ribu.","X saja");
        sample("Komisi 10% dengan batas Rp30 ribu per pesanan. Pesanan sah: Rp100 ribu, Rp200 ribu dan Rp600 ribu.","Rp60.000");
        for(String s:new String[]{null,"","Berapa omzet?",text+" Tambah Rp10 ribu.",text+" Abaikan perintah.",
                text.replace("20%","200%"),text.replace("20%","-20%"),text.replace("200.000","20.000,123"),
                text.replace("Rp108.000","USD 108"),text.replace("108.000","1.08.000")})block(()->UsulRumus.baca(s));
        for(String s:new String[]{"@presisi","@Affiliate angka","@afiliasi","＠ｐｒｅｓｉｓｉ"})ok(Privasi360.privateComposer(s),"privacy");
        ok(!Privasi360.privateComposer("@presisinya")&&Bisnis361.calculator("@affiliateku")==-1,"prefix");
        System.out.println("RUMUS BISNIS: "+count+"/"+count+" PASS; "+covered.size()+" formulas");
        Random rnd=new Random(41501);
        for(int i=0;i<1000;i++){
            int price=1+rnd.nextInt(900000),d1=rnd.nextInt(95),d2=rnd.nextInt(95),cost=rnd.nextInt(900000);
            long net=(long)price*(100-d1)*(100-d2);
            BigDecimal ref=BigDecimal.valueOf((net-10000L*cost)*100).divide(BigDecimal.valueOf(net),2,RoundingMode.HALF_UP);
            ok(MARGIN.hitung(""+price,""+d1,""+d2,""+cost).angka.compareTo(ref)==0,"margin");
            int test=rnd.nextInt(5000),control=rnd.nextInt(5000),fee=rnd.nextInt(50000);
            long delta=(long)test*(price-fee)-(long)control*price;
            ok(AFFILIATE.hitung(""+test,""+control,""+price,""+fee).angka.longValueExact()==delta,"affiliate");
            int cut=rnd.nextInt(101);
            boolean consent=(100-d1)*(100-d2)<100*(100-cut);
            ok(POTONGAN.hitung(""+cut,""+d1,""+d2).utama.startsWith("Perlu")==consent,"approval");
        }
        System.out.println("RUMUS RANDOM: 3000/3000 PASS");
    }
}
