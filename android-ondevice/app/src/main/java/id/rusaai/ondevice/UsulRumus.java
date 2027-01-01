package id.rusaai.ondevice;

import java.math.BigDecimal;
import java.util.Locale;
import java.util.regex.Matcher;
import java.util.regex.Pattern;
import static id.rusaai.ondevice.RumusBisnis.*;

/** Restricted Indonesian worksheet importer. Never selects an answer, sends data
 * or authorizes anything. The operator sees and checks every field first. */
final class UsulRumus {
    final RumusBisnis rumus;
    final String[] isi;
    private UsulRumus(RumusBisnis r,String... values){
        rumus=r; isi=values;
        r.hitung(values); // apply exactly the manual input checks before displaying a draft
    }

    private static final Pattern VALUE=Pattern.compile(
        "(?<![\\p{L}\\d.,])(?:(rp)\\s*)?((?:\\d{1,3}(?:\\.\\d{3})+|\\d+)(?:,\\d{1,4})?)"+
        "(?:\\s*(%|ribu\\b|juta\\b|miliar\\b))?(?![\\p{L}\\d]|[.,]\\d)");
    private static final String HELP="Belum bisa membaca data ini dengan aman. Pilih rumus dan isi kolom secara manual.";
    private static void check(boolean ok){if(!ok)throw new IllegalArgumentException(HELP);}
    private static String decimal(BigDecimal x){return x.stripTrailingZeros().toPlainString().replace('.',',');}

    static UsulRumus baca(String text){return new Parser(text).parse();}

    private static final class Parser {
        // Match both dimensions and semantic cues in reading order. Additional
        // quantities, invalid grouping and ambiguous revisions must not be dropped.
        private final String text,shape,skeleton;
        private final BigDecimal[] numbers=new BigDecimal[16];

        Parser(String raw){
            check(raw!=null&&raw.length()<=600);
            // Do not normalize arbitrary numeral glyphs or hidden signs into money.
            String cleaned=raw.replaceAll("[\\s\\p{Z}]+"," ").trim().toLowerCase(Locale.ROOT);
            check(cleaned.matches("[a-z0-9 .,:;?!%/\\-]+"));
            text=cleaned.replace("ke-12","ke 12")
                .replaceAll("(?<=[0-9]) *jt\\b"," juta")
                .replaceAll("(?<=[0-9]) *rb\\b"," ribu")
                .replaceAll("(?<=[0-9]) *persen\\b","%");
            check(!text.matches(".*\\b(?:dolar|dollar|usd|eur|euro|sgd|ringgit|myr|aud|cny|yen|jpy|baht|yuan|gbp|idr|kg|gram|ton|liter|kilogram|kurangi|ditambah lagi|belum tahu|kira-kira|sekitar|estimasi kasar)\\b.*"));
            check(!text.matches(".*\\b(?:ribu|juta|miliar) +(?:ribu|juta|miliar)\\b.*"));
            check(!text.matches(".*(?:\\d\\s*(?:jt|rb|k|persen)\\b|\\d\\s*[-–/]\\s*\\d|[−+\\-]\\s*rp).*"));
            check(!text.isEmpty()&&!text.matches(".*(?:[-−+]\\s*\\d|@|://|\\b(?:revisi|koreksi data|abaikan|salah ketik|ralat|diganti)\\b).*"));
            Matcher m=VALUE.matcher(text);
            StringBuilder dims=new StringBuilder(), template=new StringBuilder();
            int end=0;
            while(m.find()){
                check(dims.length()<numbers.length&&!text.substring(end,m.start()).matches(".*[0-9%].*"));
                template.append(text,end,m.start()).append('#');
                String suffix=m.group(3);
                // 1,000 without an explicit magnitude is ambiguous (one or one thousand).
                check(suffix!=null||!m.group(2).contains(","));
                BigDecimal n=new BigDecimal(m.group(2).replace(".","").replace(',','.'));
                char dim=m.group(1)==null?'N':'R';
                if("%".equals(suffix)){check(dim=='N'&&n.compareTo(BigDecimal.valueOf(100))<=0);dim='P';}
                else if(suffix!=null){
                    n=n.movePointRight(suffix.equals("ribu")?3:suffix.equals("juta")?6:9);
                    dim='R';
                }
                check(n.compareTo(new BigDecimal("999999999999"))<=0);
                check(dim=='P'||n.stripTrailingZeros().scale()<=0);
                numbers[dims.length()]=n;
                dims.append(dim); end=m.end();
            }
            check(!text.substring(end).matches(".*[0-9%].*"));
            shape=dims.toString();
            skeleton=template.append(text,end,text.length()).toString();
        }
        private boolean form(String dimensions,String... markers){
            if(!shape.equals(dimensions))return false;
            int offset=0;
            for(String s:markers){
                int pos=text.indexOf(s,offset);
                if(pos<0)return false;
                offset=pos+s.length();
            }
            return true;
        }
        private UsulRumus bind(RumusBisnis r,int... ix){
            check(ix.length==r.size());
            String[] input=new String[ix.length];
            for(int i=0;i<ix.length;i++)input[i]=decimal(numbers[ix[i]]);
            return new UsulRumus(r,input);
        }
        private static int word(String s){
            String[] names={"nol","satu","dua","tiga","empat","lima","enam","tujuh","delapan","sembilan","sepuluh","sebelas","dua belas"};
            for(int i=0;i<names.length;i++)if(names[i].equals(s))return i;
            throw new IllegalArgumentException(HELP);
        }

