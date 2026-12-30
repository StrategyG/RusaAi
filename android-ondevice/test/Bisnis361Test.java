package id.rusaai.ondevice;
import java.util.*;
import java.math.BigInteger;
import java.net.URI;

public final class Bisnis361Test {
    static int count=0;
    static void ok(boolean b,String label){ if(!b)throw new AssertionError(label);count++; }
    interface Call{void run() throws Exception;}
    static void block(Call r,String label){try{r.run();}catch(Exception e){count++;return;}throw new AssertionError(label);}
    static String[] set(int pos,String v){String[] a=Bisnis361.NOW.clone();a[pos]=v;return a;}
    public static void main(String[] args)throws Exception{
        String[] n=Bisnis361.NOW,p=Bisnis361.BEFORE;
        Bisnis361.Report r=Bisnis361.analyze(n,p,"15000000");
        ok(r.priority.contains("−Rp400.000"),"paid loss");
        ok(r.bi.contains("Rp2.200.000")&&r.bi.contains("18,33%"),"contribution");
        ok(r.bi.contains("−Rp800.000")&&r.bi.contains("20%")&&r.bi.contains("Omzet naik"),"growth trap");
        ok(r.marketing.contains("ROAS 2×")&&r.marketing.contains("impas 2,5×"),"ROAS");
        ok(r.sales.contains("30%")&&r.sales.contains("40%")&&r.sales.contains("4%"),"conversion");
        ok(r.sales.contains("tambahan 40 pesanan")&&r.sales.contains("Perlu 30 pesanan"),"counterfactual");
        ok(!r.show(1).contains("\n\nPenjualan")&&r.show(2).contains("ROAS 2")&&r.show(3).contains("Target omzet"),"modes");
        ok(Bisnis361.analyze(n,null,"12000000").sales.contains("tercapai"),"at goal");
        ok(Bisnis361.analyze(n,null,"12000001").sales.contains("Perlu 1 pesanan"),"ceil");
        ok(Bisnis361.analyze(n,null,"").bi.contains("Belum ada pembanding"),"no invented trend");
        String[] partial={"100","60","20","","","","",""};
        ok(Bisnis361.analyze(partial,null,"").marketing.contains("belum terukur"),"no attribution");
        ok(Bisnis361.analyze(partial,null,"200").sales.contains("belum terukur"),"no funnel");
        String[] zero={"0","0","0","","","0","0","0"};
        ok(!Bisnis361.analyze(zero,zero,"").show(0).contains("NaN"),"no division by zero");
        ok(Bisnis361.analyze(n,zero,"").bi.contains("basis nol"),"zero base");
        ok(Bisnis361.analyze(set(2,"0"),null,"").marketing.contains("tidak dihitung"),"zero ad spend");
        ok(Bisnis361.analyze(set(4,"4000000"),null,"").marketing.contains("tidak positif"),"negative margin");
        ok(Bisnis361.analyze(set(2,"1000000"),p,"").marketing.contains("Uji satu materi"),"positive attribution");
        ok(Bisnis361.analyze(set(1,"12000000"),p,"").priority.contains("HPP"),"loss first");
        String[] max={"1","0","0","","","99999999","99999999","99999999"};
        ok(Bisnis361.analyze(max,null,"999999999999").sales.contains("99999998999800000002"),"no overflow");
        for(String bad:new String[]{"-1","1.0","10,000","  ","300e3","0000000000000","99a","12000000\n3500","1000000000000","test@example.org"})
            block(()->Bisnis361.analyze(set(0,bad),p,""),"invalid field");
        for(String[] a:new String[][]{set(5,"300"),set(7,"401"),set(4,""),set(6,""),set(4,"7800001"),set(3,"12000001"),set(7,"0"),set(5,"100000000"),new String[5]})
            block(()->Bisnis361.analyze(a,null,""),"inconsistent");
        block(()->Bisnis361.analyze(n,set(1,""),""),"incomplete previous");
        block(()->Bisnis361.analyze(n,p,"0"),"zero target");
        ok(Bisnis361.mode("@bi ")==1&&Bisnis361.mode("@BISNIS")==0&&Bisnis361.mode("@marketing")==2&&Bisnis361.mode("@sales")==3,"command");
        ok(Bisnis361.mode("@bicara")==-1&&Bisnis361.mode("@salesman")==-1,"not a command");
        for(String k:new String[]{"@bi","@bisnis","@pemasaran","@marketing","@sales","@penjualan","@platform","@registrasi","@kanal","＠ｂｉ"}){
            ok(Privasi360.privateComposer(k+" data"),"protected command");
        }
        Random rng=new Random(361);
        for(int i=0;i<10000;i++){
            long revenue=1+rng.nextInt(100000000),orders=1+rng.nextInt(100000),gap=1+rng.nextInt(90000000);
            String s=Long.toString(orders);
            String[] f={Long.toString(revenue),"0","0","","",s,s,s};
            BigInteger x=BigInteger.valueOf(gap).multiply(BigInteger.valueOf(orders)),d=BigInteger.valueOf(revenue);
            BigInteger[] qr=x.divideAndRemainder(d);
            String expected=qr[0].add(BigInteger.valueOf(qr[1].signum())).toString();
            if(!Bisnis361.analyze(f,null,Long.toString(revenue+gap)).sales.contains("Perlu "+expected+" pesanan"))throw new AssertionError("goal "+i);
        }
        System.out.println("BUSINESS 361: "+count+"/"+count+" PASS; 10000/10000 target cases");
        count=0;
        int[] groups=new int[6];Set<String> ids=new HashSet<>();
        for(Kanal361.Channel ch:Kanal361.ALL){
            URI uri=URI.create(ch.url);groups[ch.group]++;
            ok(ids.add(ch.id)&&uri.getScheme().equals("https")&&uri.getUserInfo()==null&&uri.getHost()!=null&&!ch.help.isEmpty(),"fixed official destination");
        }
        ok(Arrays.equals(groups,new int[]{10,8,5,7,5,4}),"39 grouped");
        ok(Kanal361.command("@registrasi")&&Kanal361.command("@platform")&&!Kanal361.command("@platformx"),"registration commands");
        ok(Logic.kunciSensitif330(Profil361.KEY)&&Logic.kunciSensitif330("kanal361_ig"),"protected keys");
        ok(!Arrays.asList(Logic.EXPORT_KEYS).contains(Profil361.KEY),"not a data export");
        Kanal361.Channel g=Kanal361.ALL[1];
        String link=Kanal361.destination(g,5);
        ok(link.equals("https://ads.google.com/"),"exact fixed URL");
        ok(!Kanal361.plan(1).draft&&!Kanal361.plan(4).draft&&Kanal361.plan(5).draft,"avoid duplicate registration");
        for(int status:new int[]{-1,2,3,6,99})
            ok(!Kanal361.plan(status).draft&&Kanal361.destination(g,status).isEmpty(),"admin, pending or invalid stop");
        Kanal361.Channel external=new Kanal361.Channel(0,"test","test","example.invalid/","not allowed");
        ok(Kanal361.destination(external,5).isEmpty(),"unlisted channel blocked");
        Kanal361.Consent consent=new Kanal361.Consent(g,5,10,2);
        ok(consent.consume(g,5,link,11,2,true)&&!consent.consume(g,5,link,12,2,true),"one tap only");
        ok(!new Kanal361.Consent(g,5,10,2).consume(g,5,link+"?email=x",11,2,true),"query injection blocked");
        ok(!new Kanal361.Consent(g,5,10,2).consume(g,3,link,11,2,true),"status changed");
        ok(!new Kanal361.Consent(g,5,10,2).consume(g,5,link,120010,2,true),"expired");
        ok(!new Kanal361.Consent(g,5,10,2).consume(g,5,link,9,2,true),"clock");
        ok(!new Kanal361.Consent(g,5,10,2).consume(g,5,link,11,3,true),"epoch changed");
        ok(!new Kanal361.Consent(g,5,10,2).consume(g,5,link,11,2,false),"lock or pause");
        ok(!new Kanal361.Consent(g,5,10,2).consume(Kanal361.ALL[0],5,link,11,2,true),"different platform");
        byte[] key=new java.security.SecureRandom().generateSeed(32);
        String a="Toko Uji", b="store@example.org", c="https://example.org";
        String sealed=Profil361.seal(key,a,b,c);
        ok(!sealed.contains(a)&&!sealed.contains(b)&&Logic.terenkripsi330(sealed),"no plaintext");
        ok(!sealed.equals(Profil361.seal(key,a,b,c)),"fresh ciphertext");
        ok(Arrays.equals(new String[]{a,b,c},Profil361.open(key,sealed)),"recover");
        ok(Profil361.open(key,Profil361.seal(key,a,b,""))[2].isEmpty(),"optional site");
        block(()->Profil361.open(null,sealed),"locked");
        block(()->Profil361.open(new java.security.SecureRandom().generateSeed(32),sealed),"foreign key");
        block(()->Profil361.open(key,a),"plaintext");
        block(()->Profil361.open(key,Logic.enkripsi330(key,"other",Profil361.encode(a,b,c))),"wrong field");
        block(()->Profil361.seal(null,a,b,c),"cannot save unlocked");
        for(String bad:new String[]{"http://example.org","https://user@example.org","https://example.org/?token=a","javascript:alert(1)","file:///a","https://127.0.0.1"})
            block(()->Profil361.encode(a,b,bad),"not plain business HTTPS domain");
        block(()->Profil361.encode(a,"admin",c),"not email");
        block(()->Profil361.encode("OTP 123456",b,c),"not a name");
        block(()->Profil361.encode("A\nB",b,c),"line break");
        System.out.println("REGISTRATION 361: "+count+"/"+count+" PASS (synthetic, no signup)");
        System.out.println(r.show(0));
    }
}
