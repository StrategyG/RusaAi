package id.rusaai.ondevice;

/** Uses the exact pure Java Logic extracted from the unchanged 3.56 APK source. */
public final class A2aVpsClientIT {
    private static int count;
    private static void ok(boolean b,String label){if(!b)throw new AssertionError(label);count++;System.out.println("PASS APK client: "+label);}
    public static void main(String[] args){
        String base=System.getenv("RUSAAI_TEST_BASE"), key=System.getenv("RUSAAI_TEST_TOKEN");
        if(base==null||!base.startsWith("http://127.0.0.1:")||key==null)throw new IllegalArgumentException("disposable loopback only");
        String[] card=Logic.a2aCekAgent(base,key);
        ok("ok".equals(card[0])&&card[1].contains("RusaAi VPS A2A Mandiri"),"authenticated real card");
        ok(card[2].equals(base+"/a2a"),"same-origin endpoint");
        ok(!"ok".equals(Logic.a2aCekAgent(base,"invalid")[0]),"wrong bearer denied");
        String query="@proyek {\"nama\":\"Demo APK\",\"tujuan\":\"Rencana kerja\",\"batas\":100000,\"langkah\":[{\"nama\":\"Desain\",\"menit\":60,\"biaya\":50000},{\"nama\":\"Uji\",\"menit\":30,\"biaya\":20000}]}";
        String[] payload=Logic.payloadKeluar326(query,"[]","[]",Logic.aturanDefault(),query);
        String id=java.util.UUID.randomUUID().toString();
        String[] result=Logic.a2aKirimDanPantau(base,card[2],key,payload[0],id,20,50,()->false,null);
        ok("ok".equals(result[0])&&"completed".equals(result[3]),"SendMessage/GetTask actual completed");
        ok(result[4].contains("Rp70000")&&result[4].contains("Rp30000")&&result[4].contains("QC: 2/2"),"actual work artifact and independent check");
        ok(result[4].contains("belum dikerjakan"),"honest bounded scope");
        String[] dupe=Logic.a2aKirimDanPantau(base,card[2],key,payload[0],id,20,50,()->false,null);
        ok("ok".equals(dupe[0])&&dupe[2].equals(result[2]),"duplicate id same task");
        String[] denied=Logic.a2aKirimDanPantau(base,card[2],key,"jalankan terminal",java.util.UUID.randomUUID().toString(),20,50,()->false,null);
        ok("gagal".equals(denied[0])&&"input-required".equals(denied[3]),"free-form action not executed");
        String[] kill=Logic.a2aKirimDanPantau(base,card[2],key,payload[0],java.util.UUID.randomUUID().toString(),20,50,()->false,null,()->false);
        ok("gagal".equals(kill[0]),"existing client kill guard");
        String[] origin=Logic.a2aKirimDanPantau(base,"https://example.com/a2a",key,payload[0],id,20,50,()->false,null);
        ok("gagal".equals(origin[0]),"foreign origin blocked before network");
        System.out.println("RUSAAI 3.56 ACTUAL A2A CLIENT "+count+"/"+count+" PASS");
    }
}
