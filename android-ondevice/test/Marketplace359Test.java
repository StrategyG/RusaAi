package id.rusaai.ondevice;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Random;

public final class Marketplace359Test {
    private static int n;
    private static void ok(boolean b,String label){if(!b)throw new AssertionError(label);n++;System.out.println("PASS "+label);}
    private static void reject(String s,String label){try{Marketplace359.plan(s);throw new AssertionError(label);}catch(IllegalArgumentException e){ok(!e.getMessage().contains("qa.invalid@"),label);}}
    private static String row(String sku,long price,long cost,long discount,long fee,long tax,long shipping,int units,int stock,int photos,int title,int detail){
        return sku+","+price+","+cost+","+discount+","+fee+","+tax+","+shipping+","+units+","+stock+","+photos+","+title+","+detail;
    }
    private static long oracle(long value,int bp){return BigDecimal.valueOf(value).multiply(BigDecimal.valueOf(bp)).divide(BigDecimal.valueOf(10000),0,RoundingMode.HALF_UP).longValueExact();}
    public static void main(String[] args){
        Marketplace359.Plan p=Marketplace359.plan(Marketplace359.SAMPLE);
        ok(p.rows.size()==4&&p.candidates==1&&p.blocked==2&&p.complete==1&&p.units==80,"four-row count, candidate gate and units");
        Marketplace359.Row r=p.rows.get(0);
        ok(r.sku.equals("SKU-001")&&r.net==90000&&r.diskon==10000&&r.fee==4500&&r.pajak==1800&&r.kontribusi==30700,"known independent contribution");
        ok(r.margin().equals("34.11%"),"known margin");
        ok(p.local.contains("bukan prediksi")&&p.local.contains("bukan ketentuan pajak")&&p.local.contains("di bawah target pilot"),"honest scope");
        ok(p.brief.contains("SKU-001")&&!p.brief.contains("SKU-002")&&!p.brief.contains("SKU-003")&&!p.brief.contains("SKU-004"),"only eligible incomplete assets exported");
        ok(!p.brief.contains("30700")&&!p.brief.contains("90000")&&!p.brief.contains("Rp")&&!p.brief.contains("unit 30"),"no commercial metrics in external brief");
        ok(!OutboundGuard359.commonPii(p.brief),"allowlisted brief passes supplementary PII gate");
        ok(p.canExport(),"candidate can export");
        reject(null,"null");reject("","empty");reject(Marketplace359.HEADER,"header only");
        reject(Marketplace359.SAMPLE.replace("sku,harga","nama_pembeli,sku,harga"),"unknown PII column");
        reject(Marketplace359.SAMPLE.replace("SKU-001","qa.invalid@example.invalid"),"raw email rejected without echo");
        reject(Marketplace359.SAMPLE.replace("SKU-001","=SUM(A1)"),"formula injection");
        reject(Marketplace359.SAMPLE.replace("SKU-002","SKU-001"),"duplicate ID");
        reject(Marketplace359.SAMPLE.replace("100000,50000","-1,50000"),"negative price");
        reject(Marketplace359.SAMPLE.replace("100000,50000","0,50000"),"zero price");
        reject(Marketplace359.SAMPLE.replace("100000,50000","1e5,50000"),"scientific ambiguity");
        reject(Marketplace359.SAMPLE.replace("1000,500,200","10001,500,200"),"rate over 100%");
        reject(Marketplace359.SAMPLE.replace(",12,1,0,1",",12,1,2,1"),"flag not boolean integer");
        reject(Marketplace359.SAMPLE+"\n\n","blank extra line");
        ok(Marketplace359.plan(Marketplace359.SAMPLE.replace("\n","\r\n")+"\r\n").local.equals(p.local),"CRLF and single trailing newline");
        String zero=Marketplace359.HEADER+"\n"+row("SKU-123",100,50,10000,0,0,0,1,1,0,0,0);
        Marketplace359.Plan q=Marketplace359.plan(zero);
        ok(!q.canExport()&&q.rows.get(0).margin().equals("tidak terdefinisi"),"zero net withheld");
        String a=Marketplace359.HEADER+"\n"+row("SKU-202",200,100,0,0,0,0,3,1,0,0,0)+"\n"+row("SKU-101",200,100,0,0,0,0,3,1,0,0,0);
        ok(Marketplace359.plan(a).rows.get(0).sku.equals("SKU-101"),"stable tie break");
        StringBuilder many=new StringBuilder(Marketplace359.HEADER);
        for(int i=1;i<=50;i++)many.append("\n").append(row(String.format(java.util.Locale.ROOT,"SKU-%03d",i),100,20,0,0,0,0,i,2,0,0,0));
        q=Marketplace359.plan(many.toString());
        ok(q.rows.size()==50&&q.brief.contains("SKU-050")&&!q.brief.contains("SKU-040"),"max 50 rows, top ten brief");
        reject(many+"\n"+row("SKU-051",100,20,0,0,0,0,1,2,0,0,0),"row limit");
        StringBuilder longInput=new StringBuilder();for(int i=0;i<16001;i++)longInput.append('a');
        reject(longInput.toString(),"character limit");
        ok(OutboundGuard359.commonPii("qa.invalid@example.invalid"),"email detection");
        ok(OutboundGuard359.commonPii("qa.invalid"+"\\u0040"+"example.invalid"),"JSON unicode email detection");
        ok(OutboundGuard359.commonPii("qa.invalid＠example.invalid"),"full-width email detection");
        ok(OutboundGuard359.commonPii("buyer_name: synthetic"),"labeled buyer identity");
        ok(OutboundGuard359.commonPii("nomor hp = synthetic"),"labeled phone field");
        ok(OutboundGuard359.commonPii("+62"+" 812 3456 7890"),"formatted synthetic mobile");
        ok(OutboundGuard359.commonPii("08"+"12-3456-7890"),"local synthetic mobile");
        ok(!OutboundGuard359.commonPii("Harga Rp1000000; @proyek; https://example.invalid/a2a"),"normal calculation/URL not blocked");
        ok(OutboundGuard359.commonPii(null),"null fail closed");
        Random random=new Random(3592026);
        for(int i=0;i<10000;i++){
            long price=random.nextInt(1_000_000)+1,cost=random.nextInt(1_000_000),ship=random.nextInt(100000);
            int dbp=random.nextInt(10001),fbp=random.nextInt(10001),tbp=random.nextInt(10001);
            long net=price-oracle(price,dbp),fee=oracle(net,fbp),tax=oracle(net,tbp);
            q=Marketplace359.plan(Marketplace359.HEADER+"\n"+row("SKU-001",price,cost,dbp,fbp,tbp,ship,1,1,1,0,0));
            Marketplace359.Row x=q.rows.get(0);
            if(x.net!=net||x.fee!=fee||x.pajak!=tax||x.kontribusi!=net-cost-fee-tax-ship||x.blocked()!=(net<=0||x.kontribusi<=0))throw new AssertionError("independent case "+i);
        }
        ok(true,"10,000 independent integer/BigDecimal oracle cases");
        System.out.println("MARKETPLACE359 "+n+"/"+n+" PASS; 10000/10000 arithmetic cases");
    }
}
