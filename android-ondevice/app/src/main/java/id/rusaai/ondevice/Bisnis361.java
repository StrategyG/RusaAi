package id.rusaai.ondevice;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Locale;

/** Aggregated, operator-entered data only. No storage, networking, model, or tool invocation. */
final class Bisnis361 {
    private Bisnis361(){}
    static final String[] FIELDS={"Omzet bersih","Biaya variabel tanpa iklan","Belanja iklan",
        "Omzet dari iklan","Biaya variabel dari iklan","Kunjungan","Masuk checkout","Pesanan dibayar"};
    static final String[] MODES={"Semua","BI","Marketing","Sales"};
    static final String[] BEFORE={"10000000","6000000","1000000","4000000","2400000","2000","250","100"};
    static final String[] NOW={"12000000","7800000","2000000","4000000","2400000","3000","400","120"};
    static final long MAX_MONEY=999999999999L, MAX_COUNT=99999999L;
    // Normalize only the command, never the operands. Full-width keyboards and
    // paste separators follow the same routing as protected drafts.
    private static boolean space(char c){
        return Character.isSpaceChar(c)||Character.isWhitespace(c);
    }
    private static int start(String s){
        int i=0;
        while(i<s.length()&&(space(s.charAt(i))||Character.getType(s.charAt(i))==Character.FORMAT))i++;
        return i;
    }
    private static int end(String s,int i){
        while(i<s.length()&&!space(s.charAt(i)))i++;
        return i;
    }
    private static String keyword(String s){
        int i=start(s),j=end(s,i);
        if(j-i>64)return "";
        return java.text.Normalizer.normalize(s.substring(i,j),java.text.Normalizer.Form.NFKC)
            .replaceAll("\\p{Cf}","").toLowerCase(Locale.ROOT);
    }
    static String argument(String s){
        int i=end(s,start(s));
        while(i<s.length()&&space(s.charAt(i)))i++;
        return s.substring(i).trim();
    }
    static int calculator(String raw){
        if(raw==null)return -1;
        String[] names={"@presisi","@affiliate","@afiliasi"};
        String text=keyword(raw);
        for(int i=0;i<names.length;i++){
            String name=names[i];
            if(text.equals(name))return i;
        }
        return -1;
    }
    static int mode(String raw){
        if(raw==null)return -1;
        String s=keyword(raw);
        String[] aliases={"@bisnis","@bi","@marketing","@sales","@pemasaran","@penjualan"};
        for(int i=0;i<aliases.length;i++){
            String k=aliases[i];
            if(s.equals(k))return i>3?i-2:i;
        }
        return -1;
    }
    static void require(boolean valid,String detail){
        if(!valid)throw new IllegalArgumentException(detail);
    }
    static boolean blank(String s){return s==null||s.trim().isEmpty();}
    static long number(String value,long cap,String label){
        require(!blank(value),label+" belum diisi.");
        String s=value.trim();
        require(s.length()<=12&&s.matches("[0-9]+"),label+": hanya angka bulat tanpa titik, koma, atau tanda.");
        long n=Long.parseLong(s);
        require(n<=cap,label+": angka terlalu besar.");
        return n;
    }
    static final class Period {
        final long rev,cost,ad,paidRev,paidCost,visits,checkout,orders,contribution;
        final boolean attributed,funnel;
        Period(String[] fields,String label){
            require(fields!=null&&fields.length==8,"Periksa jumlah kolom.");
            long[] v=new long[8];
            for(int i=0;i<8;i++)v[i]=i>=3&&blank(fields[i])?-1:number(fields[i],i<5?MAX_MONEY:MAX_COUNT,label+FIELDS[i]);
            rev=v[0];cost=v[1];ad=v[2];paidRev=v[3];paidCost=v[4];visits=v[5];checkout=v[6];orders=v[7];
            contribution=rev-cost-ad;
            attributed=paidRev>=0;
            require(attributed==(paidCost>=0),label+"isi kedua angka dari iklan atau kosongkan keduanya.");
            if(attributed){
                require(paidRev<=rev&&paidCost<=cost,label+"bagian iklan tidak boleh melebihi total toko.");
            }
            funnel=visits>=0;
            require(funnel==(checkout>=0)&&funnel==(orders>=0),label+"lengkapi ketiga angka penjualan atau kosongkan semuanya.");
            if(funnel){
                require(visits>=checkout&&checkout>=orders,label+"kunjungan ≥ checkout ≥ pesanan dibayar.");
                require(orders>0||rev==0,label+"omzet positif tanpa pesanan. Periksa cakupan data.");
            }
        }
    }
    static String money(long n){
        return (n<0?"−Rp":"Rp")+String.format(Locale.US,"%,d",Math.abs(n)).replace(',', '.');
    }
    static String change(long n){return (n>0?"+":"")+money(n);}
    static String ratio(long n,long d,long scale,String tail){
        if(d==0)return "belum terukur";
        BigDecimal r=BigDecimal.valueOf(n).multiply(BigDecimal.valueOf(scale))
            .divide(BigDecimal.valueOf(d),2,RoundingMode.HALF_UP);
        if(n!=0&&r.signum()==0)return (n<0?"antara −0,01 dan 0":"di atas 0, kurang dari 0,01")+tail;
        return r.stripTrailingZeros().toPlainString().replace('.',',')+tail;
    }
    static String pct(long n,long d){return ratio(n,d,100,"%");}
    static long rounded(long n,long d){
        return BigDecimal.valueOf(n).divide(BigDecimal.valueOf(d),0,RoundingMode.HALF_UP).longValueExact();
    }
    static String trend(long value,long base){
        return change(value-base)+(base==0?" (basis nol)": " ("+pct(value-base,base)+")");
    }
    static final class Report {
        final String priority,bi,marketing,sales;
        Report(String p,String b,String m,String s){priority=p;bi=b;marketing=m;sales=s;}
        String show(int tab){
            require(tab>=0&&tab<=3,"Pilih tampilan.");
            return "Prioritas\n"+priority+(tab==0||tab==1?"\n\nKinerja bisnis\n"+bi:"")
                +(tab==0||tab==2?"\n\nPemasaran\n"+marketing:"")
                +(tab==0||tab==3?"\n\nPenjualan\n"+sales:"")
                +"\n\nAnalisis lokal dari angka yang Anda isi. Tidak ada iklan, pesan, atau transaksi yang dijalankan.";
        }
    }
    static Report analyze(String[] current,String[] previous,String goal){
        Period n=new Period(current,"Kini · ");
        Period p=null;
        if(previous!=null){
            require(previous.length==8,"Periksa jumlah kolom pembanding.");
            for(String v:previous)if(!blank(v)){p=new Period(previous,"Lalu · ");break;}
        }
        long target=blank(goal)?-1:number(goal,MAX_MONEY,"Target omzet");
        require(target!=0,"Target harus positif atau kosong.");
        boolean compare=p!=null&&p.funnel&&n.funnel;
        boolean finalDown=compare&&p.checkout>0&&n.checkout>0&&n.orders*p.checkout<p.orders*n.checkout;
        boolean earlyDown=compare&&p.visits>0&&n.visits>0&&n.checkout*p.visits<p.checkout*n.visits;
        long paidMargin=n.paidRev-n.paidCost;
        long paidAfter=paidMargin-n.ad;
        String priority;
        if(n.rev==0&&n.cost+n.ad==0)priority="Belum ada aktivitas keuangan. Periksa data pesanan sebelum mengambil keputusan.";
        else if(n.rev<=n.cost)priority="Biaya variabel sudah menyerap seluruh omzet. Periksa HPP, ongkir dan potongan sebelum beriklan.";
        else if(n.contribution<=0)priority="Kontribusi belum positif. Tahan kenaikan anggaran dan cek biaya per pesanan.";
        else if(n.ad>0&&n.attributed&&paidAfter<0)priority="Jangan tambah anggaran dulu. Kontribusi dari penjualan yang dikaitkan dengan iklan "+money(paidAfter)+".";
        else if(p!=null&&n.rev>p.rev&&n.contribution<p.contribution)priority="Omzet tumbuh tetapi kontribusi turun. Periksa biaya sebelum mengejar volume.";
        else if(finalDown)priority="Lebih sedikit checkout yang berakhir dibayar secara persentase. Periksa ongkir dan pembayaran.";
        else if(earlyDown)priority="Rasio masuk checkout turun. Uji satu perubahan pada halaman produk.";
        else if(n.ad>0&&!n.attributed)priority="Pisahkan hasil iklan dari penjualan organik sebelum mengubah anggaran.";
        else priority="Jaga kontribusi per pesanan. Uji satu perubahan kecil dan bandingkan dengan periode setara.";

        StringBuilder bi=new StringBuilder("Omzet ").append(money(n.rev)).append(" · kontribusi ").append(money(n.contribution))
            .append(" · margin ").append(pct(n.contribution,n.rev)).append(".\nKontribusi = omzet bersih − biaya variabel − iklan. Belum dikurangi biaya tetap; bukan laba bersih.");
        if(p==null)bi.append("\nBelum ada pembanding. Tren belum dapat dinilai.");
        else {
            bi.append("\nOmzet ").append(trend(n.rev,p.rev)).append(". Kontribusi ").append(change(n.contribution-p.contribution))
                .append(" dari ").append(money(p.contribution)).append(".\nPerubahan kontribusi: omzet ").append(change(n.rev-p.rev))
                .append(", dampak biaya variabel ").append(change(p.cost-n.cost)).append(", dampak iklan ").append(change(p.ad-n.ad)).append(".");
            if(n.rev>p.rev&&n.contribution<p.contribution)bi.append("\nOmzet naik, tetapi kenaikan biaya melebihi tambahan omzet.");
        }

        StringBuilder m=new StringBuilder("Belanja ").append(money(n.ad)).append(". ");
        if(n.ad==0)m.append("Tidak ada belanja iklan. ROAS tidak dihitung; jangan anggap semua omzet organik.");
        else if(!n.attributed)m.append("ROAS dan hasil iklan belum terukur. Isi angka penjualan dan biaya variabel yang dikaitkan dengan iklan. Jangan memakai seluruh omzet toko.");
        else {
            m.append("ROAS ").append(ratio(n.paidRev,n.ad,1,"×")).append(" (omzet dari iklan ÷ belanja).")
             .append("\nKontribusi iklan ").append(money(paidAfter)).append(". ");
            if(paidMargin>0)m.append("ROAS impas ").append(RumusBisnis.fmt(RumusBisnis.batasRoas(
                BigDecimal.valueOf(n.paidRev),BigDecimal.valueOf(paidMargin))))
                .append("× pada margin yang sama (batas dibulatkan ke atas, dua desimal). ");
            else m.append("Margin iklan sebelum belanja tidak positif. ROAS impas belum dapat dihitung. ");
            if(paidAfter<=0)m.append("Uji materi iklan pada satu produk bermargin positif tanpa menaikkan anggaran. Ukur kontribusi, bukan klik.");
            else m.append("Uji satu materi pembanding dengan anggaran sama. Pertahankan hanya jika kontribusi membaik.");
            m.append("\nAtribusi bukan bukti iklan menyebabkan seluruh penjualan tersebut.");
        }
        if(p!=null&&p.attributed&&n.attributed&&p.ad>0&&n.ad>0)
            m.append("\nPerubahan kontribusi iklan ").append(change(paidAfter-(p.paidRev-p.paidCost-p.ad))).append(".");

        StringBuilder s=new StringBuilder();
        if(!n.funnel)s.append("Belum terukur. Isi kunjungan, checkout, dan pesanan dibayar untuk mencari hambatan.");
        else{
            s.append("Kunjungan → checkout ").append(pct(n.checkout,n.visits)).append(". Checkout → bayar ").append(pct(n.orders,n.checkout))
             .append(". Konversi total ").append(pct(n.orders,n.visits)).append(".\n");
            if(n.orders>0)s.append("Rata-rata pesanan ").append(money(rounded(n.rev,n.orders))).append("; kontribusi per pesanan ").append(money(rounded(n.contribution,n.orders))).append(".\n");
            if(compare)s.append("Sebelumnya: konversi total ").append(pct(p.orders,p.visits)).append(", checkout → bayar ").append(pct(p.orders,p.checkout)).append(".\n");
            if(n.visits==0)s.append("Belum ada kunjungan. Periksa pencatatan sumber trafik.");
            else if(n.checkout==0)s.append("Belum ada checkout. Uji foto utama dan kejelasan manfaat secara bergantian.");
            else if(n.orders==0||finalDown){
                s.append("Periksa biaya kirim dan metode pembayaran. Uji tampilan total biaya lebih awal; ukur rasio bayar.");
                if(finalDown&&Math.min(n.checkout,p.checkout)>=30){
                    long gain=(n.checkout*p.orders)/p.checkout-n.orders;
                    if(gain>0)s.append(" Jika rasio bayar kembali seperti periode lalu pada jumlah checkout kini, simulasi tambahan ").append(gain).append(" pesanan (dibulatkan ke bawah), bukan prediksi.");
                }
            }else if(earlyDown)s.append("Tampilkan harga dan manfaat di awal. Ukur perubahan rasio masuk checkout.");
            else s.append("Uji paket produk pelengkap. Bandingkan kontribusi per pesanan dan rasio bayar.");
            if(n.checkout<30||(compare&&p.checkout<30))s.append("\nSampel checkout kecil (<30). Perlakukan sebagai sinyal awal.");
        }
        if(target>0){
            long gap=target-n.rev;
            s.append("\nTarget omzet ").append(money(target)).append(": ");
            if(gap<=0)s.append("sudah tercapai.");
            else{
                s.append("kurang ").append(money(gap)).append(". ");
                if(n.funnel&&n.orders>0&&n.rev>0){
                    BigDecimal need=BigDecimal.valueOf(gap).multiply(BigDecimal.valueOf(n.orders)).divide(BigDecimal.valueOf(n.rev),0,RoundingMode.CEILING);
                    s.append("Perlu ").append(need.toPlainString()).append(" pesanan tambahan jika nilai rata-rata tetap.");
                }else s.append("Jumlah pesanan yang diperlukan belum terukur.");
                if(n.contribution<=0)s.append(" Jangan mengejar volume sebelum memperbaiki margin.");
            }
        }
        return new Report(priority,bi.toString(),m.toString(),s.toString());
    }
}
