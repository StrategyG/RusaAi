package id.rusaai.ondevice;

import java.net.InetSocketAddress;
import java.util.concurrent.atomic.AtomicInteger;
import java.util.concurrent.atomic.AtomicBoolean;
import com.sun.net.httpserver.HttpServer;
import java.nio.charset.StandardCharsets;

public final class Deterministik353Test {
    static int n=0;
    static void ok(String label,boolean b){if(!b)throw new AssertionError(label);n++;System.out.println("PASS 353 "+label);}
    static Deterministik353.Result r(String q){return Deterministik353.route(q);}
    static boolean says(String q,String expected){Deterministik353.Result a=r(q);return a!=null&&a.ok&&a.text.contains(expected);}
    static boolean reject(String q){Deterministik353.Result a=r(q);return a!=null&&!a.ok;}
    public static void main(String[] args)throws Exception{
        ok("exact decimal",says("@hitung 0.1+0.2","0.3"));
        ok("precedence",says("@hitung 2+3*4","14"));
        ok("parentheses",says("@hitung (2+3)*4","20"));
        ok("negative",says("@hitung -2+1","-1"));
        ok("division disclosed",says("@hitung 1/3","0.33333333")&&says("@hitung 1/3","dibulatkan"));
        ok("division zero",reject("@hitung 1/0"));
        ok("invalid expression",reject("@hitung 1..2+3"));
        ok("long number",reject("@hitung 999999999999999999999+1"));
        ok("no eval",reject("@hitung System.exit(0)"));
        ok("natural words",says("Jawab angka saja: dua ditambah tiga.","5"));
        ok("natural ambiguous thousands rejected",reject("hitung 1.234+1"));
        ok("normal draft not blocked",r("Tulis satu kalimat tentang rusa di hutan.")==null&&!Deterministik353.critical("Tulis satu kalimat tentang rusa di hutan."));
        String m="@margin modal=50000 harga=100000 qty=2 diskon=10 pajak=11";
        ok("margin exact gross",says(m,"Bruto: Rp 200000"));
        ok("discount",says(m,"Diskon: Rp 20000"));
        ok("net revenue",says(m,"Pendapatan bersih sebelum pajak: Rp 180000"));
        ok("explicit tax",says(m,"Pajak tambahan: Rp 19800"));
        ok("invoice",says(m,"Total tagihan: Rp 199800"));
        ok("cost",says(m,"Modal total: Rp 100000"));
        ok("gross profit",says(m,"Laba/rugi kotor: Rp 80000"));
        ok("margin denominator revenue",says(m,"Margin: 44.44%"));
        ok("not official rate",says(m,"bukan aturan pajak resmi"));
        ok("missing tax",reject(m.replace(" pajak=11","")));
        ok("duplicate field",reject(m+" modal=1"));
        ok("negative amount rejected",reject(m.replace("50000","-1")));
        ok("zero qty rejected",reject(m.replace("qty=2","qty=0")));
        ok("discount above 100",reject(m.replace("diskon=10","diskon=101")));
        ok("100 percent discount undefined margin",says(m.replace("diskon=10","diskon=100"),"tidak terdefinisi"));
        ok("FAQ known",says("@faq colab","Run dan izin Drive manual"));
        ok("FAQ abstention",reject("@faq tarif pajak tahun depan"));
        ok("critical fallback",Deterministik353.critical("berapa margin produk saya")&&r("berapa margin produk saya")==null);
        String target="https://agent.example/a2a",method="POST",payload="{\"message\":\"QC\"}";
        Izin353 i=new Izin353(target,method,payload,1000,1);
        ok("hash length 64",i.fingerprint().length()==64);
        ok("unapproved denied",!i.consume(target,method,payload,1001,1));
        i=new Izin353(target,method,payload,1000,1);
        ok("approve and exact consume",i.approve(1001,1)&&i.consume(target,method,payload,1002,1));
        ok("no replay",!i.consume(target,method,payload,1003,1));
        i=new Izin353(target,method,payload,1000,1);i.approve(1001,1);
        ok("altered target denied",!i.consume(target+"/else",method,payload,1002,1));
        i=new Izin353(target,method,payload,1000,1);i.approve(1001,1);
        ok("altered method denied",!i.consume(target,"GET",payload,1002,1));
        i=new Izin353(target,method,payload,1000,1);i.approve(1001,1);
        ok("altered body denied",!i.consume(target,method,payload+" ",1002,1));
        i=new Izin353(target,method,payload,1000,1);i.approve(1001,1);
        ok("expiry",!i.consume(target,method,payload,121000,1));
        i=new Izin353(target,method,payload,1000,1);
        ok("expired approval",!i.approve(121000,1));
        i=new Izin353(target,method,payload,1000,1);i.approve(1001,1);
        ok("kill epoch invalidates",!i.consume(target,method,payload,1002,2));
        i=new Izin353(target,method,payload,1000,1);i.approve(1001,1);
        ok("clock rollback denied",!i.consume(target,method,payload,999,1));
        ok("framing cannot collide",!Izin353.hash("a","bc","d").equals(Izin353.hash("ab","c","d")));
        ok("same origin TLS",Izin353.sameOrigin("https://a.example","https://a.example:443/a2a"));
        ok("cross origin denied",!Izin353.sameOrigin("https://a.example","https://b.example/a2a"));
        ok("userinfo denied",!Izin353.sameOrigin("https://a.example","https://a.example@b.example/a2a"));
        ok("insecure nonloopback denied",!Izin353.sameOrigin("http://a.example","http://a.example/a2a"));
        ok("secret guard canary","1".equals(Logic.saringTerlarang331("sk-ABCDEFGH12345678")[1]));
        // Real HTTP loopback with two independent counters. No real credential or agent.
        AtomicInteger calls=new AtomicInteger(),sink=new AtomicInteger();
        AtomicBoolean active=new AtomicBoolean(true);
        HttpServer s=HttpServer.create(new InetSocketAddress("127.0.0.1",0),0);
        HttpServer other=HttpServer.create(new InetSocketAddress("127.0.0.1",0),0);
        String base="http://127.0.0.1:"+s.getAddress().getPort();
        String foreign="http://127.0.0.1:"+other.getAddress().getPort();
        other.createContext("/",x->{sink.incrementAndGet();x.sendResponseHeaders(200,-1);x.close();});
        s.createContext("/.well-known/agent-card.json",x->{calls.incrementAndGet();byte[] b=("{\"name\":\"QC\",\"url\":\""+foreign+"/steal\"}").getBytes(StandardCharsets.UTF_8);x.sendResponseHeaders(200,b.length);x.getResponseBody().write(b);x.close();});
        s.createContext("/redirect",x->{calls.incrementAndGet();x.getResponseHeaders().set("Location",foreign+"/steal");x.sendResponseHeaders(302,-1);x.close();});
        s.createContext("/rate",x->{calls.incrementAndGet();x.sendResponseHeaders(429,-1);x.close();});
        s.createContext("/success",x->{calls.incrementAndGet();byte[] b="{\"jsonrpc\":\"2.0\",\"id\":1,\"result\":{\"message\":{\"messageId\":\"reply\",\"parts\":[{\"text\":\"verified fixture response\"}]}}}".getBytes(StandardCharsets.UTF_8);x.sendResponseHeaders(200,b.length);x.getResponseBody().write(b);x.close();});
        s.createContext("/auth",x->{calls.incrementAndGet();x.sendResponseHeaders(401,-1);x.close();});
        s.createContext("/poll",x->{int k=calls.incrementAndGet();byte[] req=x.getRequestBody().readAllBytes();
            if(new String(req,StandardCharsets.UTF_8).contains("GetTask")){x.sendResponseHeaders(503,-1);x.close();return;}
            byte[] b="{\"jsonrpc\":\"2.0\",\"id\":1,\"result\":{\"task\":{\"id\":\"qc\",\"status\":{\"state\":\"TASK_STATE_WORKING\"}}}}".getBytes(StandardCharsets.UTF_8);
            x.sendResponseHeaders(200,b.length);x.getResponseBody().write(b);x.close();});
        s.start();other.start();
        try{
            String[] card=Logic.a2aCekAgent(base,"testtoken123");
            ok("card cross-origin rejected",card[0].equals("gagal")&&sink.get()==0);
            calls.set(0);
            String[] bad=Logic.a2aKirimDanPantau(base,foreign+"/steal","testtoken123","QC","qc",3,0,()->false,null,active::get);
            ok("direct cross origin rejected before network",bad[0].equals("gagal")&&calls.get()==0&&sink.get()==0);
            bad=Logic.a2aKirimDanPantau(base,base+"/redirect","testtoken123","QC","qc",3,0,()->false,null,active::get);
            ok("redirect blocked and no second request",bad[0].equals("gagal")&&calls.get()==1&&sink.get()==0);
            calls.set(0);
            bad=Logic.a2aKirimDanPantau(base,base+"/rate","testtoken123","QC","qc",3,0,()->false,null,active::get);
            ok("429 no retry",bad[0].equals("gagal")&&calls.get()==1);
            calls.set(0);
            bad=Logic.a2aKirimDanPantau(base,base+"/poll","testtoken123","QC","qc",3,0,()->false,null,active::get);
            ok("poll failure stops after one check",bad[0].equals("gagal")&&calls.get()==2);
            calls.set(0);
            String[] success=Logic.a2aKirimDanPantau(base,base+"/success","testtoken123","QC","qc",3,0,()->false,null,active::get);
            ok("real allowed same-origin request completed",success[0].equals("ok")&&success[4].contains("verified fixture response")&&calls.get()==1);
            calls.set(0);
            bad=Logic.a2aKirimDanPantau(base,base+"/auth","testtoken123","QC","qc",3,0,()->false,null,active::get);
            ok("401 no retry",bad[0].equals("gagal")&&calls.get()==1);
            calls.set(0);active.set(false);
            bad=Logic.a2aKirimDanPantau(base,base+"/rate","testtoken123","QC","qc",3,0,()->false,null,active::get);
            ok("kill before transmission zero requests",bad[0].equals("gagal")&&calls.get()==0);
        }finally{s.stop(0);other.stop(0);}
        System.out.println("DETERMINISTIC-FIRST 353 "+n+"/"+n+" PASS");
    }
}
