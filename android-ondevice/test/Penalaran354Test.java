package id.rusaai.ondevice;
import java.util.*;
public final class Penalaran354Test {
    static int n;
    static void ok(boolean b,String msg){if(!b)throw new AssertionError(msg);n++;}
    static String base="@banding\ntujuan=pilih\nkriteria=cepat:3;privasi:5\n";
    static String a="opsi=HP|4,5|lulus|uji pengguna\n", b="opsi=Colab|5,2|lulus|uji pengguna\n";
    static Deterministik353.Result run(String s){return Penalaran354.decide(s);}
    public static void main(String[] args){
        ok(Penalaran354.analisis("@analisis proyek"),"explicit command");
        ok(Penalaran354.analisis("@ANALISIS\ntujuan"),"newline/case");
        ok(!Penalaran354.analisis("@analisisx"),"prefix spoof");
        ok(!Penalaran354.hasTask("@analisis"),"empty");
        ok(Penalaran354.hasTask("@analisis x"),"task");
        ok(Penalaran354.structuredWire(Penalaran354.wrap("data")),"wire marker");
        ok(Penalaran354.wrap("data").endsWith("data"),"data preserved");
        ok(!Penalaran354.structuredWire("abc"+Penalaran354.MARK),"not prefix");
        String good="TUJUAN: tujuan\nDATA: data\nASUMSI: belum diketahui\nOPSI: dua pilihan\nRISIKO: tergantung\nUJI: verifikasi\nKESIMPULAN: sementara";
        ok(Penalaran354.missing(good).isEmpty(),"seven filled sections");
        ok(Penalaran354.missing("TUJUAN:\nDATA: abc").contains("TUJUAN"),"empty section");
        ok(Penalaran354.missing("").size()==7,"empty answer");
        ok(Penalaran354.label(good).contains("belum diverifikasi"),"never verified");
        ok(Penalaran354.label("jawaban").contains("belum lengkap"),"missing labels");
        Deterministik353.Result r=run(base+a+b);
        ok(r.ok,"valid matrix");ok(r.text.contains("HP: 37/40"),"exact total");ok(r.text.contains("Colab: 25/40"),"exact second");
        ok(r.text.contains("SELISIH PUNCAK: 12"),"margin");ok(r.text.contains("0/4"),"stable");ok(r.text.contains("HP unggul"),"ranking");
        ok(run(base+a+b.replace("|lulus|","|belum|")).text.contains("belum ada minimal dua"),"unknown gate withheld");
        ok(run(base+a+b.replace("|lulus|","|gagal|")).text.contains("Colab (gagal)"),"failed gate excluded");
        ok(run(base+a+a.replace("HP","HP2")).text.contains("seri"),"ties");
        String unstable="@banding\ntujuan=x\nkriteria=a:3;b:3\nopsi=A|5,3|lulus|bukti A\nopsi=B|3,5|lulus|bukti B";
        ok(run(unstable).text.contains("seri"),"weighted tie");
        ok(run(unstable.replace("a:3","a:4")).text.contains("sensitif"),"sensitivity");
        for(String bad:new String[]{base+a,base+a+b.replace("5,2","5,6"),base+a+b.replace("5,2","5"),base+a+b.replace("|lulus|","|ok|"),base+a+b.replace("uji pengguna",""),base+a+a,base.replace("privasi:5","cepat:5")+a+b,base.replace("cepat:3","cepat:0")+a+b,base+a+b+"extra",base+a+b.replace("5,2","5.0,2"),base+a+b.replace("Colab","HP"),base+a+b.replace("uji pengguna","x\u202E"),base+"tujuan=duplikat\n"+a+b})
            ok(!run(bad).ok,"bad rejected: "+bad);
        ok(Deterministik353.critical("@analisis hitung margin"),"critical remains blocked");
        System.out.println("PENALARAN 354: "+n+"/"+n+" PASS");
    }
}
