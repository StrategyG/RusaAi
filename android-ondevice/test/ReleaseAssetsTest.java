package id.rusaai.ondevice;

import java.io.InputStream;
import java.nio.file.*;
import java.security.MessageDigest;
import java.util.*;
import java.util.stream.Stream;

/** Owner-approved Core release assets: exactly the pinned model, no RAG. */
public final class ReleaseAssetsTest {
    static String sha256(Path f) throws Exception {
        MessageDigest md=MessageDigest.getInstance("SHA-256");
        try(InputStream in=Files.newInputStream(f)){
            byte[] buf=new byte[65536];
            for(int n;(n=in.read(buf))!=-1;)md.update(buf,0,n);
        }
        StringBuilder out=new StringBuilder();
        for(byte b:md.digest())out.append(String.format(Locale.ROOT,"%02x",b&255));
        return out.toString();
    }
    static void require(boolean ok,String error){if(!ok)throw new IllegalStateException(error);}
    static Path layout(Path assets)throws Exception {
        require("Core".equals(Logic.EDISI)&&!Logic.RAG_AKTIF,"BLOCKED: edisi bukan Core");
        require(Files.isDirectory(assets,LinkOption.NOFOLLOW_LINKS),"BLOCKED: direktori asset tidak sah");
        Path model=assets.resolve(Logic.MODEL_ASSET_333);
        try(Stream<Path> entries=Files.list(assets)){
            require(entries.allMatch(model::equals),"BLOCKED: Core hanya boleh membawa model yang dipin; asset tambahan/RAG ditolak");
        }
        require(Files.isRegularFile(model,LinkOption.NOFOLLOW_LINKS),"BLOCKED: model bundel hilang atau symlink");
        return model;
    }
    static void verify(Path assets)throws Exception {
        Path model=layout(assets);
        require(Files.size(model)==Logic.MODEL_UKURAN_333,"BLOCKED: model bundel beda ukuran");
        require(Logic.MODEL_SHA256_333.equals(sha256(model)),"BLOCKED: SHA-256 model tidak cocok");
        System.out.println("PASS Core asset allowlist, model SHA-256 dan ukuran; RAG tidak dibundel");
    }
    interface Attempt {void run() throws Exception;}
    static int n;
    static void reject(Attempt a)throws Exception{try{a.run();throw new AssertionError("invalid Core assets accepted");}catch(IllegalStateException expected){n++;}}
    static void selfTest()throws Exception {
        Path d=Files.createTempDirectory("core357"), model=d.resolve(Logic.MODEL_ASSET_333), extra=d.resolve("rag6");
        try{
            reject(()->layout(d));
            Files.createFile(model);require(layout(d).equals(model),"model layout");n++;
            reject(()->verify(d));
            Files.createDirectory(extra);reject(()->layout(d));Files.delete(extra);
            Files.createFile(d.resolve("unknown.bin"));reject(()->layout(d));Files.delete(d.resolve("unknown.bin"));
            Files.delete(model);
            Files.createSymbolicLink(model,Paths.get("no-model"));reject(()->layout(d));Files.delete(model);
            require(!Logic.RAG_AKTIF&&"Core".equals(Logic.EDISI),"Core edition flag");n++;
        }finally{
            try(Stream<Path> files=Files.list(d)){for(Path f:files.toArray(Path[]::new))Files.deleteIfExists(f);}
            Files.delete(d);
        }
        System.out.println("CORE ASSET POLICY "+n+"/"+n+" PASS (layout fixtures; actual model verified separately)");
    }
    public static void main(String[] args)throws Exception {
        if(args.length==1&&"--self-test".equals(args[0]))selfTest();
        else {require(args.length==1,"asset directory required");verify(Paths.get(args[0]));}
    }
}
