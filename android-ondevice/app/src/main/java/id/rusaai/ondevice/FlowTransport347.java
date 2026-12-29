package id.rusaai.ondevice;

import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.util.Locale;
import java.util.function.BooleanSupplier;

/** Small fail-closed transport for the Android Flow API. No automatic POST retry. */
final class FlowTransport347 {
    static final int MAX_BODY=1024*1024;
    static final int MAX_MESSAGE=16000;
    static boolean messageFits(String text){
        return text!=null&&!text.trim().isEmpty()&&text.length()<=MAX_MESSAGE
            &&text.getBytes(StandardCharsets.UTF_8).length<=60*1024;
    }
    /** v1.10 issues a token only at initial enrollment, re-pair uses same bound credential. */
    static String pairingToken(String issued,String sameOrigin){
        return issued==null||issued.isEmpty()?token(sameOrigin):token(issued);
    }
    private FlowTransport347(){}
    static String base(String raw){
        String v=raw==null?"":raw.trim();
        if(v.isEmpty()||v.matches("(?s).*\\s.*"))throw new IllegalArgumentException("Alamat kosong atau mengandung spasi");
        if(!v.contains("://"))v="https://"+v;
        try{
            URI u=new URI(v);
            String scheme=u.getScheme()==null?"":u.getScheme().toLowerCase(Locale.ROOT);
            String host=u.getHost()==null?"":u.getHost().toLowerCase(Locale.ROOT);
            String path=u.getRawPath();
            int port=u.getPort();
            boolean local=host.equals("localhost")||host.equals("127.0.0.1");
            if(host.isEmpty()||u.getRawUserInfo()!=null||u.getRawQuery()!=null
                    ||u.getRawFragment()!=null||(path!=null&&!path.isEmpty()&&!"/".equals(path))
                    ||port==0||port>65535||!("https".equals(scheme)||("http".equals(scheme)&&local)))
                throw new IllegalArgumentException("Gunakan alamat HTTPS tanpa path, query, fragment, atau kredensial; HTTP hanya loopback");
            if(("https".equals(scheme)&&port==443)||("http".equals(scheme)&&port==80))port=-1;
            return new URI(scheme,null,host,port,null,null,null).toASCIIString();
        }catch(URISyntaxException e){throw new IllegalArgumentException("Alamat sambungan tidak sah");}
    }
    static String token(String t){
        if(t==null||t.length()<8||t.length()>4096||!t.matches("[!-~]+"))
            throw new IllegalArgumentException("Token perangkat tidak sah");
        return t;
    }
    static String boundToken(String endpoint,String bound,String t){
        if(bound==null||bound.isEmpty()||t==null||t.isEmpty())return "";
        try{return base(endpoint).equals(base(bound))?token(t):"";}catch(Exception e){return "";}
    }
    static boolean codeValid(String c,int seconds){
        return c!=null&&c.matches("[0-9]{6}")&&seconds>=1&&seconds<=600;
    }
    static boolean ready(int status,String state,String auth){
        return status==200&&"online".equalsIgnoreCase(state==null?"":state.trim())
                &&auth!=null&&!auth.isEmpty();
    }
    static boolean maySend(boolean flow,boolean temp,boolean locked,boolean paused,boolean retired,
                           long captured,long current,boolean active,String auth){
        return flow&&!temp&&!locked&&!paused&&!retired&&captured==current&&active
                &&auth!=null&&!auth.isEmpty();
    }
    static boolean officialNotebook(String url){
        try{
            URI u=new URI(url);
            return "https".equalsIgnoreCase(u.getScheme())&&"colab.research.google.com".equalsIgnoreCase(u.getHost())
                &&u.getRawUserInfo()==null&&(u.getPort()==-1||u.getPort()==443)
                &&u.getRawPath()!=null&&u.getRawPath().startsWith("/drive/")
                &&u.getRawPath().length()>7;
        }catch(Exception e){return false;}
    }
    static final class Response {
        final int status; final String body;
        Response(int status,String body){this.status=status;this.body=body;}
    }
    private static void guard(BooleanSupplier allowed) throws IOException {
        if(allowed==null||!allowed.getAsBoolean())throw new IOException("Sambungan dibatalkan; konteks berubah");
    }
    static Response request(String endpoint,String method,String path,String json,String auth,
                            int readTimeout,BooleanSupplier allowed) throws IOException {
        String b=base(endpoint);
        boolean get="GET".equals(method),post="POST".equals(method);
        boolean health=get&&"/health".equals(path);
        boolean pair=post&&"/api/flow/pair".equals(path);
        boolean allowedPath=health||pair||(get&&("/api/flow/status".equals(path)||"/api/flow/projects".equals(path)))
            ||(post&&("/api/flow/wake".equals(path)||"/api/flow/chat".equals(path)||"/api/flow/projects".equals(path)));
        if(!allowedPath||get&&json!=null||post&&json==null)throw new IOException("Metode atau jalur Flow tidak diizinkan");
        byte[] body=json==null?null:json.getBytes(StandardCharsets.UTF_8);
        int maxRequest="/api/flow/projects".equals(path)?MAX_BODY:64*1024;
        if(body!=null&&body.length>maxRequest)throw new IOException("Payload melebihi batas server");
        if(!health&&!pair&&(auth==null||auth.isEmpty()))throw new IOException("Pairing diperlukan");
        if(!health&&auth!=null&&!auth.isEmpty())token(auth);
        guard(allowed);
        HttpURLConnection c=(HttpURLConnection)new URL(b+path).openConnection();
        try{
            c.setInstanceFollowRedirects(false);
            c.setRequestMethod(method);c.setConnectTimeout(10000);
            c.setReadTimeout(Math.max(1000,Math.min(readTimeout,130000)));
            c.setUseCaches(false);c.setRequestProperty("Accept","application/json");
            // Health NEVER contains a token. Pair may use a token scoped to same server.
            if(!health&&auth!=null&&!auth.isEmpty())c.setRequestProperty("Authorization","Bearer "+auth);
            if(body!=null){
                c.setDoOutput(true);c.setFixedLengthStreamingMode(body.length);
                c.setRequestProperty("Content-Type","application/json; charset=utf-8");
                guard(allowed);
                try(OutputStream os=c.getOutputStream()){guard(allowed);os.write(body);}
            }
            guard(allowed);
            int rc=c.getResponseCode();
            if(rc>=300&&rc<400)throw new IOException("Redirect Flow ditolak");
            int maxResponse="/api/flow/chat".equals(path)?256*1024:MAX_BODY;
            int announced=c.getContentLength();
            if(announced>maxResponse)throw new IOException("Respons melebihi batas 1 MB");
            InputStream in=rc>=400?c.getErrorStream():c.getInputStream();
            ByteArrayOutputStream out=new ByteArrayOutputStream();
            if(in!=null)try(InputStream is=in){
                byte[] buf=new byte[8192];int n;
                while((n=is.read(buf))!=-1){
                    if(out.size()+n>maxResponse)throw new IOException("Respons melebihi batas 1 MB");
                    guard(allowed);out.write(buf,0,n);
                }
            }
            guard(allowed);
            return new Response(rc,new String(out.toByteArray(),StandardCharsets.UTF_8));
        }finally{c.disconnect();}
    }
}
