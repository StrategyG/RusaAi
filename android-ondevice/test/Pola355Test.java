package id.rusaai.ondevice;
import java.math.BigDecimal;
import java.util.*;
public final class Pola355Test{
 static int n;
 static void ok(boolean b,String m){if(!b)throw new AssertionError(m);n++;}
 static String pre="@pola\ninterval=hari\n";
 static Deterministik353.Result run(String s){return Pola355.analyze(s);}
 static BigDecimal[] v(String... a){return Arrays.stream(a).map(BigDecimal::new).toArray(BigDecimal[]::new);}
 public static void main(String[] args){
  ok(Pola355.command("@POLA\n"),"command case");ok(!Pola355.command("@polax"),"prefix");
  String input=pre+"seri=A|1,2,3,4,5,6,7,8\nseri=B|8,7,6,5,4,3,2,1";
  Deterministik353.Result r=run(input);
  ok(r.ok,"valid data");ok(r.text.contains("Rata-rata: 4.5; median: 4.5"),"even median");
  ok(r.text.contains("Perubahan awal→akhir: 7; slope linear per interval: 1"),"exact slope");
  ok(r.text.contains("A ↔ B: -1.0000"),"negative correlation");ok(r.text.contains("naik 7, turun 0, tetap 0"),"directions");
  ok(r.text.contains("Anomali potensial IQR"),"iqr");ok(r.text.contains("bukan kausalitas"),"no causal claim");
  ok(run(pre+"seri=A|1,2,3,4,5").text.contains("median: 3"),"odd median");
  ok(run(pre+"seri=A|1,1,1,1,1,1,1,100").text.contains("#8=100"),"outlier");
  ok(run(pre+"seri=A|1,2,3,4").text.contains("data belum cukup"),"small n no anomaly");
  ok(run(pre+"seri=A|1,1,1,1\nseri=B|2,3,4,5").text.contains("tidak terdefinisi"),"constant");
  ok(run(pre+"periode=2\nseri=A|1,2,1,2,1,2").text.contains("Autokorelasi lag 2: 1.0000"),"lag");
  ok(run(pre+"periode=3\nseri=A|1,2,3,4").text.contains("data kurang"),"cycle minimum");
  ok(Pola355.corr(v("100000000","100000001","100000002"),v("1","2","3")).equals("1.0000"),"large offset exact products");
  ok(Pola355.slope(v("0.1","0.2","0.3","0.4")).toPlainString().equals("0.100000"),"decimal slope");
  ok(Pola355.corr(v("1","2","3"),v("2","4","6")).equals(Pola355.corr(v("2","4","6"),v("1","2","3"))),"symmetry");
  for(String bad:new String[]{pre,pre+"seri=A|1,2,3",pre+"seri=A|1,2,,4",pre+"seri=A|1,2,NA,4",pre+"seri=A|1,2,3,NaN",pre+"seri=A|1,2,3,1000000001",pre+"seri=A|1,2,3,4\nseri=a|1,2,3,4",pre+"seri=A|1,2,3,4\nseri=B|1,2,3,4,5",pre+"periode=1\nseri=A|1,2,3,4",pre+"periode=2\nperiode=3\nseri=A|1,2,3,4",pre+"interval=bulan\nseri=A|1,2,3,4","@pola\nseri=A|1,2,3,4",pre+"seri=A|1,2,3,4\nunknown=x",pre+"seri=A|1e4,2,3,4",pre+"seri=A|1,2,3,4.9999999",pre+"seri=A\u202E|1,2,3,4"})
    ok(!run(bad).ok,"reject invalid");
  ok(Penalaran354.analisis("@holistik masalah"),"holistic explicit");
  ok(Penalaran354.hasTask("@evaluasi proyek"),"evaluation explicit");
  ok(!Penalaran354.hasTask("@holistik"),"no empty");
  ok(!Penalaran354.analisis("@evaluasix"),"no prefix collision");
  String hol=Penalaran354.wrap("@holistik proyek"),eval=Penalaran354.wrap("@evaluasi proyek");
  ok(hol.startsWith(Penalaran354.HOLISTIC_MARK),"hol marker");
  ok(eval.startsWith(Penalaran354.EVAL_MARK),"eval marker");
  ok(Penalaran354.structuredWire(hol)&&Penalaran354.structuredWire(eval),"wire detection");
  ok(Penalaran354.missing("",hol).size()==9,"nine holistic headings");ok(Penalaran354.missing("",eval).size()==8,"eight evaluation headings");
  ok(Penalaran354.label("TUJUAN: sesuatu",hol).contains("belum lengkap"),"insufficient honest");
  String full="TUJUAN: tujuan\nDATA: data\nFAKTOR: faktor\nHUBUNGAN: hubungan\nHIPOTESIS: dugaan\nSKENARIO: skenario\nRISIKO: risiko\nUJI: tes\nKESIMPULAN: sementara";
  ok(Penalaran354.label(full,hol).equals("Draf analisis holistik (belum diverifikasi)"),"hol label not verification");
  ok(Deterministik353.critical("@holistik hitung margin toko"),"critical gate invariant");
  ok(Penalaran354.instruksiLokal("@holistik proyek").length()<230,"bounded local instruction");
  ok(Penalaran354.instruksiLokal("@holistik proyek").contains("maksimal tiga kalimat"),"short local budget");
  ok(hol.contains("SKENARIO:")&&hol.contains("HIPOTESIS:"),"full remote contract retained");
  Deterministik353.Result sheet=Penalaran354.scaffold("@holistik proyek");
  ok(sheet.ok&&sheet.text.contains("0/9")&&sheet.text.contains("tanpa model"),"free prose not evidence");
  sheet=Penalaran354.scaffold("@holistik\nTUJUAN: proyek\nDATA: contoh");
  ok(sheet.ok&&sheet.text.contains("2/9")&&sheet.text.contains("contoh [dari pengguna]"),"explicit data only");
  ok(!Penalaran354.scaffold("@evaluasi\nBUKTI: a\nBUKTI: b").ok,"duplicate field withheld");
  ok(Penalaran354.scaffold("@evaluasi tujuan").text.contains("0/8"),"eval schema");
  ok(Penalaran354.scaffold("@analisis tujuan").text.contains("0/7"),"analysis schema");
  ok(!Penalaran354.scaffold("@holistik").ok,"missing goal withheld");
  // Independent oracle for random integer linear progressions.
  Random rnd=new Random(355);for(int j=0;j<200;j++){
   int start=rnd.nextInt(100000)-50000,d=rnd.nextInt(100)-50,len=4+rnd.nextInt(125);
   BigDecimal[] x=new BigDecimal[len];for(int i=0;i<len;i++)x[i]=BigDecimal.valueOf(start+(long)i*d);
   ok(Pola355.slope(x).compareTo(BigDecimal.valueOf(d))==0,"linear slope oracle");
  }
  System.out.println("POLA & HOLISTIK 355: "+n+"/"+n+" PASS");
 }
}
