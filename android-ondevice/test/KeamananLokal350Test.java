package id.rusaai.ondevice;
import java.io.*;
public final class KeamananLokal350Test{
    static int n;
    static void ok(boolean x){if(!x)throw new AssertionError("uji "+(n+1));n++;}
    static String a(double r,boolean l,double s,double b,boolean c,double t,boolean e){return KeamananLokal350.alasan(r,l,s,b,c,t,e);}
    public static void main(String[] args)throws Exception{
        ok(a(1500,false,999,70,false,30,true).isEmpty());
        ok(!a(1500,false,999,70,false,45,true).isEmpty());
        ok(!a(1500,false,999,5,false,30,true).isEmpty());
        ok(a(1500,false,999,5,true,30,true).isEmpty());
        ok(!a(1500,true,999,80,true,30,false).isEmpty());
        ok(!a(255,false,999,80,true,30,false).isEmpty());
        ok(!a(1500,false,649,80,true,30,true).isEmpty());
        ok(a(1500,false,649,80,true,30,false).isEmpty());
        ok(a(-1,false,-1,-1,false,-1,true).isEmpty());
        byte[] b={1,2,3};ok(java.util.Arrays.equals(b,KeamananLokal350.bacaBatas(new ByteArrayInputStream(b),3)));
        try{KeamananLokal350.bacaBatas(new ByteArrayInputStream(b),2);throw new AssertionError("too large accepted");}catch(IOException e){n++;}
        ok(KeamananLokal350.manifestSama(b,b.clone()));
        ok(!KeamananLokal350.manifestSama(b,new byte[]{1,2,4}));
        ok(!KeamananLokal350.manifestSama(null,b));
        ok(!KeamananLokal350.manifestSama(new byte[0],new byte[0]));
        System.out.println("RESOURCE & RAG TRUST: "+n+"/"+n+" PASS");
    }
}
