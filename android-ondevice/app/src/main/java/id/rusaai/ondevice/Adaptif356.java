package id.rusaai.ondevice;

import java.util.Locale;
import java.util.Arrays;
import java.util.regex.Pattern;

/** Privacy-preserving bounded policy. No prompt, answer, identifier or timestamp is kept. */
public final class Adaptif356 {
    private Adaptif356() {}
    public static final String KEY = "adaptif356";
    private static final String[] KATEGORI = {"umum","belajar","kerja","analisis","kreatif","teknis"};
    private static final String[] LABEL = {"Umum","Belajar","Kerja","Analisis","Kreatif","Teknis"};
    private static final Pattern[] CUES = {
        Pattern.compile("^(apa kabar|halo|hai|terima kasih)(\\b|[!?.,])"),
        Pattern.compile("^(jelaskan|ajari|ajarkan|belajar|apa itu|tutorial)\\b"),
        Pattern.compile("^(buat laporan|buat rencana|susun laporan|susun rencana|buat jadwal|rencana kerja|buat proposal|susun proposal)\\b"),
        Pattern.compile("^(analisis|analisa|evaluasi|bandingkan|audit|kritik|tinjau risiko|@holistik|@analisis|@evaluasi)\\b"),
        Pattern.compile("^(buat cerita|tulis cerita|buat puisi|tulis puisi|buat ide|ide kreatif|buat konsep)\\b"),
        Pattern.compile("^(debug|perbaiki kode|buat kode|tulis kode|uji kode|jelaskan kode|buat program|perbaiki bug)\\b")
    };
    private static final Pattern SHORT = Pattern.compile("^(jawab singkat|jawab ringkas|secara singkat|ringkas saja)\\b");
    private static final Pattern LONG = Pattern.compile("^(jawab rinci|jawab detail|jelaskan secara rinci|jelaskan secara detail|uraikan langkah demi langkah)\\b");
    private static final String[] LENGTHS = {"singkat","sedang","rinci"};
    private static final String[] POWERS = {"ringan","seimbang","mendalam"};

    public static final class State {
        public final boolean enabled;
        private final int[] votes;
        private State(boolean enabled, int[] votes) { this.enabled=enabled; this.votes=votes.clone(); }
        public int score(int category) {
            if(category<0||category>=votes.length) throw new IllegalArgumentException("kategori");
            return votes[category];
        }
        public State feedback(int category, int direction) {
            if(!enabled || category<=0 || category>=votes.length || direction< -1 || direction>1)
                throw new IllegalArgumentException("umpan balik");
            int[] result=votes.clone();
            // Opposing feedback cancels one step; OK decays toward neutral.
            result[category]=direction==0 ? result[category]-Integer.signum(result[category])
                : Math.max(-3,Math.min(3,result[category]+direction));
            return new State(enabled,result);
        }
        public String encode() {
            StringBuilder b=new StringBuilder(enabled?"1|1":"1|0");
            for(int n:votes)b.append('|').append(n);
            return b.toString();
        }
    }
    public static State reset(boolean enabled) { return new State(enabled,new int[KATEGORI.length]); }
    public static State parse(String raw) {
        if(raw==null||raw.isEmpty())return reset(false);
        if(raw.length()>40 || !raw.matches("1\\|[01](\\|-?[0-3]){6}"))throw new IllegalArgumentException("skema");
        String[] parts=raw.split("\\|",-1);
        int[] v=new int[KATEGORI.length];for(int i=0;i<v.length;i++)v[i]=Integer.parseInt(parts[i+2]);
        boolean enabled=parts[1].equals("1");
        if(raw.contains("|-0") || v[0]!=0 || (!enabled && !Arrays.equals(v,new int[v.length])))throw new IllegalArgumentException("state");
        return new State(enabled,v);
    }
    private static int index(String[] values,String v) {
        for(int i=0;i<values.length;i++)if(values[i].equals(v))return i;
        throw new IllegalArgumentException("pengaturan");
    }
    public static boolean boleh(boolean temporary, boolean locked, String profile, String memory, boolean nextTemporary) {
        return !temporary&&!locked&&!nextTemporary&&!"rahasia".equals(profile)&&!"mati".equals(memory);
    }
    public static String nama(int category) { return LABEL[category]; }
    private static String norm(String text) {
        if(text==null||text.length()>4000)return "";
        return text.trim().toLowerCase(Locale.ROOT).replaceAll("\\s+"," ");
    }
    public static final class Decision {
        public final int category;
        public final String length,power,reason;
        public final boolean active,feedback,offerColab;
        private Decision(int category,String length,String power,String reason,boolean active,boolean feedback,boolean offerColab) {
            this.category=category;this.length=length;this.power=power;this.reason=reason;
            this.active=active;this.feedback=feedback;this.offerColab=offerColab;
        }
        public String label() {
            return "Adaptif: "+nama(category)+" · "+length+" · "+power+" · "+reason
                +(offerColab?" · Colab interaktif opsional; tidak dikirim otomatis":"");
        }
    }
    /** Existing hard guards/explicit commands precede this policy. Power may ONLY decrease.
     *  No route, permission, profile, memory, network or action changes are returned. */
    public static Decision decide(State state,boolean allowed,String text,String baseLength,String effectivePower) {
        int base=index(LENGTHS,baseLength),limit=index(POWERS,effectivePower);
        if(!allowed||state==null||!state.enabled)
            return new Decision(0,baseLength,effectivePower,"nonaktif atau privat",false,false,false);
        String q=norm(text);
        if(q.isEmpty()||q.startsWith("@")||Deterministik353.critical(q))
            return new Decision(0,baseLength,effectivePower,"perintah, data terbatas atau kritis: aturan tetap",false,false,false);
        boolean shortAsk=SHORT.matcher(q).find(),longAsk=LONG.matcher(q).find();
        int cat=0,count=0;
        for(int i=1;i<CUES.length;i++)if(CUES[i].matcher(q).find()){cat=i;count++;}
        if(count!=1)cat=0;
        int desired=base;
        String reason="kebutuhan tidak jelas; mengikuti pilihan";
        if(cat!=0){
            desired=(cat==1||cat==3||cat==5)?2:1;
            int score=state.score(cat);
            if(Math.abs(score)>=2){desired=Math.max(0,Math.min(2,desired+Integer.signum(score)));reason="preferensi dari umpan balik";}
            else reason="petunjuk awal tugas";
        }
        if(shortAsk!=longAsk){desired=shortAsk?0:2;reason="permintaan panjang eksplisit";}
        // Respect effective device cap even on weak HP; do not increase power.
        boolean recognized=cat!=0||shortAsk!=longAsk;
        if(recognized && desired>limit){desired=limit;reason+="; dibatasi kekuatan efektif";}
        int power=limit;
        if(recognized && desired==0)power=0;
        return new Decision(cat,LENGTHS[desired],POWERS[power],reason,true,
            cat!=0&&!shortAsk&&!longAsk,cat==3||cat==5);
    }
}