        private UsulRumus parse(){
            BigDecimal[] n=numbers;
            // EPC is a per-order estimate, not a payout ledger. Bind every
            // label and its unit; do not infer payment status or ignore costs.
            if(text.contains("per klik") || text.matches(".*\\bepc\\b.*")){
                String order="(?:order|pesanan)";
                String unit="per "+order+"(?: tersisa| sah)?";
                String step="(?:[.,;] *| dan | )";
                String expected="(?:dari )?# klik(?: total)?"+step+
                    "# (?:klik )?tidak sah"+step+"(?:ada )?# "+order+"(?: total)?"+step+
                    "# dibatalkan"+step+"# (?:lainnya )?diretur(?: penuh)?"+step+
                    "komisi(?: final)? (?:# "+unit+"|"+unit+" *:? *#)"+step+
                    "(?:berapa |hitung )?(?:penghasilan|komisi|pendapatan) per klik(?: sah)?[.?]*";
                if(shape.equals("NNNNNR") && skeleton.matches(expected)
                        && (n[3].signum()==0 || n[4].signum()==0 || skeleton.contains("# lainnya diretur")))
                    return bind(EPC,0,1,2,3,4,5);
                throw new IllegalArgumentException("Untuk estimasi per klik, gunakan komisi tetap per order, bukan total. "
                    +"Pisahkan retur dari pembatalan. Data pencairan dan biaya tidak dihitung di sini.");
            }
            // Match labels to adjacent amounts, not simply a bag of ordered words.
            // The short form is limited to an explicitly final/net price.
            String ask=" *(?:berapa |hitung )?margin(?: kotor)?(?: sebagai persentase harga jual akhir)?[.?]*";
            String price="harga(?: jual)? (?:bersih|akhir|final) *:? *#";
            String cost="(?:hpp|harga pokok(?: penjualan)?|biaya barang) *:? *#";
            String sep="[.,; ]+";
            if(shape.equals("RR")){
                if(skeleton.matches(price+sep+cost+sep+ask))
                    return new UsulRumus(MARGIN,decimal(n[0]),"0","0",decimal(n[1]));
                if(skeleton.matches(cost+sep+price+sep+ask))
                    return new UsulRumus(MARGIN,decimal(n[1]),"0","0",decimal(n[0]));
            }
            if(shape.equals("RPPR")&&skeleton.matches("harga(?: daftar| jual| awal)? *:? *#"+sep+
                    "(?:diskon|dipotong) #"+sep+"(?:lalu|kemudian) (?:diskon )?# dari sisa(?: harga)?"+sep+
                    "(?:biaya|biaya barang|hpp|harga pokok) *:? *#"+sep+ask))
                return bind(MARGIN,0,1,2,3);
            if(form("PPP","diskon","sampai","persetujuan","tambahan","sisa"))
                return bind(POTONGAN,0,1,2);
            if(form("RPPP","kontrak","diskon","retur","komisi","setelah retur"))return bind(KOMISI_NETO,0,1,2,3);
            if(form("NPPP","target","lolos","demo","membeli","prospek"))return bind(PROSPEK,0,1,2,3);
            if(form("RPPRP","peluang","lolos","menang","jika lolos","tanpa tahap"))return bind(PROYEKSI,0,1,2,3,4);
            if(form("RPRPRP","penjualan","tarif","pertama","berikut","sisa","lapisan"))return bind(LAPIS,0,2,1,4,3,5);
            if(form("PRP","margin","minimal","biaya","komisi","harga"))return bind(MINIMUM,1,2,0);
            if(form("RRN","per tahun","bulan penuh","naik","per tahun","prorata","ke 12")&&n[2].compareTo(BigDecimal.valueOf(12))==0){
                Matcher m=Pattern.compile("setelah ([a-z ]{3,12}) bulan penuh").matcher(text);
                check(m.find());return new UsulRumus(PRORATA,decimal(n[0]),decimal(n[1]),String.valueOf(word(m.group(1))));
            }
            if(form("RNRN","per tahun","bulan penuh","naik","per tahun","prorata","ke 12")&&n[3].compareTo(BigDecimal.valueOf(12))==0)
                return bind(PRORATA,0,2,1);
            if(form("RRP","omzet kotor","setelah retur","kontribusi","roas","impas"))return bind(ROAS,0,1,2);
            if(form("NNNRR","sama rata","iklan","pembeli","kontrol","kontribusi","biaya media")){
                check(n[1].max(n[2]).multiply(BigDecimal.valueOf(2)).compareTo(n[0])<=0&&n[0].remainder(BigDecimal.valueOf(2)).signum()==0);
                return bind(IKLAN,1,2,3,4);
            }
            if(form("RNRN","iklan","pelanggan","pada","total","tambahan anggaran"))return bind(MARJINAL,0,1,2,3);
            if(form("PPPP","sebelum","uji","pembanding","sesudah","perubahan pembanding"))return bind(SELISIH,0,1,2,3);
            if(form("NNNNR","mengklaim","mengklaim","identik","retur","biaya"))return bind(UNIK,0,1,2,3,4);
            if(form("RRNNPN","iklan","produksi","order","ulang","pembeli baru","membatalkan")){
                check(n[2].subtract(n[3]).compareTo(n[5])==0);
                return bind(CAC,0,1,5,4);
            }
            if(form("RRRR","anggaran sama","langsung x","dan y","x menggeser","y menggeser"))return bind(KANIBAL,0,2,1,3);
            // All three contributions per channel must use the same explicit suffix.
            if(form("RNNRRNNR","bulan ketiga","kanal x","biaya","kontribusi","kanal y","biaya","kontribusi")
                &&text.matches(".*biaya \\d+ ribu, kontribusi(?: tiap bulan)? \\d+, \\d+, \\d+ ribu\\. kanal y: biaya \\d+ ribu, kontribusi(?: tiap bulan)? \\d+, \\d+, \\d+ ribu\\..*")){
                for(int i:new int[]{1,2,5,6})n[i]=n[i].movePointRight(3);
                return bind(BALIK_MODAL,0,1,2,3,4,5,6,7);
            }
            // Equal cohorts and per-order payout must both be explicit; reject
            // negation, partial coverage, visitors/people in place of orders.
            if(shape.equals("NNRR")&&skeleton.matches(
                "(?:uji(?: acak)? )?(?:dua )?(?:kelompok|grup) sama besar(?::| menghasilkan) "+
                "# (?:order|pesanan) dengan mitra dan # (?:(?:order|pesanan) )?tanpa mitra"+sep+
                "kontribusi sebelum komisi #(?: per (?:order|pesanan))?"+sep+
                "(?:mitra dibayar|tarif|komisi) #(?: per (?:order|pesanan))? untuk (?:seluruh|semua) "+
                "(?:order|pesanan)(?: kelompok mitra| mitra)?[. ]*"+
                "(?:berapa (?:kenaikan |dampak )?kontribusi bersih(?: dibanding kontrol)?[.?]*)?"))
                return bind(AFFILIATE,0,1,2,3);
            if(form("RRRRP","produk","voucher","retur","ongkir","tidak masuk","komisi"))return bind(VOUCHER,0,1,2,4);
            if(form("PRRRR","komisi","batas","per pesanan","pesanan sah"))return bind(PLAFON,0,1,2,3,4);
            if(form("PRRPR","komisi","penjualan","retur","tarif asal","tarif","komisi baru"))return bind(KOREKSI,4,1,2,0);
            if(form("RNRNNN","per order","pertama","kelebihan","dibatalkan","tidak lolos"))return bind(PROGRESIF,3,4,5,1,0,2);
            if(form("NRNRR","x memberi","order tambahan","komisi","y memberi","order tambahan","komisi","kontribusi"))
                return bind(MITRA,0,1,2,3,4);
            if(form("NNNNNNNNN","gudang","saldo","stok","akhir")){
                Matcher month=Pattern.compile("\\b(januari|februari|maret|april|mei|juni|juli|agustus|september|oktober|november|desember)\\b").matcher(text);
                String common=null;
                int cnt=0;
                while(month.find()){
                    if(common==null)common=month.group();
                    check(common.equals(month.group())); cnt++;
                }
                check(cnt==5);
                int max=common.equals("februari")?28:common.matches("april|juni|september|november")?30:31;
                for(int i=0;i<9;i+=2)check(n[i].compareTo(BigDecimal.valueOf(max))<=0);
                return bind(STOK,8,0,1,2,3,4,5,6,7);
            }
            if(form("RRR","satu","paket","tertinggi","tender","terpisah"))return bind(TENDER,0,1,2);
            if(form("NRR","satu","paket","tertinggi","tender","terpisah")){
                Matcher amount=Pattern.compile("\\b([0-9]+) dan ([0-9]+) (ribu|juta|miliar)\\b").matcher(text);
                check(amount.find());
                String unit=amount.group(3);
                n[0]=n[0].movePointRight(unit.equals("juta")?6:unit.equals("ribu")?3:9);
                return bind(TENDER,0,1,2);
            }
            if(form("NNNN","pelanggan","bertransaksi","kedua bulan","tepat satu"))return bind(KOHOR,0,1,2,3);
            if(form("RNNRNN","pesanan","baris produk","pembayaran","pesanan","baris produk","pembayaran","kelebihan nilai"))
                return bind(GANDA,0,1,2,3,4,5);
            if(form("NPNPN","mengirim","retur","mengirim","retur","ganda","bukan pada retur"))return bind(RETUR,0,1,2,3,4);
            if(form("PPNNNNP","konversi","komposisi","acuan","perubahan","bauran")){
                check(n[2].add(n[3]).compareTo(BigDecimal.valueOf(100))==0&&n[4].add(n[5]).compareTo(BigDecimal.valueOf(100))==0);
                return bind(BAURAN,0,1,4,6);
            }
            if(form("RRRRR","pendapatan","awal","menambah","mengurangi","berhenti","pelanggan baru","pelanggan lama"))
                return bind(RETENSI,0,1,2,3);
            throw new IllegalArgumentException(HELP);
        }
    }
}
