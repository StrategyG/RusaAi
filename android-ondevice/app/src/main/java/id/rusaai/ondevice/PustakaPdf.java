package id.rusaai.ondevice;

import android.content.Context;
import com.tom_roush.pdfbox.android.PDFBoxResourceLoader;
import com.tom_roush.pdfbox.pdmodel.PDDocument;
import com.tom_roush.pdfbox.text.PDFTextStripper;
import com.tom_roush.pdfbox.io.MemoryUsageSetting;
import org.jsoup.Jsoup;
import org.jsoup.nodes.Element;
import org.json.JSONArray;
import org.json.JSONObject;
import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.util.*;
import java.util.function.BooleanSupplier;
import java.util.regex.*;
import javax.net.ssl.HttpsURLConnection;

/** Explicit read-only import. No login, cookies, scraping scripts, model calls or link traversal. */
final class PustakaPdf {
    static final String KEY="pustaka_pdf_361";
    static final int MAX_BYTES=16*1024*1024, MAX_TEXT=120000, MAX_PAGES=80;
    static final String PREFIX="https://drive.google.com/";
    private static final Pattern HOST=Pattern.compile("(?i)(?<![a-z0-9_.-])(?:https?://)?drive\\.google\\.com(?:/|\\b)");
    private static final Pattern URL=Pattern.compile("(?i)https://drive\\.google\\.com/[^\\s<>\"']+");
    private static final Pattern PATH=Pattern.compile("/(drive/(?:u/\\d{1,2}/)?folders|file/d)/([A-Za-z0-9_-]{10,128})(?:/(?:view|preview)?)?");
    static boolean mentions(String s){return s!=null&&HOST.matcher(s).find();}
    static boolean isQuery(String s){return s!=null&&s.trim().toLowerCase(Locale.ROOT).matches("(?s)@pustaka(?:\\s.*)?");}
    static final class Source {
        final String id,name; final boolean folder;
        Source(String id, String name, boolean folder){
            if(!id.matches("[a-zA-Z0-9_-]{10,128}"))throw new IllegalArgumentException();
            this.id=id;this.name=clean(name,120);this.folder=folder;
        }
        String address(){return folder?PREFIX+"drive/folders/"+id:"https://drive.usercontent.google.com/download?id="+id+"&export=download";}
        String preview(){return folder?address():PREFIX+"file/d/"+id+"/view";}
    }
    static Source parse(String input){
        if(input==null||input.length()>1800)return null;
        try{
            Matcher f=URL.matcher(input.trim());
            if(!f.find()||f.start()>0&&!Character.isWhitespace(input.trim().charAt(f.start()-1)))return null;
            URI u=new URI(f.group().replaceFirst("[.,!;)]+$",""));
            if(f.find()||!"drive.google.com".equalsIgnoreCase(u.getRawAuthority())||u.getRawFragment()!=null)return null;
            String q=u.getRawQuery();
            if(q!=null&&!q.matches("usp=[a-zA-Z0-9_-]{1,48}"))return null;
            Matcher m=PATH.matcher(u.getRawPath());
            if(!m.matches())return null;
            boolean folder=m.group(1).startsWith("drive/");
            return new Source(m.group(2),folder?"Folder Drive":"Dokumen Drive",folder);
        }catch(Exception e){return null;}
    }
    static String clean(String s,int cap){
        String safe=s.replaceAll("[\\p{Cc}\\p{Cf}\\p{Z}\\s]+"," ").trim();
        return safe.length()>cap?safe.substring(0,cap-1)+"…":safe;
    }
    static class Problem extends IOException{Problem(String message){super(message);}}
    private static void check(BooleanSupplier live)throws IOException{
        if(!live.getAsBoolean()||Thread.currentThread().isInterrupted())throw new InterruptedIOException();
    }
    static byte[] bounded(InputStream in,int max,BooleanSupplier live)throws IOException{
        if(in==null)throw new IOException();
        long start=System.nanoTime();
        ByteArrayOutputStream out=new ByteArrayOutputStream();
        byte[] b=new byte[16384];
        for(;;){
            check(live);
            if((System.nanoTime()-start)>60_000_000_000L)throw new Problem("Batas waktu terlampaui. Pilih PDF dari HP.");
            int n=in.read(b);
            if(n<0)break;
            if(n==0)throw new IOException();
            if(out.size()+n>max)throw new Problem("Berkas melewati batas ukuran. Gunakan PDF hingga 16 MB.");
            out.write(b,0,n);
        }
        return out.toByteArray();
    }
    static byte[] fetch(Source src,BooleanSupplier live)throws IOException{
        check(live);
        HttpsURLConnection c=(HttpsURLConnection)new URL(src.address()).openConnection();
        c.setConnectTimeout(15000);c.setReadTimeout(22000);c.setUseCaches(false);
        c.setInstanceFollowRedirects(false);c.setAllowUserInteraction(false);
        c.setRequestProperty("User-Agent","RusaAi-OnDevice");
        c.setRequestProperty("Accept",src.folder?"text/html,text/plain,*/*":"application/pdf,application/octet-stream");
        try{
            check(live);
            int status=c.getResponseCode();
            String type=String.valueOf(c.getContentType()).toLowerCase(Locale.ROOT).split(";")[0].trim();
            if(status!=200 || (src.folder?!type.equals("text/html"):!type.equals("application/pdf")&&!type.equals("application/octet-stream")))
                throw new Problem("Drive tidak memberikan "+(src.folder?"daftar publik":"berkas PDF")+" (HTTP "+status+"). Pilih PDF lewat pemilih Android. Tidak perlu mengubah izin.");
            int cap=src.folder?1536*1024:MAX_BYTES;
            if(c.getContentLengthLong()>cap)throw new Problem("Ukuran melebihi batas impor. Pilih satu PDF hingga 16 MB.");
            try(InputStream in=c.getInputStream()){return bounded(in,cap,live);}
        }finally{c.disconnect();}
    }
    static List<Source> list(byte[] html)throws IOException{
        Map<String,Source> docs=new LinkedHashMap<>();
        // Read visible rows only. Never execute page content or follow supplied hrefs.
        for(Element row:Jsoup.parse(new String(html,StandardCharsets.UTF_8)).select("tr[data-id]")){
            String id=row.attr("data-id");
            if(!id.matches("[a-zA-Z0-9_-]{10,128}"))continue;
            for(Element t:row.select("[aria-label]")){
                String name=clean(t.attr("aria-label"),200).replaceFirst("(?i) PDF$","");
                if(!name.toLowerCase(Locale.ROOT).endsWith(".pdf"))continue;
                docs.put(id,new Source(id,name,false));break;
            }
            if(docs.size()==25)break;
        }
        if(docs.isEmpty())throw new Problem("Tidak ada baris PDF yang bisa dibaca. Untuk folder privat atau dinamis, pilih PDF dari HP.");
        return new ArrayList<>(docs.values());
    }
    static JSONObject extract(Context ctx,byte[] bytes,String name,BooleanSupplier live)throws Exception{
        check(live);
        if(bytes.length<8||bytes.length>MAX_BYTES||!new String(bytes,0,5,StandardCharsets.US_ASCII).equals("%PDF-"))
            throw new Problem("Bukan PDF. Halaman login atau pesan galat tidak disimpan.");
        PDFBoxResourceLoader.init(ctx.getApplicationContext());
        JSONArray pages=new JSONArray();int total=0,count=0;
        MemoryUsageSetting usage=MemoryUsageSetting.setupMixed(12L<<20,48L<<20).setTempDir(ctx.getCacheDir());
        try(PDDocument doc=PDDocument.load(new ByteArrayInputStream(bytes),usage)){
            if(doc.isEncrypted()||!doc.getCurrentAccessPermission().canExtractContent())
                throw new Problem("Dokumen dilindungi. Gunakan PDF yang mengizinkan ekstraksi.");
            int n=doc.getNumberOfPages();
            if(n<1||n>MAX_PAGES)throw new Problem("Batas impor adalah 1–80 halaman per PDF.");
            PDFTextStripper stripper=new PDFTextStripper();
            for(int i=1;i<=n;i++){
                check(live);
                stripper.setStartPage(i);stripper.setEndPage(i);
                String page=clean(stripper.getText(doc),MAX_TEXT+1);
                total+=page.length();
                if(total>MAX_TEXT)throw new Problem("Teks lebih dari 120.000 karakter. Pisahkan dokumen terlebih dahulu.");
                if(!page.isEmpty())count++;
                pages.put(page);
            }
        }
        check(live);
        if(total<10)throw new Problem("Tidak ada teks yang cukup. PDF hasil pindai membutuhkan OCR; belum disimpan.");
        StringBuilder sha=new StringBuilder();
        for(byte b:MessageDigest.getInstance("SHA-256").digest(bytes))sha.append(String.format(Locale.ROOT,"%02x",b&255));
        return new JSONObject().put("sha",sha.toString()).put("name",clean(name,120)).put("pages",pages)
                .put("read",count).put("chars",total);
    }
    static int match(String page,String query){
        return page.toLowerCase(Locale.ROOT).indexOf(query.trim().toLowerCase(Locale.ROOT));
    }
    static String snippet(String page,int pos){
        int start=Math.max(0,pos-85),end=Math.min(page.length(),start+320);
        return (start>0?"…":"")+page.substring(start,end)+(end<page.length()?"…":"");
    }
}

