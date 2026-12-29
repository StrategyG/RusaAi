package id.rusaai.ondevice;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Locale;
import java.util.Map;
import java.util.LinkedHashMap;
import java.util.regex.Pattern;

/** Bounded pure Java; no I/O, model, tool calls, business writes, or guessed rates. */
final class Deterministik353 {
    private Deterministik353(){}
    private static final BigDecimal MAX=new BigDecimal("1000000000000000000000000");
    private static final BigDecimal HUNDRED=new BigDecimal("100");
    private static final Pattern CRITICAL=Pattern.compile(
        "(?iu)\\b(margin|markup|diskon|pajak|ppn|pph|profit|laba|rugi|modal|bunga|aritmetika|hitung|kebijakan|kepatuhan|aturan platform|terms of service|berapa persen|persentase|rasio)\\b");
    private static final String HELP="Gunakan @hitung 2+3 atau @margin modal=50000 harga=100000 qty=2 diskon=10 pajak=11. Semua nilai eksplisit; angka desimal memakai titik, tanpa pemisah ribuan.";
    static final class Result {
        final boolean ok; final String text;
        Result(boolean ok,String text){this.ok=ok;this.text=text;}
        String label(){return ok?"Hasil kode deterministik":"Ditahan · data/format belum cukup";}
    }
    static boolean critical(String raw){
        if(raw==null)return false;
        String s=raw.trim();
        return CRITICAL.matcher(s).find() || Pattern.compile("(?u)\\d\\s*[+*/×÷-]\\s*\\d").matcher(s).find()
            || Pattern.compile("(?iu)\\b(ditambah|dikurangi|dikali|dibagi)\\b").matcher(s).find();
    }
    static Result abstain(){return new Result(false,"Tidak saya tebak atau kirim ke LLM. "+HELP);}
    static Result route(String raw){
        if(raw==null)return null;
        String s=raw.trim(),lower=s.toLowerCase(Locale.ROOT);
        if(lower.equals("@kerja")||lower.equals("bantuan kerja presisi"))
            return new Result(true,HELP+"\n@faq privasi | colab | model | a2a | persetujuan. Tidak mengubah data.");
        if(lower.startsWith("@faq")&&(lower.length()==4||Character.isWhitespace(lower.charAt(4)))){
            String key=lower.substring(4).trim();
            switch(key){
                case "privasi":return new Result(true,"Fact-card RusaAi 3.53: model HP bekerja offline; transfer Flow/Colab/A2A bukan lokal dan membutuhkan tindakan pengguna.");
                case "colab":return new Result(true,"Fact-card RusaAi 3.53: Colab gratis interaktif; Run dan izin Drive manual, runtime dapat putus. Pulihkan checkpoint dengan ID yang sama.");
                case "model":return new Result(true,"Fact-card RusaAi 3.53: Qwen2.5-0.5B di HP; angka presisi melalui kode, keluaran model adalah draf belum diverifikasi.");
                case "a2a":return new Result(true,"Fact-card RusaAi 3.53: A2A hanya endpoint yang telah diperiksa, persetujuan kiriman khusus, hasil sebagai data. OAuth belum didukung.");
                case "persetujuan":return new Result(true,"Fact-card RusaAi 3.53: persetujuan kiriman terikat tujuan, metode, payload; sekali pakai dan kedaluwarsa. Kill Switch menghentikan pengiriman baru.");
                default:return new Result(false,"Tidak ada fact-card untuk pertanyaan tersebut. Pilih privasi, colab, model, a2a, atau persetujuan.");
            }
        }
        if(lower.equals("@margin")||lower.startsWith("@margin ")){
            try{return new Result(true,margin(s.substring(7).trim()));}
            catch(RuntimeException e){return new Result(false,"Margin ditahan: "+e.getMessage()+"\n"+HELP);}
        }
        boolean explicit=lower.equals("@hitung")||lower.startsWith("@hitung ");
        String expr=explicit?lower.substring(7).trim():lower;
        if(!explicit){
            expr=expr.replaceFirst("^(jawab angka saja:|hitung|berapa)\\s*","");
            expr=expr.replaceFirst("[?=.]$","").trim();
            if(expr.equals(lower)&&!lower.matches("[0-9(). +*/×÷-]+"))return null;
        }
        if(!explicit&&expr.matches("(?s).*\\d+\\.\\d{3}(?!\\d).*")&&expr.matches("(?s).*[+*/x×÷-].*"))
            return new Result(false,"Angka bertitik tiga digit ambigu. Gunakan @hitung dengan titik desimal dan tanpa pemisah ribuan.");
        if(!explicit)expr=expr.replace(',','.');
        String[] words={"nol","satu","dua","tiga","empat","lima","enam","tujuh","delapan","sembilan","sepuluh"};
        for(int i=0;i<words.length;i++)expr=expr.replaceAll("\\b"+words[i]+"\\b",String.valueOf(i));
        expr=expr.replaceAll("\\bditambah\\b","+").replaceAll("\\bdikurangi\\b","-")
            .replaceAll("\\bdikali\\b","*").replaceAll("\\bdibagi\\b","/").replaceAll("\\b(kali|x)\\b","*").replace('×','*').replace('÷','/');
        boolean arithmetic=expr.matches("[0-9(). +*/-]+")&&expr.matches(".*[+*/-].*");
        if(!explicit&&!arithmetic)return null;
        try {
            if(expr.length()>160||expr.isEmpty())throw new IllegalArgumentException("ekspresi kosong/terlalu panjang");
            Parser p=new Parser(expr);
            BigDecimal n=p.sum(0);p.spaces();
            if(p.at!=expr.length())throw new IllegalArgumentException("format tidak didukung");
            return new Result(true,"Hasil kode deterministik: "+fmt(n)+(p.rounded?" (pembagian dibulatkan 8 desimal)":""));
        }catch(RuntimeException e){return new Result(false,"Hitungan ditahan: "+(e.getMessage()==null?"format salah":e.getMessage())+". "+HELP);}
    }
    private static String fmt(BigDecimal n){return n.stripTrailingZeros().toPlainString();}
    private static BigDecimal check(BigDecimal n){
        if(n.abs().compareTo(MAX)>0||n.scale()>32)throw new IllegalArgumentException("angka melebihi batas");
        return n;
    }
    private static class Parser{
        final String s;int at;boolean rounded;
        Parser(String s){this.s=s;}
        void spaces(){while(at<s.length()&&s.charAt(at)==' ')at++;}
        boolean eat(char c){spaces();if(at<s.length()&&s.charAt(at)==c){at++;return true;}return false;}
        BigDecimal sum(int depth){
            BigDecimal n=product(depth);
            for(;;){if(eat('+'))n=check(n.add(product(depth)));else if(eat('-'))n=check(n.subtract(product(depth)));else return n;}
        }
        BigDecimal product(int depth){
            BigDecimal n=atom(depth);
            for(;;){
                if(eat('*'))n=check(n.multiply(atom(depth)));
                else if(eat('/')){BigDecimal d=atom(depth);if(d.signum()==0)throw new IllegalArgumentException("pembagian nol");
                    try{n=check(n.divide(d));}catch(ArithmeticException e){n=check(n.divide(d,8,RoundingMode.HALF_UP));rounded=true;}}
                else return n;
            }
        }
        BigDecimal atom(int depth){
            if(depth>12)throw new IllegalArgumentException("kurung terlalu dalam");
            if(eat('-'))return check(atom(depth+1).negate());
            if(eat('+'))return atom(depth+1);
            if(eat('(')){BigDecimal n=sum(depth+1);if(!eat(')'))throw new IllegalArgumentException("kurung belum ditutup");return n;}
            spaces();int start=at;
            while(at<s.length()&&(Character.isDigit(s.charAt(at))||s.charAt(at)=='.'))at++;
            String token=s.substring(start,at);
            if(!token.matches("[0-9]{1,15}(\\.[0-9]{1,8})?"))throw new IllegalArgumentException("angka tidak valid");
            return new BigDecimal(token);
        }
    }
    private static BigDecimal value(Map<String,String> m,String k,BigDecimal max,int scale){
        String s=m.get(k);
        if(s==null||!s.matches("[0-9]{1,13}(\\.[0-9]{1,4})?"))throw new IllegalArgumentException(k+" harus angka eksplisit");
        BigDecimal v=new BigDecimal(s);
        if(v.compareTo(max)>0||v.stripTrailingZeros().scale()>scale)throw new IllegalArgumentException(k+" di luar batas");
        return v;
    }
    static String margin(String slots){
        if(slots.length()>250)throw new IllegalArgumentException("input terlalu panjang");
        Map<String,String> m=new LinkedHashMap<>();
        for(String pair:slots.split("\\s+")){
            String[] kv=pair.split("=", -1);
            if(kv.length!=2||!kv[0].matches("modal|harga|qty|diskon|pajak")||m.put(kv[0],kv[1])!=null)
                throw new IllegalArgumentException("slot tidak dikenal/duplikat");
        }
        if(m.size()!=5)throw new IllegalArgumentException("semua lima slot wajib, isi 0 bila tidak ada diskon/pajak");
        BigDecimal cost=value(m,"modal",new BigDecimal("1000000000000"),0);
        BigDecimal price=value(m,"harga",new BigDecimal("1000000000000"),0);
        BigDecimal qty=value(m,"qty",new BigDecimal("1000000"),0);
        BigDecimal discount=value(m,"diskon",HUNDRED,4),tax=value(m,"pajak",HUNDRED,4);
        if(qty.signum()<=0||price.signum()<=0)throw new IllegalArgumentException("harga dan qty harus positif");
        BigDecimal gross=price.multiply(qty);
        BigDecimal disc=gross.multiply(discount).divide(HUNDRED).setScale(0,RoundingMode.HALF_UP);
        BigDecimal net=gross.subtract(disc);
        BigDecimal taxAmount=net.multiply(tax).divide(HUNDRED).setScale(0,RoundingMode.HALF_UP);
        BigDecimal totalCost=cost.multiply(qty);
        BigDecimal profit=net.subtract(totalCost);
        String rate=net.signum()==0?"tidak terdefinisi (pendapatan nol)":fmt(profit.multiply(HUNDRED).divide(net,2,RoundingMode.HALF_UP))+"%";
        return "Simulasi kode deterministik (Rp, bukan aturan pajak resmi)\nBruto: Rp "+fmt(gross)+"\nDiskon: Rp "+fmt(disc)
            +"\nPendapatan bersih sebelum pajak: Rp "+fmt(net)+"\nPajak tambahan: Rp "+fmt(taxAmount)
            +"\nTotal tagihan: Rp "+fmt(net.add(taxAmount))+"\nModal total: Rp "+fmt(totalCost)
            +"\nLaba/rugi kotor: Rp "+fmt(profit)+"\nMargin: "+rate
            +"\nPajak menggunakan tarif input; biaya lain tidak dihitung. Pembulatan rupiah per transaksi HALF_UP. Tidak ada data diubah.";
    }
}
