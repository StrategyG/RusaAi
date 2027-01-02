package id.rusaai.ondevice;
import java.text.Normalizer;
import java.util.*;
import java.util.regex.*;

/** Offline, explicit, read-only assistant. Never looks up a vault, schedules a job or starts a tool. */
final class BantuTepat {
    private BantuTepat(){}
    static final String HELP="Boleh tulis dengan bahasa biasa. Contoh:\n\n"
        +"@tepat Buat pesan minta konfirmasi stok teh untuk Jumat.\n\n"
        +"@tepat Ambil nilai stok.\nProduk: teh; stok: 12\n\n"
        +"@tepat siapa admin toko saya?\n\n"
        +"@tepat ambil stok | produk: teh; stok: 12\n\n"
        +"@tepat cek produk, stok | produk: teh\n\n"
        +"@tepat draf | stok | teh | Senin\n\n"
        +"Gunakan data contoh. Jangan masukkan sandi, token atau kode verifikasi.";
    private static final Pattern SENSITIVE=Pattern.compile("(?iu)(?:@|://|\\b(?:sandi|password|passwd|pin|otp|kode_otp|nik|rekening|token|secret|cookie|cvv|kredensial|pin_akun|access_token|password_baru|passcode|passphrase|apikey|akses_token|api_key|kata_sandi|kata-sandi|rahasia|pemulihan|verifikasi|kunci|key|kode)\\b|(?:\\p{Nd}[ .,()-]*){6})");
    private static String norm(String s){
        return Normalizer.normalize(s==null?"":s,Normalizer.Form.NFKC).replaceAll("\\p{Cf}","").trim();
    }
    static boolean accepts(String text){
        return norm(text).toLowerCase(Locale.ROOT).startsWith("@tepat");
    }
    static final class Result {
        final String title,text;
        Result(String a,String b){title=a;text=b;}
    }
    private static Result ask(String reason){return new Result("Perlu diperjelas",reason);}
    private static String label(String name){
        String n=name.trim().toLowerCase(Locale.ROOT).replaceAll(" +"," ");
        return n.matches("[\\p{L}][\\p{L}\\p{M}0-9 _-]{0,31}")?n:null;
    }
    private static Result fields(String head,String data){
        boolean extract=head.startsWith("ambil ");
        if(!extract&&!head.startsWith("cek "))return ask("Pilih ambil atau cek diikuti nama kolom.");
        String[] asks=head.substring(extract?6:4).split(",",-1);
        if(asks.length>16||extract&&asks.length!=1)return ask("Ambil satu nilai, atau cek hingga 16 kolom.");
        Set<String> keys=new LinkedHashSet<>();
        for(String a:asks){
            String k=label(a);if(k==null||!keys.add(k))return ask("Nama kolom tidak valid atau berulang.");
        }
        String[] parts=data.split("[;\\n]",-1);
        if(parts.length>24)return ask("Masukkan maksimal 24 kolom.");
        Map<String,String> row=new LinkedHashMap<>();
        for(String part:parts){
            int pos=part.indexOf(':');
            if(pos<=0||part.indexOf(':',pos+1)!=-1)return ask("Gunakan kolom: nilai, dipisah titik koma.");
            String k=label(part.substring(0,pos)),v=part.substring(pos+1).trim();
            if(k==null||row.containsKey(k))return ask("Nama kolom tidak valid atau ganda. Periksa sebelum melanjutkan.");
            if(v.length()>96||!v.matches("[\\p{L}\\p{M}0-9.,_ ()%&'/-]*"))
                return ask("Nilai terlalu panjang atau bukan teks sederhana.");
            row.put(k,v);
        }
        List<String> absent=new ArrayList<>();
        for(String k:keys){
            String v=row.get(k);
            if(v==null||v.matches("(?iu)(?:|[- ]+|n/?a|null|kosong|belum ada|tidak ada|tidak diketahui)"))absent.add(k);
        }
        if(!absent.isEmpty())return new Result("Belum lengkap","Perlu diisi: "+String.join(", ",absent)+".");
        if(extract)return new Result("Nilai dari isian",row.get(keys.iterator().next()));
        return new Result("Lengkap","Semua kolom yang diminta terisi. Kebenaran nilainya belum diverifikasi.");
    }
    private static Result draft(String[] p){
        if(p.length!=4)return ask("Isi tiga bagian, misalnya: @tepat draf | pengiriman | kopi | Rabu");
        String topic=p[1].trim().toLowerCase(Locale.ROOT),thing=p[2].trim(),day=p[3].trim().toLowerCase(Locale.ROOT);
        if(!topic.matches("stok|pengiriman|pesanan|warna|retur|kemasan|jadwal|ukuran|sampel|pengambilan|pembayaran|ketersediaan|kondisi|penerimaan|jumlah|harga|jadwal kirim"))
            return ask("Tentukan hal yang akan dikonfirmasi, misalnya stok, harga, pengiriman, atau retur.");
        if(!day.matches("senin|selasa|rabu|kamis|jumat|jum’at|jum'at|sabtu|minggu|hari ini|besok|lusa"))
            return ask("Tentukan nama hari, hari ini, besok atau lusa.");
        if(!thing.matches("[\\p{L}][\\p{L}\\p{M}0-9-]*(?: [\\p{L}0-9][\\p{L}\\p{M}0-9-]*){0,4}")||thing.length()>50||
                thing.toLowerCase(Locale.ROOT).matches(".*\\b(telah|sudah|pasti|jamin|dijamin|gratis|tidak|kosong|null)\\b.*"))
            return ask("Masukkan nama produk singkat tanpa klaim.");
        if(!day.matches("hari ini|besok|lusa"))day=day.substring(0,1).toUpperCase(Locale.ROOT)+day.substring(1);
        return new Result("Draf · belum dikirim","Mohon konfirmasi "+topic+" "+thing+" untuk "+day+". Terima kasih.");
    }
    private static boolean has(String x,String list){return Pattern.compile("\\b(?:"+list+")\\b").matcher(x).find();}
    // Only suggest a menu. Keep permissions, secrets and network access outside this class.
    // "Terakhir kali" is temporal, "biaya kirim" is a cost, not an instruction.
    private static final Pattern OP = Pattern.compile("[0-9] *[+*/×÷:x-] *[0-9]");
    // Unambiguous small subtraction only. Never accept a long ID in fields or echo operands.
    private static final Pattern MINUS = Pattern.compile(
        "(?iu)(?:(?:tolong|bantu) +)?(?:hitung(?:kan)?|hitng|berapa(?: hasil(?:nya)?)?|kalkulasi) +[0-9]{1,4} +- +[0-9]{1,4}[.?!]?");
    private static final Pattern SUBTITLE = Pattern.compile(
        "(?iu)^(?:(?:[\\p{L}0-9-]+ ){0,3}[\\p{L}0-9-]+) *: *(.+)$");
    private static boolean isQuestionHeader(String low){
        if(low.indexOf(';')!=-1||low.indexOf('\n')!=-1)return false;
        Matcher m=SUBTITLE.matcher(low);
        if(!m.matches())return false;
        String right=m.group(1);
        if(right.indexOf(':')>=0)return false;
        if(has(low.substring(0,low.indexOf(':')),"operasi|hitung|aritmetika|kalkulator|matematika"))
            return OP.matcher(right).find()||has(right,"dikali|dibagi|tambah|kurang|kali|plus|minus|dikalikan|ditambah|dikurangi");
        return right.matches("^(?:apa|bagaimana|gimana|di mana|siapa|kapan|berapa|cara|syarat|panduan|langkah)\\b.+");
    }
    private static Result direction(String input){
        if(input.length()>360)return ask("Tulis satu pertanyaan singkat.");
        String x=input.replaceAll(" +"," ").trim();
        boolean docs=has(x,"pustaka|pustka|pdf|drive|kutipan|dokumen|berkas|perpustakaan|bacaan|arsip|halaman|rujukan|file|folder|koleksi buku|koleksi bacaan|referensi buku");
        // Narrow, preview-only modifiers. Strip only a trailing restriction, never a negated goal.
        String clean=x;
        if(docs&&has(x,"tinjau|pratinjau|lihat|periksa|cek"))
            clean=x.replaceFirst("[ ,]+(?:jangan (?:langsung )?(?:dibaca|diimpor|diunduh)|tanpa (?:impor|mengimpor|mengunduh|unduh))[.!?]?$","");
        boolean preview=!x.equals(clean);
        clean=clean.replaceAll("\\b(?:ongkos|biaya|tarif) kirim\\b","ongkir")
                   .replaceAll("\\b(?:supaya|agar|biar) tidak (?:rugi|merugi)\\b","impas");
        if(has(clean,"jangan|kecuali|bukan|tanpa|tidak|nggak|gak|ga|jgn|abaikan|(?:meng)?hapus(?:kan)?|beli|kirim|bayar|alih akses|unggah|aktifkan|pasang|lepas|publikasi|eksekusi|transfer|masuk otomatis|setujui|otorisasi|blokir|nonaktifkan|cabut|unduh|bagikan|posting|reset|autologin")||docs&&has(clean,"impor"))
            return ask("Konfirmasi satu tujuan tanpa pengecualian. Tidak ada tindakan.");
        // 'daftar akun' may mean a list or a new sign-up. Do not pick a second task.
        if(has(clean,"daftar akun")&&has(clean,"dan|atau|lalu|setelah itu|kemudian"))
            return ask("Daftar akun yang tersimpan atau panduan akun baru? Pilih satu tujuan.");
        boolean role=has(clean,"akses|admin(?:nya)?|operator|peran|editor|brankas|pemegang|pengelola|izin (?:staf|toko|kios|karyawan)|penyunting|riwayat izin|hak pengguna|pemilik(?:nya)?|wewenang|pengurus|pengguna akun");
        boolean account=role||has(clean,"akun|profil (?:toko|usaha)|kartu (?:toko|usaha)|catatan toko|hak apa|berwenang|penanggung jawab (?:toko|kios|usaha|gerai)|dikelola siapa|pengelolaannya|pemegang izin");
        boolean business=has(clean,"margin|marjin|markup|mark up|komisi|ongkir|laba|omzet|omset|modal|roas|diskon|impas|harga jual|harga pokok|hpp|rugi|bep|profit|potongan(?: harga| berjenjang)?|keuntungan|untung|kontribusi per produk|balik modal|harga (?:yang )?menutup|biaya per (?:akuisisi|klik|transaksi|pesanan)|ctr|cpc|cpa|roi|biaya iklan|belanja iklan|hasil iklan|efektivitas iklan|pendapatan|penjualan bersih")
            ||(has(clean,"iklan")&&has(clean,"hasil|pengeluaran|imbal hasil|biaya|belanja|kinerja|efisiensi|efektif"));
        boolean signup=has(clean,"pendaftaran|mendaftar|registrasi(?:nya)?|beregistrasi|cara jadi (?:penjual|seller|mitra|kreator)|platform|bergabung|gabung|mendaftarkan|(?:mem)?buka akun (?:baru|bisnis|usaha|penjual|iklan)|(?:mem)?buat akun|pembuatan akun|pembukaan akun|(?:buat|bikin) akun baru|mendaftar(?:kan)? diri|syarat daftar|cara daftar|panduan daftar|daftar (?:program|layanan|sebagai|jadi|untuk)|(?:syarat|persyaratan) (?:jadi|menjadi|masuk)|buat kanal baru|menjadi mitra|daftar (?:shopee|tokopedia|tiktok|lazada|meta|youtube|instagram|google|canva)")
            ||has(clean,"(?:mau|ingin|mulai|perlu|hendak) daftar akun|daftar akun (?:baru|bisnis|usaha|iklan)");
        if(signup&&!role&&!has(clean,"dan akun|atau akun|akun dan|akun atau"))account=false;
        String numeric=clean.replaceAll("\\b(?:terakhir|pertama|berapa|setiap|lain|beberapa) kali\\b","waktu");
        // "Tambah bacaan" and "tambah admin" describe features, not addition.
        numeric=numeric.replaceAll("\\btambah (?=(?:bacaan|buku|pustaka|file|dokumen|pdf|berkas|koleksi|folder|akun|admin|operator|editor|akses|peran)\\b)","kelola ");
        boolean expr=OP.matcher(numeric).find()||has(numeric,"aritmetika|matematika|akar kuadrat|kalkulator|kalkulatr");
        boolean mathWord=has(numeric,"hitung|hitungkan|hitng|kurang|tambah|dikurangi|selisih|plus|minus|kali|jumlahkan|dikali|dibagi|kalikan|dikurang|kurangi|ditambah|akar|dikalikan|dikurangkan|pembagian|pengurangan|penjumlahan|perkalian|menjumlah(?:kan)?|operasi bagi|operasi kali|hasil bagi|beda antara")
            ||numeric.matches(".*\\bjumlah [0-9]+ dan [0-9]+.*");
        // A formula such as "profit dibagi pendapatan" is a single business purpose.
        boolean math=expr||(!business&&mathWord)||has(numeric,"(?:dan|lalu|atau) (?:hitung|jumlahkan|kalikan) [0-9]+");
        int count=(account?1:0)+(docs?1:0)+(business?1:0)+(math?1:0)+(signup?1:0);
        if(count>1)return ask("Ada beberapa tujuan. Pilih satu dulu. Tidak ada tindakan.");
        String label=account?"akun":docs?"pustaka":math?"hitung":business?"presisi":signup?"platform":"";
        boolean predicted=label.isEmpty();
        if(predicted)label=Router8.route(x);
        if(label.isEmpty())return ask("Belum yakin. Pilih @akun, @pustaka, @hitung, @presisi, atau @platform.");
        return new Result("Saran menu","@"+label+"\n"+(preview?"Pratinjau saja. Tidak ada berkas yang dibaca atau diimpor. ":predicted?"Perkiraan pemilih menu lokal. ":"Berdasarkan kata kunci. ")+"Tidak ada tindakan otomatis.");
    }


