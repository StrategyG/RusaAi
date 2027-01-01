package id.rusaai.ondevice;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.text.DecimalFormat;
import java.text.DecimalFormatSymbols;
import java.util.Locale;
import static java.math.BigDecimal.ZERO;
import static java.math.BigDecimal.ONE;

/** Offline, no actions. Inputs are whole rupiah/counts or decimal percentages.
 * Keep exact decimal intermediates. Round only the final division or display.
 */
enum RumusBisnis {
    MARGIN("Sales", "Margin setelah dua diskon", "Harga daftar Rp|Diskon pertama %|Diskon dari sisa %|Harga pokok Rp"),
    POTONGAN("Sales", "Batas diskon tanpa persetujuan", "Batas efektif %|Diskon awal %|Diskon dari sisa %"),
    KOMISI_NETO("Sales","Komisi penjualan bersih","Kontrak Rp|Diskon %|Retur setelah diskon %|Komisi %"),
    PROSPEK("Sales","Target prospek awal","Target pelanggan|Lolos kualifikasi %|Dari yang lolos, ikut demo %|Dari demo, membeli %"),
    PROYEKSI("Sales","Nilai harapan dua peluang","Peluang X Rp|Lolos teknis %|Menang jika lolos %|Peluang Y Rp|Peluang menang Y %"),
    PRORATA("Sales","Prorata kenaikan paket","Biaya lama setahun Rp|Biaya baru setahun Rp|Bulan penuh terpakai"),
    LAPIS("Sales","Komisi tiga lapis","Penjualan neto Rp|Lebar lapis 1 Rp|Tarif 1 %|Lebar lapis 2 Rp|Tarif 2 %|Tarif sisanya %"),
    MINIMUM("Sales","Harga minimum","Harga pokok Rp|Komisi dari harga %|Margin minimum %"),
    TENDER("Sales","Plafon dua tender","Alternatif pertama Rp|Alternatif kedua Rp|Tender terpisah Rp"),

    BALIK_MODAL("Marketing","Balik modal tiga bulan","Biaya akuisisi X Rp|X bulan 1 Rp|X bulan 2 Rp|X bulan 3 Rp|Biaya akuisisi Y Rp|Y bulan 1 Rp|Y bulan 2 Rp|Y bulan 3 Rp"),
    ROAS("Marketing","ROAS impas dari omzet kotor","Omzet kotor Rp|Omzet setelah retur Rp|Margin sebelum iklan dari neto %"),
    IKLAN("Marketing","Dampak iklan • grup sama besar","Pembeli uji|Pembeli kontrol|Kontribusi per pembeli Rp|Biaya media tambahan Rp"),
    MARJINAL("Marketing","Biaya akuisisi marjinal","Biaya awal Rp|Pelanggan awal|Biaya baru Rp|Pelanggan baru total"),
    SELISIH("Marketing","Perubahan setelah koreksi kontrol","Uji sebelum %|Kontrol sebelum %|Uji sesudah %|Kontrol sesudah %"),
    UNIK("Marketing","Biaya per order unik","Order kanal 1|Order kanal 2|Order di kedua kanal|Retur penuh unik|Biaya total Rp"),
    CAC("Marketing","Biaya per pelanggan bertahan","Iklan Rp|Produksi khusus Rp|Pembeli baru unik|Batal seluruh pembelian %"),
    KANIBAL("Marketing","Kontribusi • anggaran sama","Tambahan X Rp|Organik tergeser X Rp|Tambahan Y Rp|Organik tergeser Y Rp"),

    AFFILIATE("Affiliate","Dampak bersih • grup sama besar","Order dengan mitra|Order kontrol|Kontribusi per order Rp|Komisi per order mitra Rp"),
    VOUCHER("Affiliate","Produk setelah voucher dan retur","Harga produk tanpa ongkir Rp|Voucher toko Rp|Retur setelah voucher Rp|Tarif %"),
    PLAFON("Affiliate","Batas komisi per order","Tarif %|Batas per order Rp|Order 1 Rp|Order 2 Rp|Order 3 Rp"),
    EPC("Affiliate","Penghasilan per klik sah","Klik total|Klik tidak sah|Order total|Batal|Retur di luar batal|Komisi per order (bukan total) Rp"),
    KOREKSI("Affiliate","Koreksi dengan tarif asal","Komisi baru Rp|Nilai produk semula Rp|Nilai retur Rp|Tarif asal %"),
    PROGRESIF("Affiliate","Komisi dua lapis per order","Order total|Batal|Gagal verifikasi di luar batal|Batas lapis pertama|Tarif pertama Rp|Tarif sisanya Rp"),
    MITRA("Affiliate","Perbandingan kontribusi mitra","Order tambahan X|Komisi total X Rp|Order tambahan Y|Komisi total Y Rp|Kontribusi per order Rp"),

