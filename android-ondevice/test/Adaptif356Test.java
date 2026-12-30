package id.rusaai.ondevice;

public final class Adaptif356Test {
    static int n;
    static void check(boolean yes,String label){ if(!yes)throw new AssertionError(label); n++; }
    static void reject(Runnable r){try{r.run();throw new AssertionError("accepted broken state");}catch(IllegalArgumentException expected){n++;}}
    static Adaptif356.Decision d(Adaptif356.State s,boolean b,String q,String l,String p){return Adaptif356.decide(s,b,q,l,p);}
    public static void main(String[] args){
        Adaptif356.State off=Adaptif356.parse("");
        Adaptif356.State on=Adaptif356.reset(true);
        check(!off.enabled,"default off");
        check(!d(off,true,"analisis proyek","sedang","mendalam").active,"disabled");
        check(!d(on,false,"analisis proyek","sedang","mendalam").active,"private");
        check(!Adaptif356.boleh(true,false,"kerja","manual",false),"temporary");
        check(!Adaptif356.boleh(false,true,"kerja","manual",false),"locked");
        check(!Adaptif356.boleh(false,false,"rahasia","manual",false),"secret");
        check(!Adaptif356.boleh(false,false,"kerja","mati",false),"memory off");
        check(!Adaptif356.boleh(false,false,"kerja","manual",true),"next temporary");
        check(Adaptif356.boleh(false,false,"kerja","manual",false),"allowed");
        String[] q={"halo","jelaskan gravitasi","buat laporan harian","analisis proyek","buat cerita rusa","debug program"};
        for(int i=0;i<q.length;i++)check(d(on,true,q[i],"sedang","mendalam").category==i,"category "+i);
        check(d(on,true,"tidak jelas","sedang","ringan").length.equals("sedang"),"unknown base");
        check(d(on,true,"jelaskan kode","sedang","mendalam").category==0,"ambiguous abstain");
        check(!d(on,true,"@hitung 2+2","sedang","mendalam").active,"commands untouched");
        check(!d(on,true,"hitung margin toko","sedang","mendalam").active,"critical untouched");
        check(d(on,true,"jawab singkat soal pohon","rinci","mendalam").power.equals("ringan"),"explicit short");
        check(d(on,true,"jawab rinci soal pohon","singkat","mendalam").length.equals("rinci"),"explicit detail");
        check(d(on,true,"analisis proyek","sedang","ringan").length.equals("singkat"),"device bound");
        check(d(on,true,"analisis proyek","sedang","seimbang").length.equals("sedang"),"medium cap");
        check(d(on,true,"analisis proyek","sedang","mendalam").offerColab,"suggestion only");
        check(!d(on,true,"buat cerita rusa","sedang","mendalam").offerColab,"no unnecessary offer");
        Adaptif356.State a=on.feedback(3,-1);
        check(d(a,true,q[3],"sedang","mendalam").length.equals("rinci"),"single vote no change");
        a=a.feedback(3,-1);
        check(d(a,true,q[3],"sedang","mendalam").length.equals("sedang"),"two votes");
        check(d(a,true,q[1],"sedang","mendalam").length.equals("rinci"),"category independence");
        check(a.feedback(3,0).score(3)==-1,"neutral weakens");
        check(a.feedback(3,1).score(3)==-1,"opposite weakens");
        check(Adaptif356.parse(a.encode()).score(3)==-2,"reload");
        check(on.score(3)==0,"immutable");
        for(int i=0;i<20;i++)a=a.feedback(3,-1);
        check(a.score(3)==-3,"bounded");
        check(Adaptif356.reset(false).score(3)==0,"reset deletes");
        for(String broken:new String[]{"2|1|0|0|0|0|0|0","1|1|0|0|0|0|0|4","1|1|1|0|0|0|0|0","1|0|0|0|0|0|0|1","1|1|0|0|0|0|0|0|0","text"} )
            reject(()->Adaptif356.parse(broken));
        reject(()->off.feedback(1,1));reject(()->on.feedback(0,1));reject(()->on.feedback(1,2));
        String[] l={"singkat","sedang","rinci"},p={"ringan","seimbang","mendalam"};
        for(String query:q)for(String len:l)for(int i=0;i<p.length;i++){
            Adaptif356.Decision x=d(on,true,query,len,p[i]);
            check(java.util.Arrays.asList(p).indexOf(x.power)<=i,"never raise power");
            check(x.label().equals(d(on,true,query,len,p[i]).label()),"stable");
        }
        check(!a.encode().contains("proyek"),"no content");
        System.out.println("ADAPTIF 356 "+n+"/"+n+" PASS");
    }
}