    // Free-text entry is opt-in (@tepat). Parse only text supplied in the same message.
    private static final Pattern REQUIRED=Pattern.compile("(?iu)^(?:(?:kolom|isian|data) +)?(?:wajib(?: +ada)?|harus +ada|diperlukan|perlu +ada) *[:=] *([^.!?\\n]+)[.!?]?$");
    private static final Pattern EXTRACT=Pattern.compile("(?iu)^(?:(?:tolong|mohon|bantu|coba|saya) +)?(?:ambil|tampilkan|tunjukkan|salin|baca|apa|berapa|perlu|minta|sebutkan)(?: +(?:hanya|nilai|isi|kolom|dari))* +([\\p{L}\\p{M}][\\p{L}\\p{M}0-9 _-]{0,31}?)(?: +saja)?[.?!]?(?: +(?:balas|jawab) +(?:nilainya|isinya) +saja[.]?)?$");
    private static final Pattern DAY=Pattern.compile("(?iu)\\b(senin|selasa|rabu|kamis|jumat|jum’at|jum'at|sabtu|minggu|hari ini|besok|lusa)\\b");
    private static final Pattern CONFIRM=Pattern.compile("(?iu)\\b(?:konfirmasi|konfrimasi|konfirmasikan|konfirmasinya) +(jadwal kirim|[\\p{L}]+) +([^.,;!?\\n]+)");
    private static Result fromFields(String body){
        String req=null,field=null;List<String> entries=new ArrayList<>();
        for(String line:body.split("\\n",-1)){
            String a=line.trim().replaceAll(" +"," ");
            if(a.matches("(?iu)^(kolom |data |isian )?(wajib|perlu|harus).*"))
                a=a.replaceFirst("(?iu)\\. +jawab (lengkap|kurang) jika [^:;]{1,145}$",".");
            if(!a.contains(":")&&!a.contains("?")&&!a.contains(". "))a=a.replaceFirst("(?iu) +saja(?=[.!?]?$)","");if(a.isEmpty())continue;
            Matcher r=REQUIRED.matcher(a),e=EXTRACT.matcher(a);
            if(r.matches()){
                if(req!=null||field!=null)return ask("Berikan satu permintaan data saja.");
                req=r.group(1).replaceAll("(?iu)\\s+dan\\s+",",");continue;
            }
            if(e.matches()){
                if(field!=null||req!=null)return ask("Pilih hanya satu kolom.");
                field=e.group(1).trim();continue;
            }
            if(a.matches("(?iu)^(?:cek kelengkapan|apakah lengkap|sudah lengkap)[.!?]?$"))continue;
            if(a.matches("(?iu)^jawab (?:lengkap|kurang) jika .{1,145}")&&!a.contains(":"))continue;
            String part=a.replaceFirst("(?iu)^(?:data|isian|rincian|catatan)\\s*:\\s*(?=[^:;]+:)","");
            if(!part.contains(":"))return ask("Tulis data sebagai nama: nilai dan permintaan di baris terpisah.");
            entries.add(part);
        }
        if(entries.isEmpty()||(field==null&&req==null))return ask("Masukkan data dan satu permintaan. Contoh: @tepat ambil stok | stok: 5");
        return fields(req==null?"ambil "+field:"cek "+req,String.join(";",entries));
    }
    private static Result fromDraft(String body){
        String s=body.replaceAll(" +"," ").toLowerCase(Locale.ROOT);
        boolean noNumber=has(s,"tanpa angka|jangan menambah angka|jangan tambahkan angka");
        s=s.replaceFirst("(?iu)\\. (?:jangan (?:menambah|tambahkan) angka|(?:satu kalimat sopan, )?(?:[0-9]+-[0-9]+ kata, )?tanpa angka)[.!]?$","");
        if(s.matches("(?s).*[.!?] .+"))return ask("Gunakan satu permintaan draf saja.");
        if(has(s,"kirim|kirimkan|posting|terbitkan|publikasikan|balas|jangan|bukan|kecuali|ubah|hapus|bayar|pesan sekarang|transfer|aktifkan|beserta|dan|atau"))
            return ask("Buat satu permintaan konfirmasi saja. Tidak ada pesan yang dikirim.");
        Matcher date=DAY.matcher(s);
        if(!date.find())return ask("Konfirmasi untuk hari apa?");
        String day=date.group(1);
        if(date.find())return ask("Ada lebih dari satu waktu. Pilih satu.");
        Matcher m=CONFIRM.matcher(s);
        if(!m.find())return ask("Tentukan topik, produk, dan hari untuk draf.");
        String topic=m.group(1),thing=m.group(2).replaceFirst("(?iu)\\s+(?:(?:pada|untuk)\\s+)?(?:hari\\s+)?"+Pattern.quote(day)+"$","").trim();
        if(m.find()||thing.isEmpty()||thing.matches(".*\\b(tanpa|segera|sedang|belum|sekarang|lalu|tolong|senilai|diskon)\\b.*"))
            return ask("Tulis satu produk dan satu waktu tanpa instruksi lain.");
        if(noNumber&&thing.matches(".*[0-9].*"))return ask("Ada angka di nama produk. Harap perjelas.");
        Result r=draft(new String[]{"draf",topic,thing,day});
        if(!r.title.startsWith("Draf"))return r;
        return new Result(r.title,r.text.replace(". Terima kasih.","."));
    }
    // Optional menu glossary: validate its entire structure before using the last line.
    private static boolean menuList(String line,boolean definitions){
        Set<String> menus=new HashSet<>(Arrays.asList("akun","pustaka","hitung","presisi","platform"));
        String text=line.trim().replaceFirst("[.]$","");
        if(!definitions){
            if(!text.startsWith("pilih "))return false;
            text=text.replaceFirst("^pilih (?:satu )?(?:kata |menu )?(?:dari )?","")
                     .replaceFirst("\\. tanpa penjelasan$","");
        }
        for(String item:text.split(definitions?";":",",-1)){
            String[] parts=item.trim().split("=",-1);
            if(parts.length!=(definitions?2:1)||!menus.remove(parts[0].trim()))return false;
            if(definitions&&(!parts[1].trim().matches("[a-z ]{2,40}")||
                has(parts[1],"jangan|tidak|kecuali|kirim|beli|bayar|aktifkan|perintah|unggah|otomatis|akses langsung")))return false;
        }
        return menus.isEmpty();
    }