    KOHOR("BI","Aktif di tepat satu periode","Anggota awal|Aktif periode 1|Aktif periode 2|Aktif pada keduanya"),
    GANDA("BI","Kelebihan nilai gabung dua pesanan","Pesanan X Rp|Baris produk X|Baris pembayaran X|Pesanan Y Rp|Baris produk Y|Baris pembayaran Y"),
    RETUR("BI","Rasio retur terkoreksi","Kirim 1|Retur 1 %|Kirim 2|Retur 2 %|Kirim ganda grup 2, retur tidak ganda"),
    BAURAN("BI","Perubahan pada bauran acuan","Konversi baru segmen 1 %|Konversi baru segmen 2 %|Bobot acuan segmen 1 %|Konversi total acuan %"),
    RETENSI("BI","Retensi omzet pelanggan lama","Omzet awal Rp|Ekspansi Rp|Penurunan Rp|Berhenti Rp"),
    STOK("BI","Stok dua gudang pada tanggal tertentu","Tanggal penutupan|Tanggal X1|Saldo X1|Tanggal X2|Saldo X2|Tanggal Y1|Saldo Y1|Tanggal Y2|Saldo Y2");

    final String grup,judul;
    private final String[] label;
    RumusBisnis(String grup,String judul,String fields){
        this.grup=grup; this.judul=judul; this.label=fields.split("\\|");
    }
    int size(){return label.length;}
    String field(int i){return label[i];}
    boolean percent(int i){return label[i].endsWith("%");}
    public String toString(){return grup+" · "+judul;}
    private static final BigDecimal HUNDRED=BigDecimal.valueOf(100);
    private static void need(boolean ok,String why){
        if(!ok)throw new IllegalArgumentException(why);
    }

