package id.rusaai.ondevice;
import java.util.*;
import java.security.SecureRandom;
import static id.rusaai.ondevice.AkunToko.*;
public final class AkunTokoTest {
    static int n;
    interface Job{void call() throws Exception;}
    static void ok(boolean x){if(!x)throw new AssertionError("case "+(n+1));n++;}
    static void no(Job j){try{j.call();throw new AssertionError("accepted "+(n+1));}catch(Exception expected){n++;}}
    static long T=1_800_000_000_000L;
    static List<Holder> team=Arrays.asList(new Holder("Admin Rani",1),new Holder("Iwan",4));
    static Store store(String name){return new Store(fresh(),name,"","",Collections.emptyList());}
    static Account acct(String alias,int status){return Account.save(null,"shop_aff",alias,status,7,team,true,T);}
    public static void main(String[] a)throws Exception{
        for(String s:new String[]{"@akun"," @TOKO","@akses","＠ａｋｕｎ","@akun: demo","@akun\nkata","@a\u200Bkun rahasia"}){
            ok(command(s));ok(Privasi360.privateComposer(s));
        }
        for(String s:new String[]{"@akunku","@tokopedia","@access","halo","",null})ok(!command(s));
        ok(Logic.kunciSensitif330(KEY));ok(Kanal361.ALL.length==39);
        Store p=store("Toko Merah"),q=store("Toko Biru");
        Account a1=acct("Affiliate",3),a2=acct("Affiliate",2),other=acct("Etalase",1);
        AkunToko blank=new AkunToko().replace(null,p).replace(null,q);
        Store m=p.replace(null,a1).replace(null,other),b=q.replace(null,a2);
        AkunToko book=blank.replace(p,m).replace(q,b);
        ok(book.get(p.key).account(a1.key).status==3);
        ok(book.get(q.key).account(a2.key).status==2);
        ok(book.get(p.key).accounts.size()==2);
        ok(book.get(p.key).account(a1.key).action(T).contains("Jangan ajukan ulang"));
        ok(book.get(q.key).account(a2.key).action(T).contains("admin"));
        no(()->m.account(a2.key));no(()->b.replace(a1,null));
        no(()->book.replace(m,m.replace(null,a2)));
        no(()->book.replace(q,null));no(()->book.replace(null,store("toko  merah")));
        no(()->m.replace(null,acct("AFFILIATE",1)));
        no(()->m.accounts.clear());no(()->a1.holders.clear());
        no(()->book.stores.clear());
        ok(book.due(T+7*DAY-1)==0);ok(book.due(T+7*DAY)==3);
        ok(book.due(T-1)==3);ok(a1.clockProblem(T-1));ok(a1.reason(T-1).contains("waktu"));
        Account edited=Account.save(a1,"shop_aff","Affiliate",4,7,team,false,T+1);
        ok(edited.checked==0&&edited.due(T+1));
        Account unverified=Account.save(a1,"shop_aff","Affiliate",3,30,Collections.emptyList(),false,T+1);
        ok(unverified.checked==0);ok(a1.checked==T);
        ok(Account.save(a1,"shop_aff","Baru",3,30,team,false,T+1).checked==0);
        ok(Account.save(a1,"shop_aff","Affiliate",3,14,team,false,T+1).checked==T);
        ok(Account.save(edited,"shop_aff","Affiliate",4,30,team,true,T+2).deadline()==T+2+30*DAY);
        ok(m.replace(a1,edited).order(T+3).get(0).key.equals(a1.key));
        ok(book.replace(m,null).get(q.key).accounts.size()==1);
        ok(book.replace(m,m.replace(a1,null)).get(q.key).account(a2.key).status==2);
        no(()->Account.save(a1,"meta_ads","Label",1,7,team,true,T));
        no(()->Account.save(null,"bad","Label",1,7,team,true,T));
        no(()->Account.save(null,"ig","Label",1,2,team,true,T));
        no(()->Account.save(null,"ig","Label",0,3,team,true,T));
        no(()->Account.save(null,"ig","Label",1,3,team,true,0));
        no(()->acct("Contoh",5));no(()->acct("Contoh",6));no(()->acct("Contoh",-1));
        no(()->new Holder("Budi",-1));no(()->new Holder("Budi",ROLES.length));
        no(()->Account.save(null,"ig","Label",1,3,Arrays.asList(new Holder("Rani",0),new Holder("RANI",1)),false,T));
        no(()->Account.save(null,"ig","Label",1,3,Collections.nCopies(6,new Holder("Rani",0)),false,T));
        for(String v:new String[]{"","123456","sandi rahasia","OTP 123","token abc","NIK 123456789","Contoh\nNama","nomor 123 456","abc@example.org","https://contoh.id","ABC\u202EDEF"}){
            no(()->store(v));no(()->new Holder(v,0));no(()->acct(v,1));
        }
        no(()->p.profile("Toko","bukan-email",""));no(()->p.profile("Toko","","https://contoh.id/data"));
        no(()->p.profile("Toko","","http://contoh.id"));
        ok(p.profile("Toko","halo@example.org","https://example.org").email.equals("halo@example.org"));
        byte[] k=new byte[32],wrong=new byte[32];new SecureRandom().nextBytes(k);new SecureRandom().nextBytes(wrong);
        String encrypted=prepare(k,null,null,book);
        ok(encrypted.startsWith("v330:"));ok(!encrypted.contains("Affiliate")&&!encrypted.contains("Rani")&&!encrypted.contains("Toko"));
        ok(!encrypted.equals(book.seal(k)));
        AkunToko again=open(k,encrypted);
        ok(again.stores.size()==2&&again.get(q.key).account(a2.key).holders.size()==2);
        ok(again.get(p.key).account(a1.key).checked==T);ok(again.get(p.key).account(a1.key).holders.equals(team));
        no(()->prepare(k,null,encrypted,book));no(()->prepare(k,encrypted,null,book));
        no(()->open(null,encrypted));no(()->open(wrong,encrypted));no(()->book.seal(null));no(()->book.seal(new byte[10]));
        no(()->open(k,"plaintext"));no(()->open(k,encrypted.substring(0,encrypted.length()-8)));
        no(()->open(k,Logic.enkripsi330(k,KEY,"QUJDRA==")));
        no(()->open(k,Logic.enkripsi330(k,"wrong",Logic.dekripsi330(k,KEY,encrypted))));
        no(()->prepare(k,"rusak","rusak",blank));
        AkunToko many=new AkunToko();
        for(int i=0;i<MAX_STORES;i++)many=many.replace(null,store("Label "+i));
        final AkunToko max=many;
        no(()->max.replace(null,store("Berlebih")));ok(open(k,max.seal(k)).stores.size()==12);
        Store full=store("Toko A");
        for(int i=0;i<MAX_ACCOUNTS;i++)full=full.replace(null,acct("Akun "+i,1));
        final Store limit=full;no(()->limit.replace(null,acct("Akun tambahan",1)));
        ok(limit.accounts.size()==48);
        Random rng=new Random(3616);
        int cases=0;
        for(Kanal361.Channel c:Kanal361.ALL)for(int state=0;state<6;state++)for(int interval:DAYS){
            int age=rng.nextInt(1000);
            Account x=Account.save(null,c.id,"Tes",state,interval,state==5?Collections.emptyList():team,state!=0,T);
            if(x.due(T+age*DAY)!=(state==0||age>=interval))throw new AssertionError("clock");
            if(!x.action(T).contains(Kanal361.plan(state).instruction))throw new AssertionError("plan");
            cases++;
        }
        System.out.println("AKUN TOKO: "+n+"/"+n+" PASS; "+cases+"/"+cases+" platform/status/interval PASS");
    }
}
