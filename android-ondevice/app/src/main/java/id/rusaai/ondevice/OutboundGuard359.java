package id.rusaai.ondevice;

import java.text.Normalizer;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Additional conservative common-PII checks, not a full anonymizer or compliance proof.
 * Existing secret/Private and approval gates remain mandatory. No output is persisted. */
final class OutboundGuard359 {
    private OutboundGuard359(){}
    private static final Pattern UNICODE=Pattern.compile("\\\\u([0-9a-fA-F]{4})");
    private static final Pattern EMAIL=Pattern.compile("(?iu)[\\p{L}\\p{N}._%+-]+@[\\p{L}\\p{N}.-]+\\.[\\p{L}]{2,}");
    private static final Pattern MOBILE=Pattern.compile("(?<![0-9])(?:\\+?62|0)[ .()-]*8(?:[ .()-]*[0-9]){8,12}(?![0-9])");
    private static final Pattern INTERNATIONAL=Pattern.compile("(?<![0-9])\\+[1-9](?:[ .()-]*[0-9]){8,14}(?![0-9])");
    private static final Pattern CUSTOMER_FIELD=Pattern.compile("(?iu)(?:buyer_name|customer_name|customer_email|customer_phone|recipient_name|shipping_address|buyer_phone|nama pembeli|alamat pengiriman|nomor telepon|nomor hp)\\s*[\"']?\\s*[:=]");
    static boolean commonPii(String value){
        if(value==null)return true;
        // Normalize full-width characters, strip format-control tricks and decode a
        // JSON unicode escape layer. Do not claim arbitrary encoded PII detection.
        String a=Normalizer.normalize(value,Normalizer.Form.NFKC).replaceAll("\\p{Cf}","");
        Matcher m=UNICODE.matcher(a);StringBuffer b=new StringBuffer();
        while(m.find())m.appendReplacement(b,Matcher.quoteReplacement(String.valueOf((char)Integer.parseInt(m.group(1),16))));
        m.appendTail(b);
        String s=Normalizer.normalize(b.toString(),Normalizer.Form.NFKC).replaceAll("\\p{Cf}","");
        return EMAIL.matcher(s).find()||MOBILE.matcher(s).find()||INTERNATIONAL.matcher(s).find()||CUSTOMER_FIELD.matcher(s).find();
    }
}
