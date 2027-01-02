package id.rusaai.ondevice;
import java.io.*;
import java.nio.charset.StandardCharsets;
import java.util.Base64;
public final class Eval8 {
    public static void main(String[] args)throws Exception{
        try(BufferedReader b=new BufferedReader(new InputStreamReader(System.in,StandardCharsets.UTF_8))){
            String line;
            while((line=b.readLine())!=null){
                String prompt=new String(Base64.getDecoder().decode(line),StandardCharsets.UTF_8);
                BantuTepat.Result r=BantuTepat.answer("@tepat "+prompt);
                System.out.println(Base64.getEncoder().encodeToString((r.title+"\n"+r.text).getBytes(StandardCharsets.UTF_8)));
            }
        }
    }
}
