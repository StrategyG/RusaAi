package id.rusaai.models;

import java.io.*;
import java.net.*;
import java.nio.file.Files;
import java.nio.file.StandardCopyOption;
import java.nio.charset.StandardCharsets;
import javax.net.ssl.HttpsURLConnection;

/** One private store per APK. A candidate never overwrites the last good model. */
final class ModelStore {
    interface Link {
        HttpsURLConnection open(URL url) throws IOException;
        void check() throws IOException;
        void progress(long size,long total);
    }
    private final File dir;
    final String kind;
    private final Release base;
    private volatile Release ready;
    private volatile HttpsURLConnection connection;
    private volatile boolean cancelled;
    private static final long RESERVE=128L*1024*1024;

    ModelStore(File parent,String kind) {
        base=Release.base(kind);this.kind=kind;
        dir=new File(parent,"rusa-models-"+kind);
    }
    File current() {
        Release r=ready;
        if(r==null)return null;
        File f=file(r);
        return f.isFile() && f.length()==r.bytes?f:null;
    }
    File file(Release spec){return path(spec.sha+"."+kind);}
    private File path(String name){return new File(dir,name);}
    private void mkdir() throws IOException {
        if(!dir.isDirectory()&&!dir.mkdirs())throw new IOException("Penyimpanan tidak siap.");
    }
    private static void move(File src,File dst)throws IOException {
        Files.move(src.toPath(),dst.toPath(),StandardCopyOption.REPLACE_EXISTING,StandardCopyOption.ATOMIC_MOVE);
    }
    private static void remove(File file)throws IOException {
        if(file.exists()&&!file.delete())throw new IOException("Berkas sementara belum bisa dibersihkan.");
    }
    private Release get(String slot)throws IOException {
        File f=path(slot);
        if(!f.exists())return null;
        if(f.length()>2048)throw new IOException("Catatan model rusak.");
        return Release.verify(kind,new String(Files.readAllBytes(f.toPath()),StandardCharsets.US_ASCII));
    }
    private void put(String slot,Release spec)throws IOException {
        if(spec==null){remove(path(slot));return;}
        File tmp=path(slot+".new");
        try(FileOutputStream out=new FileOutputStream(tmp)){
            out.write(spec.record.getBytes(StandardCharsets.US_ASCII));out.getFD().sync();
        }
        move(tmp,path(slot));
    }
    private static boolean same(Release a,Release b){
        return a!=null&&b!=null&&a.record.equals(b.record);
    }
    synchronized void restore() throws IOException {
        mkdir();
        Release trial=get("trial"),good=get("good"),candidate=get("pending"),previous=get("previous");
        if(trial!=null&&!same(trial,good)&&same(trial,candidate)){
            put("bad",trial);put("pending",null);candidate=null;
        }
        put("trial",null);
        if(same(candidate,good)){put("pending",null);candidate=null;}
        if(candidate!=null && Release.matches(file(candidate),candidate) && !same(candidate,get("bad"))){
            ready=candidate;return;
        }
        if(candidate!=null)put("pending",null);
        if(good!=null&&Release.matches(file(good),good)){
            ready=good;return;
        }
        if(previous!=null&&Release.matches(file(previous),previous)){
            put("good",previous);put("previous",null);ready=previous;return;
        }
        ready=null;
    }
    synchronized void testing(File f) throws IOException {
        if(f!=null&&f.equals(current())&&same(ready,get("pending")))put("trial",ready);
    }
    synchronized void interrupted(File f)throws IOException{
        if(f!=null&&f.equals(current())&&same(ready,get("trial")))put("trial",null);
    }
    synchronized void accepted(File f)throws IOException {
        if(f==null||!f.equals(current())||!same(ready,get("pending")))return;
        Release old=get("good");
        if(old!=null&&!old.sha.equals(ready.sha))put("previous",old);
        put("good",ready);put("pending",null);put("trial",null);
        clean();
    }
    synchronized void rejected(File f)throws IOException {
        if(f==null||!f.equals(current()))return;
        Release bad=ready;ready=null;put("bad",bad);
        if(same(get("good"),bad)){put("good",get("previous"));put("previous",null);}
        put("pending",null);put("trial",null);restore();
    }
    private void clean()throws IOException{
        File[] files=dir.listFiles();
        if(files==null)return;
        for(File f:files){
            if(!f.getName().matches("[a-f0-9]{64}\\.(task|gguf)"))continue;
            boolean keep=false;
            for(String k:new String[]{"good","previous","pending"}){
                Release r=get(k);
                if(r!=null&&file(r).equals(f))keep=true;
            }
            if(!keep)remove(f);
        }
    }
    synchronized void rollback()throws IOException {
        Release p=get("pending")!=null?get("good"):get("previous");
        if(p==null||!Release.matches(file(p),p))throw new IOException("Belum ada model cadangan yang valid.");
        if(ready!=null)put("bad",ready);
        put("good",p);put("previous",null);put("pending",null);put("trial",null);
        ready=p;clean();
    }
    void cancel(){cancelled=true;HttpsURLConnection c=connection;if(c!=null)c.disconnect();}
    void reset(){cancelled=false;}
    private void guard(Link l)throws IOException {
        if(cancelled)throw new IOException("Unduhan dijeda.");
        l.check();
    }
    private HttpsURLConnection connect(Link l,URL url,boolean file,long offset)throws IOException{
        for(int n=0;n<5;n++){
            guard(l);
            if(!Release.allowed(url,file))throw new IOException("Tujuan unduhan tidak diizinkan.");
            HttpsURLConnection c=l.open(url);
            connection=c;
            c.setInstanceFollowRedirects(false);c.setConnectTimeout(15000);c.setReadTimeout(20000);
            c.setUseCaches(false);c.setRequestProperty("Accept-Encoding","identity");
            if(offset>0)c.setRequestProperty("Range","bytes="+offset+"-");
            int status=c.getResponseCode();
            if(status!=301&&status!=302&&status!=303&&status!=307&&status!=308)return c;
            String loc=c.getHeaderField("Location");c.disconnect();
            if(loc==null||loc.length()>8192)throw new IOException("Pengalihan tidak valid.");
            url=new URL(url,loc);
        }
        throw new IOException("Terlalu banyak pengalihan.");
    }
    private void close(){HttpsURLConnection c=connection;connection=null;if(c!=null)c.disconnect();}
    private String manifest(Link l)throws IOException{
        try{
            HttpsURLConnection c=connect(l,new URL(Release.CHANNEL+kind+".v1"),false,0);
            if(c.getResponseCode()!=200)throw new IOException("Katalog tidak tersedia.");
            try(InputStream input=c.getInputStream()){
                ByteArrayOutputStream data=new ByteArrayOutputStream();
                for(int b;(b=input.read())!=-1;){
                    if(data.size()>=2048)throw new IOException("Katalog terlalu besar.");
                    data.write(b);
                }
                return data.toString("US-ASCII");
            }
        }finally{close();}
    }
    Release latest(Link link)throws IOException{
        mkdir();guard(link);
        String raw;
        try {raw=manifest(link);}
        catch(IOException unavailable) {
            // Only an already signed local baseline on first install, never downgrade.
            guard(link);
            if(unavailable instanceof javax.net.ssl.SSLException ||
                get("highest")!=null||ready!=null||get("bad")!=null)throw unavailable;
            return base;
        }
        return select(Release.verify(kind,raw));
    }
    synchronized Release select(Release r)throws IOException{
        if(!kind.equals(r.kind))throw new IOException("Format model salah.");
        Release floor=get("highest");
        if(floor==null)floor=base;
        if(r.generation<floor.generation||(r.generation==floor.generation&&!same(r,floor)))
            throw new IOException("Versi lama atau catatan bertentangan.");
        if(same(get("bad"),r))throw new IOException("Versi ini pernah gagal. Tunggu pembaruan berikutnya.");
        return r;
    }
    boolean update(Link link,Release spec)throws IOException {
        select(spec);
        if(same(ready,spec)&&current()!=null)return false;
        guard(link);
        File part=path("incoming.part");
        if(!same(get("incoming"),spec)||part.length()>spec.bytes){
            remove(part);put("incoming",spec);
        }
        long offset=part.length();
        if(dir.getUsableSpace()<spec.bytes-offset+RESERVE)throw new IOException("Ruang kosong tidak cukup.");
        if(offset<spec.bytes){
            try{
                HttpsURLConnection c=connect(link,spec.source(),true,offset);
                int status=c.getResponseCode();
                if(status==200){
                    if(offset!=0&&dir.getUsableSpace()<spec.bytes+RESERVE)throw new IOException("Perlu ruang untuk mengulang unduhan.");
                    offset=0;
                }else if(status!=206||offset==0||!("bytes "+offset+"-"+(spec.bytes-1)+"/"+spec.bytes).equals(c.getHeaderField("Content-Range"))){
                    throw new IOException("Respons unduhan tidak cocok.");
                }
                long remaining=c.getContentLengthLong();
                if(remaining>=0&&remaining!=spec.bytes-offset)throw new IOException("Ukuran respons tidak cocok.");
                try(InputStream in=c.getInputStream(); FileOutputStream out=new FileOutputStream(part,offset>0)){
                    byte[] buf=new byte[131072];long written=offset,mark=0;
                    for(int n;(n=in.read(buf))!=-1;){
                        if(written+n>spec.bytes)throw new IOException("Model terlalu besar.");
                        if(written>=mark){
                            guard(link);mark=written+524288;
                            link.progress(written,spec.bytes);
                        }
                        if(cancelled)throw new IOException("Unduhan dijeda.");
                        out.write(buf,0,n);written+=n;
                    }
                    out.getFD().sync();
                }
            }finally{close();}
        }
        if(part.length()!=spec.bytes)throw new IOException("Unduhan belum lengkap.");
        link.progress(spec.bytes,spec.bytes);
        if(!Release.matches(part,spec)){remove(part);throw new IOException("Berkas tidak cocok. Model ditolak.");}
        synchronized(this){
            guard(link);select(spec);
            if(get("trial")!=null)throw new IOException("Tunggu uji mesin sebelumnya.");
            if(!part.setReadOnly())throw new IOException("Model tidak dapat dilindungi.");
            move(part,file(spec));put("highest",spec);put("pending",spec);
            ready=spec;put("incoming",null);clean();
        }
        return true;
    }
}
