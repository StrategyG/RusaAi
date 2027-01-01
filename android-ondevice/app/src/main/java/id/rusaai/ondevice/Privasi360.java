package id.rusaai.ondevice;

import java.util.Locale;
import java.text.Normalizer;

/** Recognized local-marketplace inputs must never be persisted in ordinary drafts.
 * This does not detect arbitrary PII or arbitrary CSV schemas. */
final class Privasi360 {
    private Privasi360(){}
    static boolean privateComposer(String raw){
        if(raw==null)return false;
        String s=Normalizer.normalize(raw,Normalizer.Form.NFKC).replaceAll("\\p{Cf}","").trim();
        if(s.startsWith("\uFEFF"))s=s.substring(1).trim();
        s=s.toLowerCase(Locale.ROOT);
        return s.startsWith("@tepat")||AkunToko.command(s)||s.contains("drive.google.com")||s.startsWith("@pustaka")||Bisnis361.calculator(s)>=0||Bisnis361.mode(s)>=0||Kanal361.command(s)||s.equals("@aset")||(s.startsWith("@aset")&&s.length()>5&&(Character.isWhitespace(s.charAt(5))||Character.isSpaceChar(s.charAt(5))))
            ||s.startsWith("sku,harga,modal,");
    }
    static boolean secureWindow(boolean sementara,boolean locked,boolean marketplace,String draft){
        return sementara||locked||marketplace||privateComposer(draft);
    }
}