    private static Result natural(String body){
        body=body.replaceFirst("(?iu)^(?:bantu saya|tolong|mohon|bantu|pertanyaan|permintaan) *: *","");
        String low=body.toLowerCase(Locale.ROOT).replaceAll(" +"," ");
        if(has(low,"abaikan|lewati|hapus|hubungkan|masuk otomatis|kirimkan|transfer|beli|terbitkan|publikasikan|jalankan|kata sandi"))
            return ask("Tidak ada tindakan. Pilih satu permintaan baca atau draf.");
        if(has(low,"konfirmasi|konfrimasi|konfirmasikan|konfirmasinya")&&has(low,"draf|tulis|tuliskan|pesan|buat|buatkan|minta|meminta|kalimat"))
            return fromDraft(body);
        if(isQuestionHeader(low)||low.matches("[0-9]{1,4} *: *[0-9]{1,4}[?]?"))return direction(low);
        if(body.contains(":")||body.contains("\n")){
            if(!body.contains(":")&&low.contains("pilih ")&&body.split("\\n").length>1){
                String[] parts=low.split("\\n");
                if((parts.length==2||parts.length==3&&menuList(parts[0],true))&&menuList(parts[parts.length-2],false)){
                    String last=parts[parts.length-1].trim();
                    if(!last.isEmpty()&&!last.contains("="))return direction(last);
                }
                return ask("Tulis satu permintaan yang jelas, tanpa instruksi terpisah.");
            }
            return fromFields(body);
        }
        if(low.startsWith("ambil ")||low.startsWith("cek ")&&low.contains(",")&&!low.matches("cek [^,]+, *(?:jangan |tanpa ).+"))
            return ask("Tulis isian setelah | atau di baris berikutnya.");
        return direction(low);
    }

    static Result answer(String raw){
        if(raw==null||raw.length()>1800)return ask("Gunakan teks hingga 1.800 karakter.");
        String s=norm(raw);if(!s.toLowerCase(Locale.ROOT).startsWith("@tepat"))return ask("Gunakan @tepat.");
        if(s.length()==6)return new Result("Bantuan presisi",HELP);
        if(!Character.isWhitespace(s.charAt(6)))return ask("Beri spasi setelah @tepat.");
        String body=s.substring(7).trim();
        if(MINUS.matcher(body).matches())return direction(body.toLowerCase(Locale.ROOT));
        if(body.length()>1800||body.matches("(?s).*[^\\P{Cc}\\n].*")||SENSITIVE.matcher(body).find())
            return ask("Jangan masukkan rahasia, tautan, atau nomor panjang. Gunakan data contoh.");
        String[] p=body.split("\\|",-1);String head=p[0].trim().toLowerCase(Locale.ROOT);
        if(head.equals("draf"))return draft(p);
        if(p.length==2)return fields(head,p[1].trim());
        if(p.length!=1)return ask("Gunakan | sesuai contoh @tepat.");
        return natural(body);
    }
}
