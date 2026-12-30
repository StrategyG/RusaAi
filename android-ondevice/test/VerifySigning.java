package id.rusaai.ondevice;

import java.io.File;
import java.security.KeyStore;
import java.security.MessageDigest;
import java.security.PrivateKey;
import java.util.Arrays;
import java.util.Locale;

/** Fail-closed verification of owner-supplied upgrade certificate, no credentials in output. */
public final class VerifySigning {
    private VerifySigning(){}
    static String digest(byte[] input) throws Exception {
        StringBuilder h=new StringBuilder();
        for(byte b:MessageDigest.getInstance("SHA-256").digest(input))
            h.append(String.format(Locale.ROOT,"%02x",b&255));
        return h.toString();
    }
    static void verify(File file,char[] storePassword,String alias,char[] keyPassword,String expected)
            throws Exception {
        if(file==null||!file.isAbsolute()||!file.isFile()||expected==null||!expected.matches("[0-9a-fA-F]{64}"))
            throw new IllegalStateException("BLOCKED: file keystore dan pin sertifikat upgrade diperlukan");
        if(alias==null||alias.trim().isEmpty()) throw new IllegalStateException("BLOCKED: alias rilis diperlukan");
        KeyStore ks=KeyStore.getInstance(file,storePassword);
        if(!ks.isKeyEntry(alias)||ks.getCertificate(alias)==null)
            throw new IllegalStateException("BLOCKED: alias bukan key entry");
        if(!(ks.getKey(alias,keyPassword) instanceof PrivateKey))
            throw new IllegalStateException("BLOCKED: private key rilis tidak dapat digunakan");
        if(!(ks.getCertificate(alias) instanceof java.security.cert.X509Certificate))
            throw new IllegalStateException("BLOCKED: X.509 wajib");
        java.security.cert.X509Certificate cert=(java.security.cert.X509Certificate)ks.getCertificate(alias);
        cert.checkValidity();
        if(cert.getSubjectX500Principal().getName().toLowerCase(Locale.ROOT).contains("cn=android debug"))
            throw new IllegalStateException("BLOCKED: sertifikat debug bukan sertifikat rilis");
        if(!digest(cert.getEncoded()).equalsIgnoreCase(expected))
            throw new IllegalStateException("BLOCKED: sertifikat tidak cocok dengan APK rilis lama");
    }
    private static String env(String name){
        String v=System.getenv(name);
        if(v==null||v.isEmpty()) throw new IllegalStateException("BLOCKED: "+name+" belum tersedia");
        return v;
    }
    public static void main(String[] args) {
        char[] store=null,key=null;
        try {
            store=env("RUSAAI_STORE_PASSWORD").toCharArray();
            key=env("RUSAAI_KEY_PASSWORD").toCharArray();
            verify(new File(env("RUSAAI_KEYSTORE")),store,env("RUSAAI_KEY_ALIAS"),key,
                env("RUSAAI_RELEASE_CERT_SHA256"));
            System.out.println("PASS: pin sertifikat rilis, alias dan key cocok");
        }catch(Exception e){
            // Do not expose paths, passwords, alias, provider or stack trace.
            System.err.println("BLOCKED: konfigurasi/signing rilis tidak terverifikasi.");
            System.exit(1);
        }finally{
            if(store!=null) Arrays.fill(store,'\0');
            if(key!=null) Arrays.fill(key,'\0');
        }
    }
}
