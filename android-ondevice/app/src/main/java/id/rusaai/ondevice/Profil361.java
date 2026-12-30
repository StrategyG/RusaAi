package id.rusaai.ondevice;

import java.net.URI;
import java.util.Locale;

/** Three explicitly approved fields. No passwords, OTP, identity document or token slots. */
final class Profil361 {
    static final String KEY="profil_pendaftaran361";
    private Profil361(){}
    static String encode(String name,String email,String website){
        if(name==null||email==null||website==null)throw new IllegalArgumentException();
        if(!name.matches("[\\p{L}0-9][\\p{L}\\p{M}0-9 .&'()\\-]{1,79}")||
           !name.matches(".*\\p{L}.*")||name.matches(".*[0-9]{6,}.*")||
           name.toLowerCase(Locale.ROOT).matches(".*\\b(otp|token|password|sandi|secret|nik)\\b.*"))
            throw new IllegalArgumentException();
        if(email.length()>160||!email.matches("[A-Za-z0-9][A-Za-z0-9._+\\-]{0,63}@[A-Za-z0-9.-]+\\.[a-zA-Z]{2,24}")||
           email.contains("..")||email.contains(".@")||email.contains("@.")||email.contains("@-")||
           email.contains("-.")||email.contains(".-"))throw new IllegalArgumentException();
        if(!website.isEmpty()){
            if(website.length()>180||!website.matches("https://[a-zA-Z0-9.\\-]+/?")||
               URI.create(website).getHost()==null||!website.matches(".+\\.[a-zA-Z]{2,24}/?"))
                throw new IllegalArgumentException();
        }
        return name+"\n"+email+"\n"+website;
    }
    static String seal(byte[] key,String name,String email,String website) throws Exception{
        if(key==null||key.length!=32)throw new IllegalStateException();
        return Logic.enkripsi330(key,KEY,encode(name,email,website));
    }
    static String[] open(byte[] key,String record)throws Exception{
        if(key==null||key.length!=32||!Logic.terenkripsi330(record)||record.length()>4096)
            throw new IllegalStateException();
        String[] fields=Logic.dekripsi330(key,KEY,record).split("\n",-1);
        if(fields.length!=3)throw new IllegalArgumentException();
        encode(fields[0],fields[1],fields[2]);
        return fields;
    }
}
