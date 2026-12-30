package id.rusaai.ondevice;
public final class Privasi360Test {
    static int n;
    static void ok(boolean v,String label){if(!v)throw new AssertionError(label);n++;System.out.println("PASS PRIVASI360 "+label);}
    public static void main(String[] args){
        for(String v:new String[]{"@aset"," @ASET\nSKU","@aset foo","@aset\u00A0foo","＠ａｓｅｔ","sku,harga,modal,test","\uFEFFSKU,HARGA,MODAL,test","@a\u200Bset secret"})
            ok(Privasi360.privateComposer(v),"recognized protected composer");
        for(String v:new String[]{null,"","@asetku","@as","hello @aset","sku biasa","@hitung 2+3"})
            ok(!Privasi360.privateComposer(v),"ordinary draft retained");
        ok(Privasi360.secureWindow(false,false,true,""),"marketplace secure");
        ok(Privasi360.secureWindow(false,false,false,"@aset x"),"protected draft secure");
        ok(Privasi360.secureWindow(true,false,false,""),"temporary secure");
        ok(Privasi360.secureWindow(false,true,false,""),"locked secure");
        ok(!Privasi360.secureWindow(false,false,false,"hello"),"normal chat not forced secure");
        System.out.println("PRIVASI360 "+n+"/"+n+" PASS");
    }
}
