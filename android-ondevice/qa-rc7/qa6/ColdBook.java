package id.rusaai.ondevice;
import java.nio.file.*;
import java.util.*;
import static id.rusaai.ondevice.AkunToko.*;
/** Four independent processes against a disposable synthetic fixture. No live account. */
public class ColdBook {
 static Path tmp;
 static String read(String file)throws Exception{return Files.readString(tmp.resolve(file));}
 static void write(String file,String v)throws Exception{Files.writeString(tmp.resolve(file),v);}
 static void ok(boolean b){if(!b)throw new AssertionError("unexpected book contents");}
 static String demo(String stage){return "local-fixture-only-"+stage+"-101";}
 static void check(String dek)throws Exception{
  AkunToko b=AkunToko.open(Base64.getDecoder().decode(dek),read("book"));
  ok(b.stores.size()==2);
  for(int i=0;i<2;i++){
   Store s=b.stores.get(i);ok(s.name.equals("Store "+i));ok(s.accounts.size()==1);
   Account a=s.accounts.get(0);
   ok(a.alias.equals("Label")&&a.status==i+2&&a.days==7&&a.holders.size()==1&&a.holders.get(0).alias.equals("Team "+i)&&a.holders.get(0).role==i+1);
   ok((a.checked!=0)==(i==1));
  }
 }
 public static void main(String[] args)throws Exception{
  long t=1800000000123L;tmp=Paths.get(args[0]);
  switch(args[1]){
   case "create":{
    String[] z=Logic.buatAkun330("Owner Test","demotest",demo("initial"),t);
    ok(!z[0].contains(z[2])&&!z[0].contains(z[1])&&!z[0].contains(demo("initial")));
    write("meta",z[0]);write("synthetic-recovery",z[1]);
    AkunToko b=new AkunToko();
    for(int i=0;i<2;i++){
      Store s=new Store(fresh(),"Store "+i,"","",Collections.emptyList());
      Account a=Account.save(null,"shop_aff","Label",i+2,7,Collections.singletonList(new Holder("Team "+i,i+1)),i==1,t);
      b=b.replace(null,s).replace(s,s.replace(null,a));
    }
    write("book",b.seal(Base64.getDecoder().decode(z[2])));check(z[2]);
    System.out.println("PASS process 1: created and sealed two stores");break;
   }
   case "rotate":{
    String meta=read("meta");check(Logic.bukaSandi330(meta,demo("initial")));
    String next=Logic.gantiSandi330(meta,demo("initial"),demo("changed"));
    write("meta",next);System.out.println("PASS process 2: reopened and changed synthetic vault password");break;
   }
   case "restore":{
    String meta=read("meta");check(Logic.bukaSandi330(meta,demo("changed")));
    String[] r=Logic.bukaPemulihan330(meta,read("synthetic-recovery"));check(r[1]);
    String[] replacement=Logic.buatKodePemulihanBaru330(r[0],r[1]);
    write("meta",Logic.aturSandiBaru330(replacement[0],r[1],demo("restored")));
    System.out.println("PASS process 3: recovery on synthetic vault and new password");break;
   }
   case "verify":{
    String meta=read("meta");check(Logic.bukaSandi330(meta,demo("restored")));
    ok(!Logic.harusKunci330(true,false,t,t+299999,5));ok(Logic.harusKunci330(true,false,t,t+300000,5));
    System.out.println("PASS process 4: both records preserved, 5-minute lock boundary correct");break;
   }
   default:throw new AssertionError();
  }
 }
}
