package id.rusaai.ondevice;
import java.io.*;
import java.security.MessageDigest;

/** Guard resource and trust boundaries before decoding or caching external data. */
final class KeamananLokal350 {
    private KeamananLokal350(){}
    static String alasan(double ram,boolean low,double ruang,double baterai,boolean mengisi,double suhu,boolean ekstraksi){
        if(suhu>=45) return "HP terlalu panas. Dinginkan sebelum memakai AI lokal.";
        if(!mengisi&&baterai>=0&&baterai<=5) return "Baterai hampir habis. Isi daya sebelum memakai AI lokal.";
        if(low||(ram>=0&&ram<256)) return "RAM sedang sangat sempit. Tutup aplikasi lain dan coba lagi.";
        if(ekstraksi&&ruang>=0&&ruang<650) return "Butuh minimal 650 MB ruang bebas untuk menyiapkan model lokal.";
        return "";
    }
    static boolean izinProaktif(boolean configValid,boolean usulan,boolean setuju){
        return configValid&&usulan&&setuju;
    }
    static String izinHeartbeat(boolean proaktif,boolean setuju,String interval){
        return proaktif&&setuju&&interval!=null ? interval:"mati";
    }
    static boolean pertahankanIzinHeartbeat(boolean lamaAktif,String lama,String baru){
        return lamaAktif&&lama!=null&&!"mati".equals(lama)&&lama.equals(baru);
    }
    static byte[] bacaBatas(InputStream in,long cap)throws IOException{
        if(in==null||cap<0||cap>64L*1024*1024)throw new IllegalArgumentException("Batas tidak sah");
        ByteArrayOutputStream out=new ByteArrayOutputStream();
        byte[] buf=new byte[16384];long total=0;
        for(int n;(n=in.read(buf))!=-1;){
            total+=n;if(total>cap)throw new IOException("Berkas melebihi batas");
            if(n>0)out.write(buf,0,n);
        }
        return out.toByteArray();
    }
    static boolean manifestSama(byte[] resmi,byte[] kandidat){
        return resmi!=null&&resmi.length>0&&kandidat!=null
            &&MessageDigest.isEqual(resmi,kandidat);
    }
}
