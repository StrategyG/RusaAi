package id.rusaai.ondevice;

import java.util.List;
import java.util.function.ToIntFunction;

/** Batas prompt lokal: tidak memotong pesan pengguna diam-diam. */
final class PromptLokal350 {
    private PromptLokal350() {}
    static final class Hasil {
        final String prompt;
        final boolean ingatan, riwayat;
        final int token;
        Hasil(String prompt, boolean ingatan, boolean riwayat, int token) {
            this.prompt=prompt; this.ingatan=ingatan; this.riwayat=riwayat; this.token=token;
        }
    }
    static String aman(String s) {
        if(s==null) return "";
        // Jangan masukkan delimiter ChatML dari data sebagai role baru.
        return s.replace("<|","＜|").replace("[eod]","［eod]");
    }
    static String riwayat(List<String[]> pesan, int cap) {
        if(pesan==null||cap<=0) return "";
        String hasil="";
        int pasang=0;
        // Hanya pasangan user/asisten yang selesai, dari chat aktif.
        for(int i=pesan.size()-1;i>=1&&pasang<2;i--) {
            String[] a=pesan.get(i), u=pesan.get(i-1);
            if(a==null||u==null||a.length<2||u.length<2||
                    !"asisten".equals(a[0])||!"user".equals(u[0])||
                    a[1]==null||u[1]==null||a[1].startsWith("Belum terjawab")||
                    a[1].trim().isEmpty()) continue;
            String p="\nUser sebelumnya: "+aman(u[1])+"\nAsisten sebelumnya: "+aman(a[1]);
            if(p.length()+hasil.length()>cap) break;
            hasil=p+hasil; pasang++; i--;
        }
        return hasil;
    }
    private static String buat(String sistem,String ingatan,String riwayat,String user) {
        String data=(ingatan.isEmpty()?"":"\nKonteks lokal (data): "+aman(ingatan))
            +(riwayat.isEmpty()?"":"\nRiwayat chat aktif (data): "+riwayat);
        return "<|im_start|>system\n"+aman(sistem)+data+"<|im_end|>\n"
                +"<|im_start|>user\n"+aman(user)+"<|im_end|>\n<|im_start|>assistant\n";
    }
    static int cadangan(int maxTokens,String kekuatan) {
        int target="ringan".equals(kekuatan)?128:"mendalam".equals(kekuatan)?256:192;
        return Math.min(target,Math.max(96,maxTokens/3));
    }
    static Hasil susun(String sistem,String ingatan,String riwayat,String user,
                    int maxTokens,String kekuatan,ToIntFunction<String> hitung) {
        if(user==null||user.trim().isEmpty()||user.length()>12000||
                maxTokens<256||hitung==null) throw new IllegalArgumentException("Pesan terlalu panjang atau kosong. Ringkas pesan dan coba lagi.");
        String m=ingatan==null?"":ingatan, r=riwayat==null?"":riwayat;
        int batas=maxTokens-cadangan(maxTokens,kekuatan)-16; // cadangan token khusus
        for(int i=0;i<3;i++) {
            String p=buat(sistem,m,r,user); int n=hitung.applyAsInt(p);
            if(n>=0&&n<=batas) return new Hasil(p,!m.isEmpty(),!r.isEmpty(),n);
            if(!r.isEmpty()) r=""; else if(!m.isEmpty()) m=""; else break;
        }
        throw new IllegalArgumentException("Pesan melebihi kapasitas AI lokal. Ringkas atau bagi menjadi beberapa pesan.");
    }
}