    static String fmt(BigDecimal x){
        DecimalFormatSymbols symbols=new DecimalFormatSymbols(Locale.ROOT);
        symbols.setDecimalSeparator(',');
        symbols.setGroupingSeparator('.');
        symbols.setMinusSign('−');
        DecimalFormat f=new DecimalFormat("#,##0.##",symbols);
        f.setRoundingMode(RoundingMode.HALF_UP);
        return f.format(x);
    }
    private static String rupiah(BigDecimal value){
        return (value.signum()<0?"−Rp":"Rp")+fmt(value.abs());
    }
    // Minimum safe target at the precision shown. Never round a bound down.
    static BigDecimal batasRoas(BigDecimal omzet,BigDecimal kontribusi){
        need(kontribusi.signum()>0,"Kontribusi sebelum iklan harus positif.");
        return omzet.divide(kontribusi,2,RoundingMode.CEILING);
    }
    private static BigDecimal div(BigDecimal a,BigDecimal b){
        need(b.signum()>0,"Penyebut harus lebih dari nol.");
        return a.divide(b,2,RoundingMode.HALF_UP);
    }
    private static BigDecimal up(BigDecimal a,BigDecimal b){
        need(b.signum()>0,"Tidak ada solusi dengan tingkat ini.");
        return a.divide(b,0,RoundingMode.CEILING);
    }
    private static BigDecimal pct(BigDecimal a,BigDecimal b){return div(a.movePointRight(2),b);}
    private static BigDecimal fraction(BigDecimal v){return v.movePointLeft(2);}
    private static BigDecimal rest(BigDecimal v){return ONE.subtract(fraction(v));}
    private static BigDecimal less(BigDecimal a,BigDecimal b){
        need(a.compareTo(b)>=0,"Pengurang melebihi nilai dasarnya.");
        return a.subtract(b);
    }
    private static BigDecimal increase(BigDecimal a,BigDecimal b){
        need(a.compareTo(b)<0,"Nilai akhir harus lebih besar dari nilai awal.");
        return b.subtract(a);
    }
    private static BigDecimal balance(BigDecimal cutoff,BigDecimal day1,BigDecimal b1,BigDecimal day2,BigDecimal b2){
        need(day1.compareTo(day2)<0,"Urutkan tanggal tiap gudang dari yang paling awal.");
        need(day1.compareTo(cutoff)<=0,"Saldo sebelum atau tepat saat penutupan belum ada.");
        return day2.compareTo(cutoff)<=0?b2:b1;
    }
    private static String displayPct(BigDecimal value,BigDecimal basis){
        BigDecimal rounded=pct(value,basis);
        if(rounded.signum()==0&&value.signum()!=0)
            return value.signum()<0?"antara −0,01% dan 0% (rugi)":"di atas 0%, kurang dari 0,01%";
        return fmt(rounded)+"%";
    }
    static final class Hasil {
        final String unit,detail;
        final BigDecimal angka;
        final String utama;
        Hasil(BigDecimal value,String unit,String detail){
            this(value,unit,detail,unit.equals("Rp")?rupiah(value):fmt(value)+unit);
        }
        private Hasil(BigDecimal value,String unit,String detail,String displayed){
            this.angka=value;this.unit=unit;this.detail=detail;this.utama=displayed;
        }
        Hasil(String output,String detail){this.utama=output;this.detail=detail;angka=null;unit="";}
        String show(){return utama+"\n"+detail;}
    }
    private static Hasil rp(BigDecimal v,String why){return new Hasil(v,"Rp",why);}
    private static Hasil compare(BigDecimal x, BigDecimal y){
        return new Hasil(x.compareTo(y)==0?"Setara":x.compareTo(y)>0?"X lebih tinggi":"Y lebih tinggi",
            "Kontribusi X: "+rupiah(x)+" · Y: "+rupiah(y)+". Selisih: Rp"+fmt(x.subtract(y).abs())+".");
    }

