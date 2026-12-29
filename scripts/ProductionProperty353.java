package id.rusaai.ondevice;
import java.util.Random;
import java.util.concurrent.*;
import java.util.concurrent.atomic.AtomicInteger;

/** Independent integer oracle; not a model, actual data or financial advice. */
public final class ProductionProperty353 {
    private static void check(boolean ok,String label){if(!ok)throw new AssertionError(label);}
    private static long halfUp(long v,long d){return (v+d/2)/d;}
    private static String pct(int bp){return (bp/100)+"."+String.format(java.util.Locale.ROOT,"%02d",bp%100);}
    public static void main(String[] args)throws Exception{
        Random r=new Random(3532026);
        int cases=10000;
        for(int i=0;i<cases;i++){
            long a=r.nextInt(1_000_000),b=r.nextInt(10000),c=r.nextInt(10000);
            Deterministik353.Result actual=Deterministik353.route("@hitung "+a+"+"+b+"*"+c);
            check(actual.ok&&actual.text.equals("Hasil kode deterministik: "+(a+b*c)),"arithmetic "+i);
        }
        System.out.println("PROPERTY ARITHMETIC "+cases+"/"+cases+" PASS");
        for(int i=0;i<cases;i++){
            long cost=r.nextInt(1_000_000),price=r.nextInt(1_000_000)+1,qty=r.nextInt(1000)+1;
            int dbp=r.nextInt(10001),tbp=r.nextInt(10001);
            long gross=price*qty,disc=halfUp(gross*dbp,10000),net=gross-disc,tax=halfUp(net*tbp,10000),profit=net-cost*qty;
            String q="@margin modal="+cost+" harga="+price+" qty="+qty+" diskon="+pct(dbp)+" pajak="+pct(tbp);
            Deterministik353.Result actual=Deterministik353.route(q);
            check(actual.ok,"valid margin input "+i);
            check(actual.text.contains("Bruto: Rp "+gross+"\n"),"gross "+i);
            check(actual.text.contains("Diskon: Rp "+disc+"\n"),"discount "+i);
            check(actual.text.contains("Pendapatan bersih sebelum pajak: Rp "+net+"\n"),"net "+i);
            check(actual.text.contains("Pajak tambahan: Rp "+tax+"\n"),"tax "+i);
            check(actual.text.contains("Total tagihan: Rp "+(net+tax)+"\n"),"invoice "+i);
            check(actual.text.contains("Laba/rugi kotor: Rp "+profit+"\n"),"profit "+i);
            if(net==0)check(actual.text.contains("Margin: tidak terdefinisi"),"zero denominator "+i);
            else{
                long rate=halfUp(Math.abs(profit)*10000,net);
                String expected=(profit<0&&rate!=0?"-":"")+(rate/100)+(rate%100==0?"":(rate%10==0?"."+(rate%100/10):String.format(java.util.Locale.ROOT,".%02d",rate%100)));
                check(actual.text.contains("Margin: "+expected+"%\n"),"margin "+i);
            }
        }
        System.out.println("PROPERTY MARGIN "+cases+"/"+cases+" PASS");
        ExecutorService pool=Executors.newFixedThreadPool(16);
        try{
            for(int i=0;i<100;i++){
                Izin353 approval=new Izin353("https://example.invalid/a2a","POST","synthetic",100,1);
                check(approval.approve(101,1),"approve");
                CountDownLatch go=new CountDownLatch(1);AtomicInteger hits=new AtomicInteger();
                Future<?>[] futures=new Future<?>[16];
                for(int j=0;j<16;j++)futures[j]=pool.submit(()->{try{go.await();if(approval.consume("https://example.invalid/a2a","POST","synthetic",102,1))hits.incrementAndGet();}catch(InterruptedException e){Thread.currentThread().interrupt();}});
                go.countDown();for(Future<?> f:futures)f.get(5,TimeUnit.SECONDS);
                check(hits.get()==1,"approval replay race "+i);
            }
            System.out.println("PROPERTY APPROVAL RACE 100/100 PASS (1600 attempts, exactly 1 permission per round)");
        }finally{pool.shutdownNow();}
    }
}
