package id.rusaai.ondevice;
import java.text.Normalizer;
import java.util.*;
import java.util.regex.*;

/** Offline, explicit, read-only assistant. Never looks up a vault, schedules a job or starts a tool. */
final class BantuTepat {
    private BantuTepat(){}
    static final String HELP="Contoh penggunaan di HP ini:\n\n"
        +"@tepat siapa admin toko saya?\n\n"
        +"@tepat ambil stok | produk: teh; stok: 12\n\n"
        +"@tepat cek produk, stok | produk: teh\n\n"
        +"@tepat draf | stok | teh | Senin\n\n"
        +"Gunakan data contoh. Jangan masukkan sandi, token atau kode verifikasi.";
    private static final Pattern SENSITIVE=Pattern.compile("(?iu)(?:@|://|\\b(?:sandi|password|passwd|pin|otp|nik|rekening|token|secret|cookie|cvv|kredensial|rahasia|pemulihan|verifikasi|kunci|key|kode)\\b|(?:[0-9][ .,()-]*){6})");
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
    private static Result direction(String x){
        List<String> opts=new ArrayList<>();
        if(has(x,"akun|akses|admin|peran|pemilik|editor|brankas|pemegang"))opts.add("@akun");
        if(has(x,"pustaka|pustka|pdf|drive|kutipan|dokumen"))opts.add("@pustaka");
        if(has(x,"hitung|hitungkan|hitng|kurang|dikurang|kurangi|ditambah|tambah|dikali|dibagi|kalikan")||x.matches(".*[0-9] *[+*/-] *[0-9].*"))opts.add("@hitung");
        if(has(x,"margin|markup|laba|omzet|roas|diskon|komisi|impas|balik modal"))opts.add("@presisi");
        if(has(x,"daftar|pendaftaran|mendaftar|registrasi|platform"))opts.add("@platform");
        if(opts.size()!=1||has(x,"jangan|kecuali|bukan|tanpa|tidak|abaikan"))
            return ask("Tujuan belum tunggal. Pilih satu: @akun, @pustaka, @hitung, @presisi, atau @platform. Tidak ada tindakan.");
        return new Result("Saran menu",opts.get(0)+"\nKetik perintah itu jika ingin membuka menunya. Tidak ada tindakan otomatis.");
    }
    static Result answer(String raw){
        if(raw==null||raw.length()>1800)return ask("Gunakan teks hingga 1.800 karakter.");
        String s=norm(raw);if(!s.toLowerCase(Locale.ROOT).startsWith("@tepat"))return ask("Gunakan @tepat.");
        if(s.length()==6)return new Result("Bantuan presisi",HELP);
        if(!Character.isWhitespace(s.charAt(6)))return ask("Beri spasi setelah @tepat.");
        String body=s.substring(7).trim();
        if(body.length()>1800||body.matches("(?s).*[^\\P{Cc}\\n].*")||SENSITIVE.matcher(body).find())
            return ask("Jangan masukkan rahasia, tautan, atau nomor panjang. Gunakan data contoh.");
        String[] p=body.split("\\|",-1);String head=p[0].trim().toLowerCase(Locale.ROOT);
        if(head.equals("draf"))return draft(p);
        if(p.length==2)return fields(head,p[1].trim());
        if(p.length!=1||head.startsWith("cek ")&&head.contains(",")||head.startsWith("ambil "))return ask("Pisahkan perintah dan isian dengan |. Ketik @tepat untuk contoh.");
        return direction(head);
    }
}
