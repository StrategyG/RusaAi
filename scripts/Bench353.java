package id.rusaai.ondevice;
public class Bench353 {
    public static void main(String[] args){
        String q="@margin modal=50000 harga=100000 qty=2 diskon=10 pajak=11";
        long t=System.nanoTime();
        for(int i=0;i<20000;i++){
            Deterministik353.Result r=Deterministik353.route(q);
            if(!r.ok||!r.text.contains("Margin: 44.44%"))throw new AssertionError("bad margin");
        }
        double seconds=(System.nanoTime()-t)/1e9;
        System.out.printf(java.util.Locale.ROOT,"20000/20000 exact margin calculations, %.3f s, %.0f ops/s, max Java heap %d MiB%n",seconds,20000/seconds,Runtime.getRuntime().maxMemory()/1048576);
    }
}
