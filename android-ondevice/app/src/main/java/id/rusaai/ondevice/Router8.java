package id.rusaai.ondevice;
import java.util.*;
import java.io.*;
import java.util.zip.GZIPInputStream;

/** Compressed, read-only offline menu suggester. No permission, I/O or action execution. */
final class Router8 {
    private Router8(){}
    static final String[] LABELS={"akun","pustaka","hitung","presisi","platform","tinjau"};
    private static class Lazy {
        static final Map<String,float[]> TABLE=unpack();
    }
    private static Map<String,float[]> unpack(){
        try{
            StringBuilder payload=new StringBuilder();
            for(String part:Bobot8.bagian())payload.append(part);
            byte[] bytes=Base64.getDecoder().decode(payload.toString());
            Map<String,float[]> table=new HashMap<>();
            try(DataInputStream in=new DataInputStream(new GZIPInputStream(new ByteArrayInputStream(bytes)))){
                if(in.readInt()!=0x52534138)throw new IOException();
                int count=in.readInt();
                if(count<1||count>15000)throw new IOException();
                for(int i=0;i<count;i++){
                    String g=in.readUTF();float[] v=new float[7];
                    for(int j=0;j<v.length;j++){v[j]=in.readFloat();if(!Float.isFinite(v[j]))throw new IOException();}
                    if(v[0]<=0||table.put(g,v)!=null)throw new IOException();
                }
                if(in.read()!=-1)throw new IOException();
            }
            return Collections.unmodifiableMap(table);
        }catch(IOException|IllegalArgumentException ex){return Collections.emptyMap();}
    }
    static String route(String input){
        if(input==null||input.length()>360)return "";
        String s=input.toLowerCase(Locale.ROOT).replace('×','x').replace('÷','/').replaceAll("[0-9]+","0").replaceAll("[^a-z0-9+*/: -]"," ").trim();
        if(s.isEmpty())return "";
        Set<String> seen=new HashSet<>();double len=0;double[] score=new double[6];
        for(String word:s.split(" +")){
            String w="^"+word+"$";
            for(int n=2;n<=5;n++)for(int i=0;i+n<=w.length();i++){
                String g=w.substring(i,i+n);
                if(!seen.add(g))continue;
                float[] v=Lazy.TABLE.get(g);if(v==null)continue;
                len+=v[0]*v[0];
                for(int u=0;u<6;u++)score[u]+=v[0]*v[u+1];
            }
        }
        if(!(len>0))return "";
        int best=0;for(int i=1;i<score.length;i++)if(score[i]>score[best])best=i;
        double runner=-Double.MAX_VALUE;
        for(int i=0;i<score.length;i++)if(best!=i)runner=Math.max(runner,score[i]);
        // Scores are margins, not probabilities. Uncertain inputs do not launch anything.
        double norm=Math.sqrt(len);
        if(best==5||score[best]/norm<.145||(score[best]-runner)/norm<.07)return "";
        return LABELS[best];
    }
}
