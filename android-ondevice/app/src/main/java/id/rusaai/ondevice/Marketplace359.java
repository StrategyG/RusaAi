package id.rusaai.ondevice;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;

/** A deliberately narrow offline asset workflow. No I/O, model, account, or publish. */
final class Marketplace359 {
    private Marketplace359(){}
    static final String HEADER="sku,harga,modal,diskon_bp,fee_bp,pajak_bp,subsidi_ongkir,unit30,stok,foto,judul_ok,detail_ok";
    static final int MAX_ROWS=50, MAX_INPUT=16000;
    static final String INSTRUCTIONS="CSV lokal, 1–50 SKU anonim (SKU-001 s.d. SKU-999999). "
        +"Harga/modal/subsidi dalam rupiah bulat; bp: 100 = 1%, 10000 = 100%. "
        +"unit30 = unit terjual 30 hari (bukan jumlah pesanan unik), stok/foto hitungan. "
        +"judul_ok/detail_ok: 0 belum QC, 1 sudah QC. Tarif pajak dan fee adalah asumsi eksplisit penjual, bukan aturan resmi. "
        +"Jangan masukkan nama, kontak, alamat, nomor order, atau kredensial. Tidak ada data pelanggan atau kolom bebas.";
    static final String SAMPLE=HEADER+"\n"
        +"SKU-001,100000,50000,1000,500,200,3000,35,12,1,0,1\n"
        +"SKU-002,80000,70000,2000,500,0,5000,15,7,3,1,0\n"
        +"SKU-003,120000,50000,0,500,0,0,20,0,2,1,1\n"
        +"SKU-004,150000,60000,0,700,0,0,10,5,4,1,1";
    static long parse(String s,long limit,int row){
        if(!s.matches("0|[1-9][0-9]{0,9}"))throw new IllegalArgumentException("Baris "+row+": semua angka harus bilangan bulat nonnegatif, tanpa pemisah.");
        long v=Long.parseLong(s);
        if(v>limit)throw new IllegalArgumentException("Baris "+row+": nilai melampaui batas.");
        return v;
    }
    private static long rate(long v,long bp){
        return Math.addExact(Math.multiplyExact(v,bp),5000L)/10000L;
    }
    static final class Row {
        final String sku;
        final long harga,modal,diskon,net,fee,pajak,subsidi,unit30,stok,foto,kontribusi;
        final boolean judulOk,detailOk;
        Row(String[] v,int line){
            if(v.length!=12||!v[0].matches("SKU-[0-9]{3,6}"))throw new IllegalArgumentException("Baris "+line+": format kolom atau SKU anonim tidak sah.");
            sku=v[0];harga=parse(v[1],1_000_000_000L,line);modal=parse(v[2],1_000_000_000L,line);
            if(harga==0)throw new IllegalArgumentException("Baris "+line+": harga harus positif.");
            diskon=rate(harga,parse(v[3],10000,line));net=harga-diskon;
            fee=rate(net,parse(v[4],10000,line));pajak=rate(net,parse(v[5],10000,line));
            subsidi=parse(v[6],1_000_000_000L,line);
            unit30=parse(v[7],1_000_000L,line);stok=parse(v[8],1_000_000L,line);
            foto=parse(v[9],20,line);judulOk=parse(v[10],1,line)==1;detailOk=parse(v[11],1,line)==1;
            kontribusi=net-modal-fee-pajak-subsidi;
        }
        boolean blocked(){return net<=0||kontribusi<=0||stok==0;}
        boolean missing(){return foto<3||!judulOk||!detailOk;}
        String margin(){return net==0?"tidak terdefinisi":BigDecimal.valueOf(kontribusi).multiply(BigDecimal.valueOf(100)).divide(BigDecimal.valueOf(net),2,RoundingMode.HALF_UP).toPlainString()+"%";}
        String action(){
            if(blocked())return net<=0||kontribusi<=0?"TAHAN: cek harga/biaya; jangan promosikan":"TAHAN: stok kosong";
            if(!missing())return "LENGKAP: QC manusia sebelum publikasi";
            ArrayList<String> a=new ArrayList<>();
            if(foto<3)a.add("siapkan foto utama/detail sesuai produk ("+(3-foto)+" slot)");
            if(!judulOk)a.add("revisi judul berdasarkan fakta produk");
            if(!detailOk)a.add("lengkapi detail produk yang terverifikasi");
            return String.join("; ",a);
        }
    }
    static final class Plan {
        final List<Row> rows; final int candidates,blocked,complete; final long units;
        final String local,brief;
        Plan(List<Row> r){
            rows=Collections.unmodifiableList(new ArrayList<>(r));
            int c=0,b=0,k=0; long u=0;
            for(Row x:r){u=Math.addExact(u,x.unit30);if(x.blocked())b++;else if(x.missing())c++;else k++;}
            candidates=c;blocked=b;complete=k;units=u;
            StringBuilder l=new StringBuilder("RENCANA ASET MARKETPLACE — lokal, hasil kode deterministik\n");
            l.append(r.size()).append(" SKU | ").append(u).append(" unit 30 hari | ").append(c).append(" kandidat aset | ").append(b).append(" ditahan | ").append(k).append(" aset lengkap\n");
            if(r.size()<15)l.append("Cakupan di bawah target pilot 15 SKU; bukan bukti kelayakan komersial.\n");
            l.append("Kontribusi/unit = harga setelah diskon − modal − fee − asumsi beban pajak − subsidi ongkir; diskon pada harga, fee/pajak pada harga setelah diskon, pembulatan HALF_UP rupiah tiap komponen. Ini simulasi berdasarkan input, bukan ketentuan pajak, laba bersih atau proyeksi penjualan.\n");
            StringBuilder f=new StringBuilder("BRIEF ASET LOKAL — draf untuk review manusia. Gunakan hanya fakta produk terverifikasi. Jangan mengarang manfaat, klaim, atau harga. Tidak boleh menerbitkan otomatis.\n");
            int no=0;
            for(Row x:r){
                l.append("\n").append(x.sku).append(" | netto Rp").append(x.net).append(" | diskon Rp").append(x.diskon)
                    .append(" | fee Rp").append(x.fee).append(" | beban pajak Rp").append(x.pajak)
                    .append(" | kontribusi Rp").append(x.kontribusi).append(" (").append(x.margin()).append(")")
                    .append("\n").append(x.action()).append("\n");
                if(!x.blocked()&&x.missing()&&no<10)f.append(++no).append(". ").append(x.sku).append(": ").append(x.action()).append("\n");
            }
            if(no==0)f.append("Tidak ada kandidat aset yang lolos gate.\n");
            f.append("QC: cocokkan foto, judul, detail dengan produk asli; minta persetujuan sebelum publish.");
            l.append("\nPrioritas kandidat: unit30 tertinggi, lalu kontribusi/unit, lalu SKU; bukan prediksi. Foto minimal 3 merupakan standar kerja pilot, bukan aturan platform. Brief mengekspor maksimal 10 kandidat anonim tanpa harga, biaya, stok, atau volume. Tidak ada aset nyata dibuat/publikasi.");
            local=l.toString();brief=f.toString();
        }
        boolean canExport(){return candidates>0;}
    }
    static Plan plan(String csv){
        if(csv==null||csv.isEmpty()||csv.length()>MAX_INPUT)throw new IllegalArgumentException("CSV kosong atau terlalu panjang (maks 16.000 karakter).");
        String s=csv.replace("\r\n","\n");
        if(s.indexOf('\r')>=0)throw new IllegalArgumentException("Pemisah baris tidak sah.");
        if(s.endsWith("\n"))s=s.substring(0,s.length()-1);
        String[] lines=s.split("\n",-1);
        if(lines.length<2||lines.length>MAX_ROWS+1||!HEADER.equals(lines[0]))throw new IllegalArgumentException("Header/ukuran tidak sesuai. Gunakan template tepat dan 1–50 baris.");
        List<Row> rows=new ArrayList<>();Set<String> seen=new HashSet<>();
        for(int i=1;i<lines.length;i++){
            Row r=new Row(lines[i].split(",",-1),i+1);
            if(!seen.add(r.sku))throw new IllegalArgumentException("SKU duplikat pada baris "+(i+1)+".");
            rows.add(r);
        }
        rows.sort(Comparator.comparingInt((Row r)->r.blocked()?2:r.missing()?0:1)
            .thenComparing(Comparator.comparingLong((Row r)->r.unit30).reversed())
            .thenComparing(Comparator.comparingLong((Row r)->r.kontribusi).reversed()).thenComparing(r->r.sku));
        return new Plan(rows);
    }
}