    Hasil hitung(String... raw){
        need(raw!=null && raw.length==size(),"Lengkapi semua kolom.");
        BigDecimal[] v=new BigDecimal[size()];
        for(int i=0;i<v.length;i++){
            String s=raw[i]==null?"":raw[i].trim();
            need(!s.isEmpty(),label[i]+" belum diisi.");
            need(s.length()<=12 && s.matches(percent(i)?"[0-9]{1,3}(,[0-9]{1,4})?":"[0-9]{1,12}"),
                label[i]+": "+(percent(i)?"persen 0–100 dengan koma desimal.":"gunakan angka bulat tanpa pemisah."));
            v[i]=new BigDecimal(s.replace(',','.'));
            if(percent(i))need(v[i].compareTo(HUNDRED)<=0,label[i]+": di atas 100%.");
            if(label[i].startsWith("Tanggal")){
                if(raw[0].trim().length()<=2){
                    need(s.length()<=2 && v[i].signum()>0 && v[i].intValue()<=31,
                            "Untuk satu bulan, gunakan nomor hari 1–31 pada semua tanggal.");
                    continue;
                }
                need(s.matches("[1-9][0-9]{7}"),"Isi tanggal sebagai TTTTBBHH.");
                try{java.time.LocalDate.parse(s,java.time.format.DateTimeFormatter.BASIC_ISO_DATE);}
                catch(java.time.DateTimeException e){throw new IllegalArgumentException("Tanggal tidak valid.");}
            }
        }
        BigDecimal a=v[0],b=v[1],c=v[2];
        switch(this){
            case MARGIN:{
                BigDecimal sale=a.multiply(rest(b)).multiply(rest(c)),gross=sale.subtract(v[3]);
                BigDecimal margin=pct(gross,sale);
                String why="Harga akhir "+rupiah(sale)+" · laba kotor "+rupiah(gross)
                    +". Margin = laba kotor ÷ harga akhir. Markup atas biaya: "
                    +(v[3].signum()==0?"tidak terukur":displayPct(gross,v[3]))+".";
                return new Hasil(margin,"%",why,displayPct(gross,sale));
            }
            case POTONGAN:{
                BigDecimal cut=ONE.subtract(rest(b).multiply(rest(c))).movePointRight(2);
                return new Hasil(cut.compareTo(a)>0?"Perlu persetujuan manajer":"Tidak melebihi batas",
                    "Diskon efektif "+cut.stripTrailingZeros().toPlainString().replace('.',',')+"% · batas "+a.stripTrailingZeros().toPlainString().replace('.',',')+"%. Bukan otorisasi transaksi.");
            }
            case KOMISI_NETO:{
                BigDecimal net=a.multiply(rest(b)).multiply(rest(c));
                return rp(net.multiply(fraction(v[3])),"Penerimaan setelah diskon dan retur Rp"+fmt(net)+" × tarif komisi.");
            }
            case PROSPEK:
                return new Hasil(up(a,fraction(b).multiply(fraction(c)).multiply(fraction(v[3])))," prospek",
                    "Target ÷ peluang lolos semua tahap, dibulatkan ke atas. Nilai harapan, bukan jaminan.");
            case PROYEKSI:
                return rp(a.multiply(fraction(b)).multiply(fraction(c)).add(v[3].multiply(fraction(v[4]))),
                    "X × peluang lolos × peluang menang jika lolos, ditambah nilai harapan Y.");
            case PRORATA:
                return rp(div(less(b,a).multiply(less(BigDecimal.valueOf(12),c)),BigDecimal.valueOf(12)),
                    "Selisih biaya tahunan × bulan tersisa ÷ 12.");
            case LAPIS:{
                BigDecimal sisa=a.subtract(a.min(b)),dua=sisa.min(v[3]);
                return rp(a.min(b).multiply(fraction(c)).add(dua.multiply(fraction(v[4])))
                    .add(sisa.subtract(dua).multiply(fraction(v[5]))),"Tarif masing-masing hanya atas bagian penjualan di lapis tersebut.");
            }
            case MINIMUM:
                need(a.signum()>0,"Harga pokok harus positif.");
                return rp(up(a,rest(b.add(c))),"Harga pokok ÷ (1 − komisi − margin minimum), dibulatkan ke atas.");
            case TENDER:
                return rp(a.max(b).add(c),"Nilai terbesar dari dua opsi yang saling meniadakan + tender terpisah.");
            case BALIK_MODAL:{
                BigDecimal x=b.add(c).add(v[3]).subtract(a);
                BigDecimal y=v[5].add(v[6]).add(v[7]).subtract(v[4]);
                String labelX=x.signum()>=0?(y.signum()>=0?"Keduanya":"X saja"):(y.signum()>=0?"Y saja":"Tidak ada");
                return new Hasil(labelX,"Total kontribusi tiga bulan dikurangi biaya akuisisi. X: "+rupiah(x)+" · Y: "+rupiah(y)+". Nol sudah impas.");
            }
            case ROAS:
                need(a.compareTo(b)>=0,"Omzet pascaretur melebihi omzet kotor.");
                return new Hasil(batasRoas(a,b.multiply(fraction(c))),"×","Omzet kotor ÷ kontribusi setelah retur sebelum iklan. Batas minimum dibulatkan ke atas hingga dua desimal.");
            case IKLAN: case AFFILIATE:{
                BigDecimal lift=a.subtract(b).multiply(c);
                BigDecimal biaya=this==AFFILIATE?a.multiply(v[3]):v[3];
                return rp(lift.subtract(biaya),"Selisih kontribusi "+rupiah(lift)+" dikurangi "
                    +(this==AFFILIATE?"komisi seluruh order mitra":"biaya media")+" Rp"+fmt(biaya)+". Hanya untuk grup uji dan kontrol sebanding.");
            }
            case MARJINAL:
                return rp(div(increase(a,c),increase(b,v[3])),"Tambahan biaya ÷ tambahan pelanggan, bukan biaya rata-rata.");
            case SELISIH:
                return new Hasil(c.subtract(a).subtract(v[3].subtract(b))," poin persentase",
                    "Perubahan di grup uji dikurangi perubahan di kontrol. Tafsir kausal mensyaratkan tren paralel.");
            case UNIK:{
                need(c.compareTo(a.min(b))<=0,"Irisan lebih besar dari salah satu kanal.");
                BigDecimal valid=less(a.add(b).subtract(c),v[3]);
                return rp(div(v[4],valid),"Biaya ÷ "+fmt(valid)+" order unik setelah retur.");
            }
            case CAC:{
                BigDecimal kept=c.multiply(rest(v[3]));
                need(kept.stripTrailingZeros().scale()<=0,"Jumlah pembeli tersisa tidak bulat. Gunakan tingkat pembatalan yang tepat.");
                return rp(div(a.add(b),kept),"Biaya iklan + produksi, dibagi "+fmt(kept)+" pelanggan baru yang bertahan.");
            }
            case KANIBAL:return compare(a.subtract(b),c.subtract(v[3]));
            case VOUCHER:{
                BigDecimal base=less(less(a,b),c);
                return rp(base.multiply(fraction(v[3])),"Produk bersih Rp"+fmt(base)+" × tarif komisi. Ongkir dikecualikan.");
            }
            case PLAFON:{
                BigDecimal total=ZERO;
                for(int i=2;i<v.length;i++)total=total.add(v[i].multiply(fraction(a)).min(b));
                return rp(total,"Setiap komisi dibatasi dahulu, baru dijumlahkan. Isi 0 untuk order yang tidak ada.");
            }
            case EPC:{
                BigDecimal valid=less(c,v[3].add(v[4]));
                return rp(div(valid.multiply(v[5]),less(a,b)),"Komisi dari "+fmt(valid)+" order sah dibagi klik sah. Estimasi sebelum biaya, bukan bukti pencairan.");
            }
            case KOREKSI:
                need(b.compareTo(c)>=0,"Retur melebihi penjualan awal.");
                return rp(a.subtract(c.multiply(fraction(v[3]))),"Komisi baru dikurangi retur × tarif asal. Nilai negatif berarti koreksi melebihi komisi baru.");
            case PROGRESIF:{
                BigDecimal valid=less(a,b.add(c)),first=valid.min(v[3]);
                return rp(first.multiply(v[4]).add(valid.subtract(first).multiply(v[5])),
                    "Lapis pertama "+fmt(first)+" order, sisanya "+fmt(valid.subtract(first))+" order.");
            }
            case MITRA:return compare(a.multiply(v[4]).subtract(b),c.multiply(v[4]).subtract(v[3]));
            case KOHOR:{
                BigDecimal both=v[3];
                need(both.compareTo(b.min(c))<=0&&b.add(c).subtract(both).compareTo(a)<=0,"Irisan atau total kohor tidak konsisten.");
                return new Hasil(pct(b.add(c).subtract(both.add(both)),a),"%","Jumlah dua periode − dua kali irisan, dibagi anggota awal.");
            }
            case GANDA:{
                need(b.min(c).min(v[4]).min(v[5]).signum()>0,"Kedua detail harus memiliki baris.");
                return rp(a.multiply(b.multiply(c).subtract(ONE)).add(v[3].multiply(v[4].multiply(v[5]).subtract(ONE))),
                    "Per pesanan: nilai × (baris produk × baris pembayaran − 1).");
            }
            case RETUR:{
                BigDecimal qty=less(c,v[4]),r2=c.multiply(fraction(v[3]));
                need(qty.compareTo(r2)>=0,"Retur melebihi pengiriman unik.");
                return new Hasil(pct(a.multiply(fraction(b)).add(r2),a.add(qty)),"%","Total retur ÷ total pengiriman unik. Duplikat hanya di penyebut.");
            }
            case BAURAN:
                return new Hasil(a.multiply(fraction(c)).add(b.multiply(rest(c))).subtract(v[3])," poin persentase",
                    "Gunakan bobot acuan untuk kedua segmen lalu kurangi konversi acuan.");
            case RETENSI:
                return new Hasil(pct(less(a.add(b),c.add(v[3])),a),"%","Omzet akhir pelanggan lama ÷ omzet awal. Pelanggan baru tidak dihitung.");
            case STOK:
                return new Hasil(balance(a,b,c,v[3],v[4]).add(balance(a,v[5],v[6],v[7],v[8]))," unit",
                    "Saldo terakhir tiap gudang sebelum atau saat penutupan. Nomor hari saja berlaku untuk bulan yang sama.");
            default: throw new IllegalArgumentException("Rumus belum tersedia.");
        }
    }
}
