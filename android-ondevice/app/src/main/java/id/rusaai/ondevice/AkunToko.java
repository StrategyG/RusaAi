package id.rusaai.ondevice;

import java.io.*;
import java.text.Normalizer;
import java.util.*;

/** Local bookkeeping only. Never holds platform credentials or an active login.
 * One encrypted record in the existing account vault. No network, AI, clipboard or analytics. */
final class AkunToko {
    static final String KEY="buku_akun_toko_1";
    static final int MAX_STORES=12, MAX_ACCOUNTS=48, MAX_PEOPLE=5;
    static final String[] ROLES={"Pemilik","Admin","Operator","Editor","Analis","Hanya lihat"};
    static final int[] DAYS={1,3,7,14,30,90};
    static final long DAY=86400000L;
    private static final int V1=0x41543101;
    private static final long MAX_TIME=253402300799999L;
    final List<Store> stores;
    static boolean command(String text){
        if(text==null)return false;
        String x=Normalizer.normalize(text,Normalizer.Form.NFKC).replaceAll("\\p{Cf}","").trim().toLowerCase(Locale.ROOT);
        return x.matches("(?s)@(akun|toko|akses)(?:[\\s\\p{Z}:].*)?");
    }
    static final class Bad extends IllegalArgumentException {
        Bad(String reason){ super(reason); }
    }
    private static void require(boolean ok,String reason){if(!ok)throw new Bad(reason);}
    private static String clean(String s,int cap){
        require(s!=null&&s.length()<=cap*2,"Nama tidak valid.");
        String x=Normalizer.normalize(s,Normalizer.Form.NFKC).trim().replaceAll(" +"," ");
        require(x.length()>=2&&x.length()<=cap&&x.matches("[\\p{L}0-9][\\p{L}\\p{M}0-9 .&'()_-]*")
                &&x.matches(".*\\p{L}.*")&&!x.matches(".*\\d{5,}.*")&&x.replaceAll("\\D","").length()<6
                &&!x.toLowerCase(Locale.ROOT).matches(".*\\b(otp|pin|pass|password|passwd|sandi|token|nik|kode|rekening|secret|kunci|cookie|cvv|api)\\b.*"),
                "Pakai nama singkat, bukan sandi, data identitas atau nomor.");
        return x;
    }
    private static String id(String s){
        require(s!=null&&s.matches("[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}"),"ID tidak valid.");
        return s;
    }
    static String fresh(){return UUID.randomUUID().toString();}
    static Kanal361.Channel channel(String c){
        for(Kanal361.Channel v:Kanal361.ALL)if(v.id.equals(c))return v;
        throw new Bad("Platform tidak dikenal.");
    }
    private static String fold(String s){return s.toLowerCase(Locale.ROOT);}
    private static <T> List<T> copy(List<T> x){
        return Collections.unmodifiableList(new ArrayList<>(x));
    }
    static final class Holder {
        final String alias; final int role;
        Holder(String name,int r){
            alias=clean(name,36);
            require(r>=0&&r<ROLES.length,"Pilih peran yang tersedia.");role=r;
        }
        public int hashCode(){return Objects.hash(alias,role);}
        public boolean equals(Object v){
            return v instanceof Holder&&alias.equals(((Holder)v).alias)&&role==((Holder)v).role;
        }
    }
    static final class Account {
        final String key,platform,alias;
        final int status,days;
        final long checked,updated;
        final List<Holder> holders;
        private Account(String k,String ch,String name,int state,int period,long when,long edit,List<Holder> persons){
            key=id(k);platform=channel(ch).id;alias=clean(name,48);
            require(state>=0&&state<Kanal361.STATUS.length,"Status tidak dikenal.");
            boolean allowed=false;for(int d:DAYS)if(period==d)allowed=true;
            require(allowed,"Jadwal periksa tidak valid.");
            require(when>=0&&edit>0&&edit<=MAX_TIME&&when<=edit&&!(state==0&&when!=0),"Waktu pemeriksaan tidak valid.");
            require(persons!=null&&persons.size()<=MAX_PEOPLE,"Maksimal 5 pemegang akses.");
            require(state!=5||persons.isEmpty(),"Akun belum ada. Kosongkan pemegang akses.");
            Set<String> seen=new HashSet<>();
            for(Holder h:persons)require(h!=null&&seen.add(fold(h.alias)),"Nama pemegang akses tidak boleh sama.");
            status=state;days=period;checked=when;updated=edit;holders=copy(persons);
        }
        static Account save(Account prior,String channel,String label,int state,int days,List<Holder> who,boolean reviewed,long now){
            require(prior==null||prior.platform.equals(channel),"Platform tidak boleh berpindah.");
            require(!reviewed||state!=0,"Pilih status selain Belum diperiksa.");
            String n=clean(label,48);
            boolean same=prior!=null&&prior.alias.equals(n)&&prior.status==state&&prior.holders.equals(who);
            long checked=reviewed?now:(same?prior.checked:0);
            return new Account(prior==null?fresh():prior.key,channel,n,state,days,checked,now,who);
        }
        long deadline(){return checked==0?0:checked+days*DAY;}
        boolean clockProblem(long now){return now<updated||now>MAX_TIME;}
        boolean due(long now){return checked==0||clockProblem(now)||now>=deadline();}
        String reason(long now){
            if(clockProblem(now))return "Periksa waktu HP";
            if(checked==0)return "Belum dikonfirmasi";
            if(due(now))return "Waktunya periksa";
            return "Sudah dicatat";
        }
        String action(long now){
            if(clockProblem(now))return "Periksa jam HP sebelum mengonfirmasi ulang.";
            String step=Kanal361.plan(status).instruction;
            if((status==1||status==4)&&holders.isEmpty())step+=" Catat siapa yang memiliki akses.";
            if(due(now))return step+" Konfirmasi setelah memeriksa langsung.";
            return step;
        }
    }
    static final class Store {
        final String key,name,email,site;final List<Account> accounts;
        Store(String k,String title,String mail,String web,List<Account> data){
            key=id(k);name=clean(title,58);
            require(mail!=null&&web!=null,"Profil tidak lengkap.");
            try{
                Profil361.encode("Nama Usaha",mail.isEmpty()?"contoh@example.org":mail,web);
            }catch(Exception e){throw new Bad("Periksa email atau alamat situs. Gunakan https:// tanpa jalur.");}
            email=mail;site=web;
            require(data!=null&&data.size()<=MAX_ACCOUNTS,"Maksimal 48 akun per toko.");
            Set<String> ids=new HashSet<>(),labels=new HashSet<>();
            for(Account a:data){
                require(a!=null&&ids.add(a.key),"Duplikasi ID.");
                require(labels.add(a.platform+":"+fold(a.alias)),"Nama akun di platform ini sudah dipakai.");
            }
            accounts=copy(data);
        }
        Store profile(String n,String m,String w){return new Store(key,n,m,w,accounts);}
        Account account(String k){
            for(Account a:accounts)if(a.key.equals(k))return a;
            throw new Bad("Akun tidak berada di toko ini.");
        }
        Store replace(Account old,Account next){
            require(old!=null||next!=null,"Pilih akun.");
            List<Account> data=new ArrayList<>(accounts);
            if(old==null)data.add(next);
            else{
                require(account(old.key)==old,"Catatan telah berubah.");
                int pos=data.indexOf(old);
                if(next==null)data.remove(pos);
                else{require(old.key.equals(next.key)&&old.platform.equals(next.platform),"ID berubah.");data.set(pos,next);}
            }
            return new Store(key,name,email,site,data);
        }
        int due(long now){int n=0;for(Account a:accounts)if(a.due(now))n++;return n;}
        List<Account> order(long now){
            List<Account> sorted=new ArrayList<>(accounts);
            Collections.sort(sorted,(a,b)->{
                if(a.due(now)!=b.due(now))return a.due(now)?-1:1;
                return Long.compare(a.deadline(),b.deadline());
            });
            return sorted;
        }
    }
    AkunToko(){stores=Collections.emptyList();}
    private AkunToko(List<Store> list){
        require(list.size()<=MAX_STORES,"Maksimal 12 toko.");
        Set<String> ids=new HashSet<>(),names=new HashSet<>();
        for(Store s:list){
            require(s!=null&&ids.add(s.key)&&names.add(fold(s.name)),"Nama toko sudah digunakan.");
            for(Account a:s.accounts)require(ids.add(a.key),"ID akun tidak unik.");
        }
        stores=copy(list);
    }
    Store get(String key){
        for(Store s:stores)if(s.key.equals(key))return s;
        throw new Bad("Toko tidak ditemukan.");
    }
    AkunToko replace(Store old,Store next){
        List<Store> data=new ArrayList<>(stores);
        if(old==null){require(next!=null&&next.accounts.isEmpty(),"Toko baru harus kosong.");data.add(next);}
        else{
            require(get(old.key)==old,"Data toko sudah berubah.");
            if(next==null)data.remove(old);
            else{
                require(old.key.equals(next.key),"Toko tidak cocok.");
                for(Account a:next.accounts)for(Store s:stores)if(s!=old)
                    for(Account b:s.accounts)require(!b.key.equals(a.key),"Tidak boleh memindah akun antar toko.");
                data.set(data.indexOf(old),next);
            }
        }
        return new AkunToko(data);
    }
    int due(long now){int n=0;for(Store s:stores)n+=s.due(now);return n;}
    private String pack()throws IOException{
        ByteArrayOutputStream bytes=new ByteArrayOutputStream();
        try(DataOutputStream o=new DataOutputStream(bytes)){
            o.writeInt(V1);o.writeByte(stores.size());
            for(Store s:stores){
                o.writeUTF(s.key);o.writeUTF(s.name);o.writeUTF(s.email);o.writeUTF(s.site);
                o.writeByte(s.accounts.size());
                for(Account a:s.accounts){
                    o.writeUTF(a.key);o.writeUTF(a.platform);o.writeUTF(a.alias);o.writeByte(a.status);
                    o.writeByte(a.days);o.writeLong(a.checked);o.writeLong(a.updated);o.writeByte(a.holders.size());
                    for(Holder h:a.holders){o.writeUTF(h.alias);o.writeByte(h.role);}
                }
            }
        }
        require(bytes.size()<=320000,"Buku penuh. Kurangi catatan.");
        return Base64.getEncoder().encodeToString(bytes.toByteArray());
    }
    private static AkunToko unpack(String raw)throws IOException{
        require(raw!=null&&raw.length()<=430000,"Data terlalu besar.");
        try(DataInputStream in=new DataInputStream(new ByteArrayInputStream(Base64.getDecoder().decode(raw)))){
            require(in.readInt()==V1,"Versi data tidak sesuai.");
            int sz=in.readUnsignedByte();require(sz<=MAX_STORES,"Jumlah toko tidak sesuai.");
            List<Store> list=new ArrayList<>();
            for(int i=0;i<sz;i++){
                String key=in.readUTF(),n=in.readUTF(),mail=in.readUTF(),url=in.readUTF();
                int cnt=in.readUnsignedByte();require(cnt<=MAX_ACCOUNTS,"Jumlah akun tidak sesuai.");
                List<Account> rows=new ArrayList<>();
                for(int j=0;j<cnt;j++){
                    String id=in.readUTF(),platform=in.readUTF(),name=in.readUTF();
                    int status=in.readUnsignedByte(),days=in.readUnsignedByte();
                    long checked=in.readLong(),updated=in.readLong();
                    int h=in.readUnsignedByte();require(h<=MAX_PEOPLE,"Jumlah akses tidak sesuai.");
                    List<Holder> who=new ArrayList<>();
                    for(int k=0;k<h;k++)who.add(new Holder(in.readUTF(),in.readUnsignedByte()));
                    rows.add(new Account(id,platform,name,status,days,checked,updated,who));
                }
                list.add(new Store(key,n,mail,url,rows));
            }
            require(in.read()==-1,"Data tambahan tidak dikenal.");
            AkunToko out=new AkunToko(list);
            require(raw.equals(out.pack()),"Format tidak sesuai.");return out;
        }
    }
    String seal(byte[] key)throws Exception{
        if(key==null||key.length!=32)throw new IllegalStateException();
        return Logic.enkripsi330(key,KEY,pack());
    }
    static AkunToko open(byte[] key,String raw)throws Exception{
        if(key==null||key.length!=32||raw==null||raw.length()>600000||!Logic.terenkripsi330(raw))throw new IllegalStateException();
        return unpack(Logic.dekripsi330(key,KEY,raw));
    }
    static String prepare(byte[] dek,String expected,String current,AkunToko next)throws Exception{
        if(next==null||!Objects.equals(expected,current))throw new IllegalStateException();
        if(current!=null)open(dek,current);
        String enc=next.seal(dek);
        if(!next.pack().equals(open(dek,enc).pack()))throw new IllegalStateException();
        return enc;
    }
}
