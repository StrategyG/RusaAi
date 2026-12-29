package id.rusaai.ondevice;

import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.Locale;

/** Capability lives only in memory; no persisted approval can revive it. */
final class Izin353 {
    static final long TTL_MS=120000;
    private final String hash;
    private final long created,epoch;
    private boolean approved,spent;
    Izin353(String target,String method,String payload,long now,long epoch){
        if(now<0)throw new IllegalArgumentException("Waktu invalid");
        this.hash=hash(target,method,payload);this.created=now;this.epoch=epoch;
    }
    private boolean live(long now,long currentEpoch){
        return now>=created&&now-created<TTL_MS&&currentEpoch==epoch&&!spent;
    }
    synchronized boolean approve(long now,long currentEpoch){
        if(!live(now,currentEpoch)||approved){spent=true;return false;}
        approved=true;return true;
    }
    synchronized boolean ready(long now,long currentEpoch){return approved&&live(now,currentEpoch);}
    synchronized boolean consume(String target,String method,String payload,long now,long currentEpoch){
        boolean ok=approved&&live(now,currentEpoch)&&MessageDigest.isEqual(hash.getBytes(StandardCharsets.US_ASCII),hash(target,method,payload).getBytes(StandardCharsets.US_ASCII));
        spent=true;return ok;
    }
    synchronized void invalidate(){spent=true;}
    String fingerprint(){return hash;}
    static String hash(String target,String method,String payload){
        if(target==null||target.isEmpty()||method==null||method.isEmpty()||payload==null)
            throw new IllegalArgumentException("Permintaan tidak lengkap");
        try{
            MessageDigest md=MessageDigest.getInstance("SHA-256");
            for(String s:new String[]{target,method,payload}){
                byte[] b=s.getBytes(StandardCharsets.UTF_8);
                md.update(java.nio.ByteBuffer.allocate(4).putInt(b.length).array());
                md.update(b);
            }
            StringBuilder out=new StringBuilder();for(byte b:md.digest())out.append(String.format(Locale.ROOT,"%02x",b&255));
            return out.toString();
        }catch(java.security.NoSuchAlgorithmException e){throw new IllegalStateException(e);}
    }
    static boolean sameOrigin(String a,String b){
        try{
            java.net.URI x=new java.net.URI(a),y=new java.net.URI(b);
            if(x.getHost()==null||y.getHost()==null||x.getRawUserInfo()!=null||y.getRawUserInfo()!=null
                ||x.getRawQuery()!=null||x.getRawFragment()!=null||y.getRawQuery()!=null||y.getRawFragment()!=null)return false;
            String xs=x.getScheme(),ys=y.getScheme();
            if(xs==null||ys==null||!xs.equalsIgnoreCase(ys)||!x.getHost().equalsIgnoreCase(y.getHost()))return false;
            if(!xs.equalsIgnoreCase("https")&&!xs.equalsIgnoreCase("http"))return false;
            if(xs.equalsIgnoreCase("http")&&!x.getHost().equalsIgnoreCase("localhost")&&!x.getHost().equals("127.0.0.1")&&!x.getHost().equals("10.0.2.2"))return false;
            int xp=x.getPort()==-1?(xs.equalsIgnoreCase("https")?443:80):x.getPort(),yp=y.getPort()==-1?(ys.equalsIgnoreCase("https")?443:80):y.getPort();
            return xp>0&&xp<=65535&&xp==yp;
        }catch(Exception e){return false;}
    }
}
