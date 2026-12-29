package id.rusaai.ondevice;

import java.text.SimpleDateFormat;
import java.util.*;

/** Private local follow-ups, not model jobs, reminders, or cloud actions. */
final class TindakLanjut346 {
    static final String KEY="tindak_lanjut346";
    static final int LIMIT=200, MAX_TITLE=300;
    static final class Item {
        final String id, title, due, state;
        final long created, updated;
        Item(String id,String title,String due,String state,long created,long updated){
            if(id==null||!id.matches("[a-f0-9-]{36}")) throw new IllegalArgumentException("ID tidak sah");
            try{ if(!UUID.fromString(id).toString().equals(id)) throw new IllegalArgumentException(); }
            catch(Exception e){throw new IllegalArgumentException("ID tidak sah");}
            this.id=id;this.title=title(title);this.due=due(due);
            if(!Arrays.asList("todo","blocked","done").contains(state))
                throw new IllegalArgumentException("Status tidak sah");
            if(created<0||updated<created||updated>253402300799999L)throw new IllegalArgumentException("Waktu tidak sah");
            this.state=state;this.created=created;this.updated=updated;
        }
    }
    static String title(String value){
        if(value==null)throw new IllegalArgumentException("Tulis tindak lanjut");
        String t=value.trim();
        if(t.isEmpty()||t.length()>MAX_TITLE||t.matches("(?s).*\\p{Cntrl}.*"))
            throw new IllegalArgumentException("Judul wajib 1–300 karakter, satu baris");
        return t;
    }
    static String due(String value){
        if(value==null)throw new IllegalArgumentException("Tanggal tidak sah");
        String t=value.trim();if(t.isEmpty())return "";
        if(!t.matches("[0-9]{4}-[0-9]{2}-[0-9]{2}"))throw new IllegalArgumentException("Tanggal harus yyyy-MM-dd");
        SimpleDateFormat f=new SimpleDateFormat("yyyy-MM-dd",Locale.ROOT);f.setLenient(false);
        try{if(!f.format(f.parse(t)).equals(t))throw new IllegalArgumentException();}
        catch(Exception e){throw new IllegalArgumentException("Tanggal tidak sah");}
        return t;
    }
    private static long number(Map<?,?> m,String key){
        Object x=m.get(key);
        if(!(x instanceof Number))throw new IllegalArgumentException("Waktu rusak");
        double d=((Number)x).doubleValue();
        if(!Double.isFinite(d)||d<0||d>253402300799999L||d!=Math.rint(d))
            throw new IllegalArgumentException("Waktu rusak");
        return (long)d;
    }
    private static String str(Map<?,?> m,String key){
        Object x=m.get(key);if(!(x instanceof String))throw new IllegalArgumentException("Data rusak");
        return (String)x;
    }
    static List<Item> decode(String json){
        if(json==null||json.length()>300000)throw new IllegalArgumentException("Data tindak lanjut rusak");
        Object obj=Logic.parseJson(json);
        if(!(obj instanceof List)||((List<?>)obj).size()>LIMIT)throw new IllegalArgumentException("Data tindak lanjut rusak");
        List<Item> out=new ArrayList<>();Set<String> seen=new HashSet<>();
        for(Object x:(List<?>)obj){
            if(!(x instanceof Map))throw new IllegalArgumentException("Butir rusak");
            Map<?,?> m=(Map<?,?>)x;
            if(!m.keySet().equals(new HashSet<>(Arrays.asList("id","title","due","state","created","updated"))))
                throw new IllegalArgumentException("Skema tidak dikenal");
            Item e=new Item(str(m,"id"),str(m,"title"),str(m,"due"),str(m,"state"),number(m,"created"),number(m,"updated"));
            if(!seen.add(e.id))throw new IllegalArgumentException("ID ganda");
            out.add(e);
        }
        return out;
    }
    static String encode(List<Item> items){
        if(items==null||items.size()>LIMIT)throw new IllegalArgumentException("Batas 200 butir");
        List<Object> out=new ArrayList<>();Set<String> seen=new HashSet<>();
        for(Item e:items){
            if(e==null||!seen.add(e.id))throw new IllegalArgumentException("Butir rusak");
            Map<String,Object> m=new LinkedHashMap<>();
            m.put("id",e.id);m.put("title",e.title);m.put("due",e.due);m.put("state",e.state);
            m.put("created",e.created);m.put("updated",e.updated);out.add(m);
        }
        return Logic.stringifyJson(out);
    }
    static List<Item> add(List<Item> in,String id,String title,String due,long now){
        if(in.size()>=LIMIT)throw new IllegalArgumentException("Batas 200 butir tercapai; hapus yang tidak diperlukan");
        Item e=new Item(id,title,due,"todo",now,now);
        for(Item o:in){
            if(o.id.equals(id))throw new IllegalArgumentException("ID sudah ada");
            if(!"done".equals(o.state)&&o.title.equalsIgnoreCase(e.title)&&o.due.equals(e.due))
                throw new IllegalArgumentException("Tindak lanjut yang sama sudah tercatat");
        }
        List<Item> out=new ArrayList<>(in);out.add(e);return out;
    }
    static List<Item> edit(List<Item> in,String id,String title,String due,long now){
        List<Item> out=new ArrayList<>();boolean found=false;
        for(Item e:in){
            if(e.id.equals(id)){
                out.add(new Item(id,title,due,e.state,e.created,Math.max(now,e.updated)));found=true;
            }else out.add(e);
        }
        if(!found)throw new IllegalArgumentException("Butir tidak ditemukan");
        return out;
    }
    static List<Item> state(List<Item> in,String id,String wanted,long now){
        List<Item> out=new ArrayList<>();boolean found=false;
        for(Item e:in){
            if(e.id.equals(id)){
                out.add(wanted.equals(e.state)?e:new Item(id,e.title,e.due,wanted,e.created,Math.max(now,e.updated)));found=true;
            }else out.add(e);
        }
        if(!found)throw new IllegalArgumentException("Butir tidak ditemukan");
        return out;
    }
    static List<Item> remove(List<Item> in,String id){
        List<Item> out=new ArrayList<>();boolean found=false;
        for(Item e:in){if(e.id.equals(id))found=true;else out.add(e);}
        if(!found)throw new IllegalArgumentException("Butir tidak ditemukan");
        return out;
    }
    static List<Item> ordered(List<Item> in,String query){
        String q=query==null?"":query.trim().toLowerCase(Locale.ROOT);
        List<Item> out=new ArrayList<>();
        for(Item e:in)if(e.title.toLowerCase(Locale.ROOT).contains(q))out.add(e);
        out.sort((a,b)->{
            int done=Boolean.compare("done".equals(a.state),"done".equals(b.state));if(done!=0)return done;
            String ad=a.due.isEmpty()?"9999-12-31":a.due,bd=b.due.isEmpty()?"9999-12-31":b.due;
            int d=ad.compareTo(bd);return d==0?Long.compare(b.updated,a.updated):d;
        });
        return out;
    }
    static int[] count(List<Item> in){
        int[] r=new int[3];for(Item e:in)r["todo".equals(e.state)?0:"blocked".equals(e.state)?1:2]++;
        return r;
    }
    static String label(String state){
        return "done".equals(state)?"Selesai":"blocked".equals(state)?"Tertahan":"Belum selesai";
    }
    static boolean boleh(boolean temp,boolean locked,boolean destroyed){return !temp&&!locked&&!destroyed;}
    /** Explicit user commands only; never parse model output. */
    static String[] command(String q){
        String v=q==null?"":q.trim();
        if(v.equalsIgnoreCase("daftar tindak lanjut"))return new String[]{"list",""};
        int i=v.indexOf(':');
        if(i>=0&&v.substring(0,i).trim().equalsIgnoreCase("tindak lanjut"))
            return new String[]{"add",v.substring(i+1).trim()};
        return new String[]{"none",""};
    }
    static String excerpt(String text,int max){
        String t=text==null?"":text.trim().replaceAll("\\s+"," ");
        if(t.length()<=max)return t;
        int n=max-1;if(n>0&&Character.isHighSurrogate(t.charAt(n-1)))n--;
        return t.substring(0,n)+"…";
    }
    /** Extractive summary only, does not invent decisions. */
    static String summary(List<String[]> messages){
        int user=0,assistant=0;List<String[]> valid=new ArrayList<>();
        for(String[] m:messages){
            if(m==null||m.length<2||m[1]==null||m[1].trim().isEmpty())continue;
            if("user".equals(m[0]))user++;else if("asisten".equals(m[0]))assistant++;else continue;
            valid.add(m);
        }
        if(valid.isEmpty())return "Belum ada pesan dalam percakapan ini.";
        StringBuilder s=new StringBuilder("Pesan yang tercatat: "+user+" dari Anda, "+assistant+" dari RusaAi.\n\nCuplikan terbaru (bukan kesimpulan AI):");
        for(int i=Math.max(0,valid.size()-6);i<valid.size();i++){
            String[] m=valid.get(i);s.append("\n• ").append("user".equals(m[0])?"Anda: ":"RusaAi: ").append(excerpt(m[1],180));
        }
        return s.toString();
    }
    static String replyDraft(String role,String text){
        return "Balas pesan "+("user".equals(role)?"saya":"RusaAi")+":\n“"+excerpt(text,400)+"”\n\n";
    }
}
