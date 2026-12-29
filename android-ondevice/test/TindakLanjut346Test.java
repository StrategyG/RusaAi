package id.rusaai.ondevice;
import java.util.*;
public final class TindakLanjut346Test {
    static int n;
    static void check(boolean yes){if(!yes)throw new AssertionError("Test "+(n+1));n++;}
    static void bad(Runnable r){try{r.run();throw new AssertionError("Invalid accepted "+(n+1));}catch(IllegalArgumentException e){n++;}}
    public static void main(String[] args){
        String a="00000000-0000-0000-0000-000000000001",b="00000000-0000-0000-0000-000000000002";
        List<TindakLanjut346.Item> empty=TindakLanjut346.decode("[]");
        check(empty.isEmpty());
        List<TindakLanjut346.Item> one=TindakLanjut346.add(empty,a,"Hubungi tim","2030-02-28",1);
        check(empty.isEmpty()&&one.size()==1&&one.get(0).state.equals("todo"));
        check(TindakLanjut346.decode(TindakLanjut346.encode(one)).get(0).due.equals("2030-02-28"));
        bad(()->TindakLanjut346.add(one,b,"hubungi tim","2030-02-28",2));
        bad(()->TindakLanjut346.add(one,a,"Berbeda","",2));
        bad(()->TindakLanjut346.title(""));
        bad(()->TindakLanjut346.title("a\nb"));
        bad(()->TindakLanjut346.title(String.join("",Collections.nCopies(301,"x"))));
        bad(()->TindakLanjut346.due("2030-02-30"));
        bad(()->TindakLanjut346.due("30/02/2030"));
        check(TindakLanjut346.due("2032-02-29").equals("2032-02-29"));
        bad(()->TindakLanjut346.decode("{\"x\":1}"));
        bad(()->TindakLanjut346.decode("[{\"id\":\"bad\"}]"));
        bad(()->TindakLanjut346.decode("not-json"));
        bad(()->TindakLanjut346.add(empty,"invalid","A","",1));
        bad(()->TindakLanjut346.add(empty,a,"A","",-1));
        List<TindakLanjut346.Item> two=TindakLanjut346.add(one,b,"Beli catatan","2030-01-15",2);
        check(TindakLanjut346.ordered(two,"").get(0).id.equals(b));
        check(TindakLanjut346.ordered(two,"HUBUNGI").size()==1);
        List<TindakLanjut346.Item> done=TindakLanjut346.state(two,b,"done",3);
        check(TindakLanjut346.count(done)[0]==1&&TindakLanjut346.count(done)[2]==1);
        check(TindakLanjut346.state(done,b,"done",4).get(1).updated==3);
        check(TindakLanjut346.ordered(done,"").get(0).id.equals(a));
        bad(()->TindakLanjut346.state(two,b,"invalid",3));
        bad(()->TindakLanjut346.state(two,"none","done",3));
        List<TindakLanjut346.Item> blocked=TindakLanjut346.state(done,b,"blocked",4);
        check(TindakLanjut346.count(blocked)[1]==1);
        List<TindakLanjut346.Item> edit=TindakLanjut346.edit(blocked,a,"Hubungi tim baru","",5);
        check(edit.get(0).title.equals("Hubungi tim baru")&&edit.get(0).due.isEmpty()&&edit.get(0).created==1);
        check(TindakLanjut346.remove(edit,a).size()==1&&edit.size()==2);
        bad(()->TindakLanjut346.remove(edit,"none"));
        check(!TindakLanjut346.boleh(true,false,false)&&!TindakLanjut346.boleh(false,true,false)&&!TindakLanjut346.boleh(false,false,true));
        check(TindakLanjut346.boleh(false,false,false));
        check(TindakLanjut346.command("Tindak lanjut: uji")[0].equals("add"));
        check(TindakLanjut346.command("daftar tindak lanjut")[0].equals("list"));
        check(TindakLanjut346.command("tolong tindak lanjut: uji")[0].equals("none"));
        check(TindakLanjut346.summary(Collections.emptyList()).contains("Belum ada"));
        List<String[]> msg=new ArrayList<>();msg.add(new String[]{"user","Halo",""});msg.add(new String[]{"asisten","Apa kabar?",""});
        check(TindakLanjut346.summary(msg).contains("1 dari Anda, 1 dari RusaAi"));
        check(TindakLanjut346.summary(msg).contains("bukan kesimpulan AI"));
        check(TindakLanjut346.replyDraft("asisten","  Contoh\n pesan ").contains("“Contoh pesan”"));
        check(TindakLanjut346.replyDraft("user","A").endsWith("\n\n"));
        check(Logic.kunciSensitif330(TindakLanjut346.KEY));
        List<TindakLanjut346.Item> max=new ArrayList<>();for(int i=0;i<200;i++)max.add(new TindakLanjut346.Item(new UUID(0,i).toString(),"Tugas "+i,"","todo",0,0));
        bad(()->TindakLanjut346.add(max,a,"Tambah","",1));
        check(TindakLanjut346.decode(TindakLanjut346.encode(max)).size()==200);
        String corrupt=TindakLanjut346.encode(one).replace("\"todo\"","\"unknown\"");
        bad(()->TindakLanjut346.decode(corrupt));
        String[][] catalog=Logic.statusFiturDots346();
        check(catalog.length==25);
        Map<String,String> availability=new HashMap<>();for(String[] f:catalog)availability.put(f[0],f[1]);
        check("Ada sebagian".equals(availability.get("Agent latar paralel")));
        check("Belum tersedia".equals(availability.get("Komputer cloud + browser + ambil alih")));
        check("Belum tersedia".equals(availability.get("Integrasi 4000+ aplikasi")));
        check("Ada".equals(availability.get("Tindak lanjut pribadi")));
        check(!Logic.labelCakupan346().contains("100%")&&Logic.labelCakupan346().contains("belum terverifikasi"));
        System.out.println("TINDAK LANJUT 346: "+n+"/"+n+" PASS");
    }
}
