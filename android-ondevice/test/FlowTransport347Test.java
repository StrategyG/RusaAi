package id.rusaai.ondevice;
import com.sun.net.httpserver.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.io.*;
import java.util.concurrent.atomic.*;

public final class FlowTransport347Test {
    static int n;
    interface Throwing{void run()throws Exception;}
    static void ok(boolean yes){if(!yes)throw new AssertionError("Flow QC "+(n+1));n++;}
    static void bad(Throwing f){try{f.run();throw new AssertionError("Invalid accepted "+(n+1));}catch(IllegalArgumentException|IOException e){n++;}catch(Exception e){throw new AssertionError(e);}}
    static void answer(HttpExchange x,int code,String text)throws IOException{
        byte[] b=text.getBytes(StandardCharsets.UTF_8);x.getResponseHeaders().set("Content-Type","application/json");
        x.sendResponseHeaders(code,b.length);try(OutputStream out=x.getResponseBody()){out.write(b);}
    }
    public static void main(String[] args)throws Exception{
        String t="test-token-only-347";
        ok(FlowTransport347.base("Example.COM/").equals("https://example.com"));
        ok(FlowTransport347.base("https://EXAMPLE.COM:443").equals("https://example.com"));
        ok(FlowTransport347.base("http://127.0.0.1:8080").equals("http://127.0.0.1:8080"));
        bad(()->FlowTransport347.base("http://example.com"));
        bad(()->FlowTransport347.base("https://user:password@example.com"));
        bad(()->FlowTransport347.base("https://example.com?x=y"));
        bad(()->FlowTransport347.base("https://example.com/#fragment"));
        bad(()->FlowTransport347.base("https://example.com/path"));
        bad(()->FlowTransport347.base("https://example.com:99999"));
        bad(()->FlowTransport347.base("file:///tmp"));
        bad(()->FlowTransport347.base("http://127.0.0.1.evil.com"));
        bad(()->FlowTransport347.token("abc\r\ndefgh"));
        ok(FlowTransport347.boundToken("https://a.example","https://a.example",t).equals(t));
        ok(FlowTransport347.boundToken("https://a.example","https://b.example",t).isEmpty());
        ok(FlowTransport347.boundToken("https://a.example","",t).isEmpty());
        ok(FlowTransport347.codeValid("123456",600));
        ok(FlowTransport347.pairingToken("",t).equals(t));
        bad(()->FlowTransport347.pairingToken("",""));
        ok(FlowTransport347.pairingToken("new-token-347",t).equals("new-token-347"));
        ok(FlowTransport347.messageFits("pesan"));
        ok(!FlowTransport347.messageFits(new String(new char[16001]).replace('\0','a')));
        ok(!FlowTransport347.codeValid("123456",601));
        ok(!FlowTransport347.codeValid("abc",600));
        ok(!FlowTransport347.ready(503,"online",t));
        ok(!FlowTransport347.ready(200,"online",""));
        ok(FlowTransport347.ready(200,"ONLINE",t));
        ok(FlowTransport347.maySend(true,false,false,false,false,1,1,true,t));
        ok(!FlowTransport347.maySend(false,false,false,false,false,1,1,true,t));
        ok(!FlowTransport347.maySend(true,true,false,false,false,1,1,true,t));
        ok(!FlowTransport347.maySend(true,false,true,false,false,1,1,true,t));
        ok(!FlowTransport347.maySend(true,false,false,true,false,1,1,true,t));
        ok(!FlowTransport347.maySend(true,false,false,false,false,1,2,true,t));
        ok(!FlowTransport347.maySend(true,false,false,false,false,1,1,false,t));
        ok(FlowTransport347.officialNotebook("https://colab.research.google.com/drive/test"));
        ok(!FlowTransport347.officialNotebook("https://colab.research.google.com.evil.example/drive/test"));
        ok(!FlowTransport347.officialNotebook("intent://colab"));
        String sent=Logic.payloadProyekFlow347("[{\"id\":1,\"nama\":\"Uji\",\"catatan\":\"Teks\",\"token\":\"jangan-ikut\",\"updated_at\":\"2026-12-29\"}]");
        ok(sent.contains("projects")&&sent.contains("Uji")&&!sent.contains("jangan-ikut"));
        String local="[{\"id\":1,\"nama\":\"Lokal privat\",\"catatan\":\"Rahasia\",\"updated_at\":\"2026-12-29\",\"privat\":true}]";
        String remote="[{\"id\":1,\"nama\":\"Timpa\",\"catatan\":\"Jahat\",\"updated_at\":\"2030-01-01\"},{\"id\":2,\"nama\":\"Baru\",\"catatan\":\"Data\",\"updated_at\":\"2026-12-30\",\"privat\":false,\"token\":\"asing\"}]";
        String merged=Logic.gabungProyekFlow347(local,remote);
        ok(merged.contains("Lokal privat")&&merged.contains("Rahasia")&&!merged.contains("Jahat"));
        ok(merged.contains("Baru")&&!merged.contains("asing")&&!merged.contains("\"privat\":false"));
        String v110=Logic.gabungProyekFlow347(local,"[{\"nama\":\"Dari server 1.10\",\"catatan\":\"Isi\"}]");
        ok(v110.contains("Dari server 1.10")&&v110.contains("Rahasia"));
        ok(Logic.gabungProyekFlow347(v110,"[{\"nama\":\"Dari server 1.10\",\"catatan\":\"Ulang\"}]").equals(v110));
        bad(()->Logic.gabungProyekFlow347(local,"{}"));
        bad(()->Logic.gabungProyekFlow347(local,"[{\"id\":1}]"));
        HttpServer srv=HttpServer.create(new InetSocketAddress("127.0.0.1",0),0);
        AtomicInteger chat=new AtomicInteger(),leak=new AtomicInteger();AtomicBoolean authSeen=new AtomicBoolean(),healthAnon=new AtomicBoolean();
        AtomicInteger responseMode=new AtomicInteger(0);
        srv.createContext("/health",x->{healthAnon.set(x.getRequestHeaders().getFirst("Authorization")==null);answer(x,200,"{\"ok\":true}");});
        srv.createContext("/api/flow/pair",x->{answer(x,200,"{\"pairing_code\":\"123456\",\"device_token\":\""+t+"\",\"berlaku_detik\":600}");});
        srv.createContext("/api/flow/status",x->{authSeen.set(("Bearer "+t).equals(x.getRequestHeaders().getFirst("Authorization")));answer(x,authSeen.get()?200:401,"{\"state\":\"online\"}");});
        srv.createContext("/api/flow/chat",x->{chat.incrementAndGet();while(x.getRequestBody().read()!=-1){};if(responseMode.get()==1){answer(x,503,"unavailable");}else if(responseMode.get()==2){x.getResponseHeaders().set("Location","/leak");x.sendResponseHeaders(307,-1);x.close();}else if(responseMode.get()==3){answer(x,200,new String(new char[FlowTransport347.MAX_BODY+1]).replace('\0','x'));}else answer(x,200,"{\"reply\":\"jawaban-fixture\"}");});
        srv.createContext("/leak",x->{leak.incrementAndGet();answer(x,200,"{}");});
        srv.start();
        String b="http://127.0.0.1:"+srv.getAddress().getPort();
        try{
            ok(FlowTransport347.request(b,"GET","/health",null,t,2000,()->true).status==200&&healthAnon.get());
            ok(FlowTransport347.request(b,"POST","/api/flow/pair","{}","",2000,()->true).body.contains("123456"));
            bad(()->FlowTransport347.request(b,"GET","/api/flow/status",null,"",2000,()->true));
            ok(FlowTransport347.request(b,"GET","/api/flow/status",null,t,2000,()->true).status==200&&authSeen.get());
            ok(FlowTransport347.request(b,"POST","/api/flow/chat","{}",t,2000,()->true).body.contains("jawaban-fixture")&&chat.get()==1);
            responseMode.set(1);
            ok(FlowTransport347.request(b,"POST","/api/flow/chat","{}",t,2000,()->true).status==503&&chat.get()==2);
            responseMode.set(2);
            bad(()->FlowTransport347.request(b,"POST","/api/flow/chat","{}",t,2000,()->true));
            ok(leak.get()==0&&chat.get()==3);
            responseMode.set(3);
            bad(()->FlowTransport347.request(b,"POST","/api/flow/chat","{}",t,2000,()->true));
            bad(()->FlowTransport347.request(b,"POST","/api/flow/chat","{}",t,2000,()->false));
            ok(chat.get()==4);
            bad(()->FlowTransport347.request(b,"POST","/leak","{}",t,2000,()->true));
            bad(()->FlowTransport347.request(b,"POST","/api/flow/chat",new String(new char[FlowTransport347.MAX_BODY+1]),t,2000,()->true));
        }finally{srv.stop(0);}
        System.out.println("FLOW TRANSPORT 347: "+n+"/"+n+" PASS (real local HTTP fixture)");
    }
}
