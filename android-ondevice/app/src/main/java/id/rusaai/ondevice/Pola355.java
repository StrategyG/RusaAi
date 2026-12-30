package id.rusaai.ondevice;

import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.*;

/** Pure descriptive analysis of bounded equal-interval user-supplied observations.
 * No imputation, prediction, significance tests, causal claims or I/O. */
final class Pola355 {
    private Pola355(){}
    static final String HELP="@pola\ninterval=hari\nseri=kunjungan|10,12,15,14,18,20,19,23\n"
        +"seri=pesanan|1,2,3,2,4,4,3,5\n"
        +"Opsional periode=2 (lag dari data dengan interval sama). 1–5 seri; masing-masing 4–128 angka, panjang sama; titik desimal. "
        +"Data kosong/NA ditolak, tidak diisi otomatis.";
    static boolean command(String q){if(q==null)return false;String t=q.trim().toLowerCase(Locale.ROOT);return t.equals("@pola")||(t.startsWith("@pola")&&t.length()>5&&Character.isWhitespace(t.charAt(5)));}
    static Deterministik353.Result analyze(String q){
        try{return new Deterministik353.Result(true,run(q));}
        catch(RuntimeException e){return new Deterministik353.Result(false,"Pola ditahan: "+e.getMessage()+"\n"+HELP);}
    }
    private static final class Series{
        final String name;final BigDecimal[] v;
        Series(String name,BigDecimal[] v){this.name=name;this.v=v;}
    }
    static final BigDecimal TWO=new BigDecimal("2"),ONE_HALF=new BigDecimal("1.5");
    private static BigDecimal sum(BigDecimal[] x){BigDecimal r=BigDecimal.ZERO;for(BigDecimal v:x)r=r.add(v);return r;}
    private static BigDecimal median(BigDecimal[] sorted,int from,int to){
        int n=to-from,mid=from+n/2;return n%2==1?sorted[mid]:sorted[mid-1].add(sorted[mid]).divide(TWO);
    }
    private static BigDecimal roundDiv(BigDecimal a,BigDecimal b){return a.divide(b,6,RoundingMode.HALF_UP);}
    private static String fmt(BigDecimal a){return a.stripTrailingZeros().toPlainString();}
    private static String text(String s,int max){
        s=s.trim();if(s.isEmpty()||s.length()>max||s.matches("(?s).*[\\p{Cntrl}\\u202A-\\u202E\\u2066-\\u2069].*"))
            throw new IllegalArgumentException("label kosong/terlalu panjang/tidak sah");return s;
    }
    private static BigDecimal[] parse(String raw){
        String[] t=raw.split(",",-1);if(t.length<4||t.length>128)throw new IllegalArgumentException("4–128 pengamatan per seri");
        BigDecimal[] x=new BigDecimal[t.length];
        for(int i=0;i<t.length;i++){
            String s=t[i].trim();if(!s.matches("-?[0-9]{1,10}(\\.[0-9]{1,6})?"))throw new IllegalArgumentException("angka harus eksplisit, titik desimal; data hilang ditolak");
            x[i]=new BigDecimal(s);if(x[i].abs().compareTo(new BigDecimal("1000000000"))>0)throw new IllegalArgumentException("nilai di luar batas ±1 miliar");
        }
        return x;
    }
    // Exact centered products before approximate square root: avoids cancellation
    // for large-offset, small-variance data. Return null on zero variance.
    static String corr(BigDecimal[] a,BigDecimal[] b){
        int n=a.length;if(n!=b.length||n<3)return "tidak cukup";
        BigDecimal sx=sum(a),sy=sum(b),xx=BigDecimal.ZERO,yy=BigDecimal.ZERO,xy=BigDecimal.ZERO,N=BigDecimal.valueOf(n);
        for(int i=0;i<n;i++){xx=xx.add(a[i].multiply(a[i]));yy=yy.add(b[i].multiply(b[i]));xy=xy.add(a[i].multiply(b[i]));}
        BigDecimal vx=N.multiply(xx).subtract(sx.multiply(sx)),vy=N.multiply(yy).subtract(sy.multiply(sy));
        if(vx.signum()==0||vy.signum()==0)return "tidak terdefinisi (seri konstan)";
        double num=N.multiply(xy).subtract(sx.multiply(sy)).doubleValue();
        double den=Math.sqrt(vx.doubleValue())*Math.sqrt(vy.doubleValue());
        double r=Math.max(-1,Math.min(1,num/den));
        return String.format(Locale.ROOT,"%.4f",Math.abs(r)<0.00005?0:r);
    }
    static BigDecimal slope(BigDecimal[] x){
        BigDecimal n=BigDecimal.valueOf(x.length),si=BigDecimal.ZERO,sii=BigDecimal.ZERO,six=BigDecimal.ZERO;
        for(int i=0;i<x.length;i++){BigDecimal t=BigDecimal.valueOf(i+1);si=si.add(t);sii=sii.add(t.multiply(t));six=six.add(t.multiply(x[i]));}
        return roundDiv(n.multiply(six).subtract(si.multiply(sum(x))),n.multiply(sii).subtract(si.multiply(si)));
    }
    private static String summarize(Series s,Integer period){
        BigDecimal[] x=s.v,y=x.clone();Arrays.sort(y);int n=x.length;
        BigDecimal mean=roundDiv(sum(x),BigDecimal.valueOf(n)),med=median(y,0,n);
        BigDecimal sl=slope(x),delta=x[n-1].subtract(x[0]);
        int up=0,down=0,flat=0;for(int i=1;i<n;i++){int c=x[i].compareTo(x[i-1]);if(c>0)up++;else if(c<0)down++;else flat++;}
        StringBuilder r=new StringBuilder("\n\nSERI ").append(s.name).append(" (n=").append(n).append(")")
            .append("\nRata-rata: ").append(fmt(mean)).append("; median: ").append(fmt(med))
            .append("; min–maks: ").append(fmt(y[0])).append("–").append(fmt(y[n-1]))
            .append("\nPerubahan awal→akhir: ").append(fmt(delta)).append("; slope linear per interval: ").append(fmt(sl))
            .append("\nArah perubahan: naik ").append(up).append(", turun ").append(down).append(", tetap ").append(flat)
            .append("\nRata-rata 3 awal→3 akhir: ").append(fmt(roundDiv(sum(Arrays.copyOfRange(x,0,3)),BigDecimal.valueOf(3))))
            .append(" → ").append(fmt(roundDiv(sum(Arrays.copyOfRange(x,n-3,n)),BigDecimal.valueOf(3))));
        if(n<8)r.append("\nAnomali IQR: data belum cukup (min 8).");
        else{
            BigDecimal q1=median(y,0,n/2),q3=median(y,(n+1)/2,n),iqr=q3.subtract(q1);
            BigDecimal low=q1.subtract(iqr.multiply(ONE_HALF)),high=q3.add(iqr.multiply(ONE_HALF));
            List<String> out=new ArrayList<>();for(int i=0;i<n;i++)if(x[i].compareTo(low)<0||x[i].compareTo(high)>0)out.add("#"+(i+1)+"="+fmt(x[i]));
            r.append("\nAnomali potensial IQR (batas ").append(fmt(low)).append("–").append(fmt(high)).append("): ").append(out.isEmpty()?"tidak ada":String.join(", ",out));
            if(iqr.signum()==0)r.append(" (IQR nol; periksa data)");
        }
        if(period!=null){
            if(n<period*3)r.append("\nPola berulang lag ").append(period).append(": data kurang (min 3 siklus).");
            else r.append("\nAutokorelasi lag ").append(period).append(": ")
               .append(corr(Arrays.copyOfRange(x,0,n-period),Arrays.copyOfRange(x,period,n)))
               .append(" (indikasi deskriptif; bukan bukti musim).");
        }
        return r.toString();
    }
    private static String run(String q){
        if(!command(q)||q.length()>16000)throw new IllegalArgumentException("format/panjang input");
        String interval=null;Integer period=null;List<Series> series=new ArrayList<>();Set<String> seen=new HashSet<>();
        for(String line:q.trim().substring(5).trim().split("\\R")){
            line=line.trim();if(line.isEmpty())continue;
            if(line.startsWith("interval=")&&interval==null)interval=text(line.substring(9),40);
            else if(line.startsWith("periode=")&&period==null){
                String p=line.substring(8).trim();if(!p.matches("[0-9]{1,2}"))throw new IllegalArgumentException("periode 2–12");
                period=Integer.valueOf(p);if(period<2||period>12)throw new IllegalArgumentException("periode 2–12");
            }else if(line.startsWith("seri=")&&series.size()<5){
                String[] fields=line.substring(5).split("\\|",-1);if(fields.length!=2)throw new IllegalArgumentException("seri=nama|angka,angka,...");
                String name=text(fields[0],40);if(!seen.add(name.toLowerCase(Locale.ROOT)))throw new IllegalArgumentException("nama seri duplikat");
                BigDecimal[] values=parse(fields[1]);if(!series.isEmpty()&&values.length!=series.get(0).v.length)throw new IllegalArgumentException("panjang seri harus sama");
                series.add(new Series(name,values));
            }else throw new IllegalArgumentException("slot tidak dikenal, duplikat atau terlalu banyak");
        }
        if(interval==null||series.isEmpty())throw new IllegalArgumentException("interval dan seri wajib");
        StringBuilder r=new StringBuilder("Analisis pola deterministik · data pengguna, belum diverifikasi\nInterval: ").append(interval)
            .append(" (diasumsikan berjarak sama dan sejajar; tanpa data hilang).");
        for(Series s:series)r.append(summarize(s,period));
        if(series.size()>1){
            r.append("\n\nHUBUNGAN ANTARSERI (Pearson, pembulatan 4 desimal):");
            for(int i=0;i<series.size();i++)for(int j=i+1;j<series.size();j++){
                Series a=series.get(i),b=series.get(j);r.append("\n").append(a.name).append(" ↔ ").append(b.name).append(": ").append(corr(a.v,b.v));
            }
        }
        return r.append("\n\nEVALUASI: hasil deskriptif saja. Korelasi/tren bukan kausalitas, bukan uji signifikansi atau prediksi. Periksa konteks, perubahan pengukuran, faktor pengganggu dan bukti independen sebelum menyimpulkan.").toString();
    }
}
