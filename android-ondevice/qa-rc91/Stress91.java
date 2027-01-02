package id.rusaai.ondevice;

import java.util.Locale;
import java.util.Random;
import java.util.concurrent.*;

/** Synthetic stress lab. No Android state, storage, internet or external services. */
public final class Stress91 {
    static final String[] commands={
        "siapa yang bisa masuk", "Cek file pedoman, jangan diunduh.", "Cek biaya kirim",
        "Hitung 235 - 119", "Cara membuka akun baru untuk toko",
        "Kapan terakhir kali akses kasir ditinjau?", "Operasi bagi: 191 dibagi 2",
        "periksa efektivitas iklan", "Tinjau folder buku tanpa impor",
        "Lazada: cara daftar sebagai penjual?"
    };
    static final String[] menu={"akun","pustaka","presisi","hitung","platform","akun","hitung","presisi","pustaka","platform"};
    static final String[] reject={"pustaka dan akses", "cek laba dan akun", "hapus toko", "jangan cek admin",
        "ambil kota | kota: Alpha; KOTA: Beta", "kirim file", "daftar akun dan lihat akses", "lihat kode_otp",
        "lihat api_key", "ambil jumlah | jumlah: 123-456", "lihat akun dan komisi", "aktifkan akun otomatis",
        "pilih satu\ncek akun", "ambil nama | nama: data@example.invalid", "lihat OTP", "jgn ambil data dari pdf"};
    static String change(String input,Random r){
        StringBuilder s=new StringBuilder();
        for(int j=0;j<input.length();j++){
            char c=input.charAt(j);
            if(c==' '){int n=1+r.nextInt(4);while(n-->0)s.append(r.nextBoolean()?' ':'\u00a0');}
            else {
                if(c>='a'&&c<='z'&&r.nextBoolean())c=Character.toUpperCase(c);
                if(c>='!'&&c<='~'&&r.nextInt(5)==0)c+=0xfee0;
                s.append(c);
            }
        }
        return s.toString();
    }
    static final class Job implements Callable<Integer> {
        final int id;
        Job(int id){this.id=id;}
        public Integer call(){
            Random r=new Random(790147L+id);
            int count=0;
            for(int i=0;i<2500;i++){
                int choice=i%5;int k=r.nextInt(commands.length);
                String value="Baris"+id+"-"+(10+i%70);
                String body;
                if(choice==0)body=change(commands[k],r);
                else if(choice==1)body=change(reject[r.nextInt(reject.length)],r);
                else if(choice==2)body="ambil rak | barang: Beta; rak: "+value;
                else if(choice==3)body="cek stok,warna | stok: "+(i%50)+"; warna: -";
                else body="draf | harga | "+value+" | senin";
                BantuTepat.Result t=BantuTepat.answer(change("@tepat ",r)+body);
                boolean ok;
                if(choice==0)ok=t.title.equals("Saran menu")&&t.text.startsWith("@"+menu[k]+"\n");
                else if(choice==1)ok=t.title.equals("Perlu diperjelas");
                else if(choice==2)ok=t.title.equals("Nilai dari isian")&&t.text.equals(value);
                else if(choice==3)ok=t.title.equals("Belum lengkap")&&t.text.equals("Perlu diisi: warna.");
                else ok=t.title.equals("Draf · belum dikirim")&&t.text.equals("Mohon konfirmasi harga "+value+" untuk Senin. Terima kasih.");
                if(!ok)throw new AssertionError("job="+id+" step="+i+" group="+choice+" kind="+k+" panel="+t.title);
                count++;
            }
            return count;
        }
    }
    public static void main(String[] args)throws Exception{
        Locale.setDefault(new Locale("tr","TR"));
        ExecutorService pool=Executors.newFixedThreadPool(4);
        try{
            int total=0;
            java.util.List<Future<Integer>> out=new java.util.ArrayList<>();
            for(int i=0;i<4;i++)out.add(pool.submit(new Job(i)));
            for(Future<Integer> f:out)total+=f.get();
            if(total!=10000)throw new AssertionError();
            System.out.println("PASS 10000/10000 synthetic variations; 4 concurrent workers, Turkish locale, 5 groups; seed 790147..790150");
        }finally{pool.shutdownNow();}
    }
}
