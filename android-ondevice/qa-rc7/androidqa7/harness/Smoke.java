package dev.rusaui.restartseven;
import android.app.*;
import android.os.*;
import android.view.accessibility.*;
import android.view.*;
import java.util.*;
public class Smoke extends Instrumentation {
  static final String PKG="id.rusaai.ondevice.bisnis.rc160g", BOX="Kotak tulis pesan";
  String mode; UiAutomation ui; int count=0;
  @Override public void onCreate(Bundle args) {super.onCreate(args);mode=args.getString("flow","all");start();}
  void out(String line){Bundle b=new Bundle();b.putString("stream","\n"+line+"\n");sendStatus(1,b);}
  void pass(String label){count++;out("OK "+count+" | "+label);}
  static String s(CharSequence t){return t==null?"":t.toString();}
  static void nap(long n){SystemClock.sleep(n);}
  void list(AccessibilityNodeInfo root,List<AccessibilityNodeInfo> items,int d) {
    if(root==null||d>32||items.size()>500)return;
    items.add(root);for(int i=0;i<root.getChildCount();i++)list(root.getChild(i),items,d+1);
  }
  List<AccessibilityNodeInfo> tree(){
    List<AccessibilityNodeInfo> items=new ArrayList<>();AccessibilityNodeInfo a=ui.getRootInActiveWindow();
    if(a!=null && PKG.equals(s(a.getPackageName()))){a.refresh();list(a,items,0);}
    return items;
  }
  String shown(){
    StringBuilder t=new StringBuilder();for(AccessibilityNodeInfo v:tree()) t.append(s(v.getText())).append(" ").append(s(v.getContentDescription())).append(" | ");return t.toString();
  }
  AccessibilityNodeInfo node(String name){
    for(AccessibilityNodeInfo v:tree())if(s(v.getContentDescription()).equalsIgnoreCase(name)||s(v.getText()).equalsIgnoreCase(name))return v;
    return null;
  }
  void scroll(int n){
    for(AccessibilityNodeInfo v:tree())if(v.isScrollable()){
      if(v.performAction((n%4)<2 ? AccessibilityNodeInfo.ACTION_SCROLL_FORWARD:AccessibilityNodeInfo.ACTION_SCROLL_BACKWARD)){nap(600);return;}
    }
    if(n%3==2){try{android.accessibilityservice.AccessibilityServiceInfo cfg=ui.getServiceInfo();cfg.flags|=android.accessibilityservice.AccessibilityServiceInfo.FLAG_RETRIEVE_INTERACTIVE_WINDOWS;ui.setServiceInfo(cfg);nap(300);}catch(Exception ignored){}}
  }
  AccessibilityNodeInfo waitFor(String name,long ms){
    long limit=SystemClock.uptimeMillis()+ms;int n=0;
    do{AccessibilityNodeInfo v=node(name); if(v!=null)return v;if(n++>1)scroll(n-3);nap(550);}while(SystemClock.uptimeMillis()<limit);
    throw new AssertionError("control: "+name);
  }
  void expect(String text){
    long limit=SystemClock.uptimeMillis()+25000;int n=0;
    do{if(shown().toLowerCase(Locale.ROOT).contains(text.toLowerCase(Locale.ROOT)))return;if(n++>1)scroll(n-3);nap(500);}while(SystemClock.uptimeMillis()<limit);throw new AssertionError("missing: "+text);
  }
  void set(AccessibilityNodeInfo e,String text){
    if(!e.isEditable())throw new AssertionError("read-only");
    Bundle b=new Bundle();b.putCharSequence(AccessibilityNodeInfo.ACTION_ARGUMENT_SET_TEXT_CHARSEQUENCE,text);
    if(!e.performAction(AccessibilityNodeInfo.ACTION_SET_TEXT,b))throw new AssertionError("set text");
    nap(720);
  }
  void tap(String name){
    AccessibilityNodeInfo v=waitFor(name,40000);
    if(!v.isVisibleToUser()){v.performAction(AccessibilityNodeInfo.AccessibilityAction.ACTION_SHOW_ON_SCREEN.getId());nap(700);v=waitFor(name,9000);}
    while(v!=null&&!v.isClickable())v=v.getParent();
    if(v==null||!v.isEnabled()||!v.performAction(AccessibilityNodeInfo.ACTION_CLICK))throw new AssertionError("button: "+name);
    nap(1700);try{ui.waitForIdle(450,2800);}catch(Exception ignored){}
  }
  void chat(){
    if(node(BOX)==null)tap("Buka Chat");
    waitFor(BOX,20000);
  }
  void send(String text){
    chat();set(waitFor(BOX,12000),text);
    if(!text.equals(s(waitFor(BOX,10000).getText())))throw new AssertionError("composer changed command");
    tap("Kirim");
  }
  void calc(){send("@hitung 123+456");expect("579");pass("123+456 = 579");}
  void put(String field,String data){set(waitFor(field,30000),data);}
  void tile(String start){
    long t=SystemClock.uptimeMillis()+22000;
    do{
      for(AccessibilityNodeInfo v:tree()){
        if(s(v.getContentDescription()).startsWith(start+". ")&&v.isClickable()){
          if(!v.performAction(AccessibilityNodeInfo.ACTION_CLICK))throw new AssertionError("select store row");nap(1200);return;
        }
      }nap(600);
    }while(SystemClock.uptimeMillis()<t);
    throw new AssertionError("row "+start);
  }
  void setup(){
    waitFor(BOX,45000);
    send("@akun");expect("Brankas wajib");pass("vault required before data entry");
    tap("Buka brankas");waitFor("Buat akun lokal & enkripsi data",35000);
    String localFixture=demo();
    put("Nama akun (mis. nama Anda)","Pemilik Uji");
    put("Kata sandi baru (min. 8 karakter)",localFixture);
    put("Ulangi kata sandi",localFixture);
    tap("Buat akun lokal & enkripsi data");tap("Saya paham, buat akun");
    waitFor("Sudah saya simpan di tempat aman",330000);
    // Disposable emulator fixture only. No recovery code or password is logged.
    tap("Sudah saya simpan di tempat aman");tap("Selesai");
    waitFor("Tambah toko",30000);expect("Mulai dengan satu toko");
    if(node("Buka RusaAi")!=null)throw new AssertionError("unexpected lock after setup");
    pass("local test vault created");
  }
  void makeStore(String name){
    tap("Tambah toko");put("Nama toko",name);tap("Simpan toko");expect("Tambah akun");
    expect(name);pass("store created");
  }
  void addAccount(String state,boolean staff){
    if(!"saveFirst".equals(mode)){
    if(!"resumeFirst".equals(mode)){tap("Tambah akun");tap("Marketplace dan affiliate");tap("Shopee Affiliate");
    put("Nama pembeda akun","Etalase");tap("Status: Belum diperiksa");tap(state);}else expect("Status: "+state);
    if(staff){
      tap("Tambah pemegang akses");put("Nama panggilan","Nara");tap("Pilih peran");tap("Admin");
    }
    }
    tap("Simpan akun");expect("Konfirmasi pemeriksaan");
    expect(state);expect("Belum dikonfirmasi");
    if(staff)expect("Nara · Admin");else if(shown().contains("Nara"))throw new AssertionError("holder leak");
    pass("account, role and state");
  }
  void first(){
    if("first".equals(mode)||"pair".equals(mode))makeStore("Toko Langit");addAccount("Menunggu verifikasi",true);
    expect("Jangan ajukan ulang");pass("no duplicate registration advice");
    tap("Konfirmasi pemeriksaan");tap("Sudah saya cek");expect("Sudah dicatat");
    tap("Kembali ke toko");expect("0 perlu diperiksa");tap("Semua toko");
    pass("review recorded");
  }
  void second(){
    makeStore("Toko Bumi");addAccount("Perlu akses admin",false);expect("Minta peran");
    if(shown().contains("Langit")||shown().contains("Menunggu verifikasi"))throw new AssertionError("wrong store");
    pass("same platform and alias isolated");
    tap("Kembali ke toko");tap("Semua toko");expect("Perlu diperiksa · 1");
    tile("Perlu diperiksa · 1");expect("Toko Bumi");if(shown().contains("Langit"))throw new AssertionError("review isolation");
    pass("review queue only lists unchecked store");
    tap("Semua toko");tile("Toko Langit");tile("Shopee Affiliate · Etalase");expect("Nara · Admin");expect("Menunggu verifikasi");
    tap("Hapus catatan akun");tap("Batal");expect("Nara · Admin");
    pass("return to first and cancel delete");
    tap("Kembali ke toko");tap("Semua toko");
  }
  void verify(){
    waitFor("Tambah toko",30000);expect("Toko Langit");expect("Toko Bumi");
    tile("Toko Bumi");tile("Shopee Affiliate · Etalase");expect("Perlu akses admin");
    if(shown().contains("Nara"))throw new AssertionError("unexpected staff");
    pass("reopened account from local vault");
  }
  // Fixed synthetic fixture solely for this disposable emulator, not a human secret.
  String demo(){return "Example7!"+UUID.nameUUIDFromBytes(("rc7-cold-test-"+Build.FINGERPRINT).getBytes(java.nio.charset.StandardCharsets.UTF_8));}
  void protectedScreen(){
    waitFor("Buka RusaAi",65000);expect("RusaAi terkunci");
    String s=shown();
    for(String sample:new String[]{"Toko Langit","Toko Bumi","Etalase","Nara","Menunggu verifikasi","Perlu akses admin"})if(s.contains(sample))throw new AssertionError("demo row shown while locked");
    pass("cold start requires unlock; no store entries on lock screen");
  }
  void unlock(){
    protectedScreen();put("Kata sandi akun lokal",demo());tap("Buka RusaAi");
    long end=SystemClock.uptimeMillis()+330000;
    while(node("Buka RusaAi")!=null&&SystemClock.uptimeMillis()<end)nap(1000);
    if(node("Buka RusaAi")!=null)throw new AssertionError("did not unlock");
    waitFor(BOX,40000);pass("owner opens synthetic vault after process restart");
  }
  void reopen(){
    send("@akun");waitFor("Tambah toko",30000);expect("Toko Langit");expect("Toko Bumi");
    expect("Perlu diperiksa · 1");tile("Toko Langit");tile("Shopee Affiliate · Etalase");
    expect("Menunggu verifikasi");expect("Nara · Admin");expect("Sudah dicatat");
    if(shown().contains("Toko Bumi"))throw new AssertionError("wrong name after reopen");
    pass("review and staff survived process restart in store A");
    tap("Kembali ke toko");tap("Semua toko");verify();
    pass("store B still has independent status after process restart");
  }
  void onReturn(){
    waitFor("Tambah toko",35000);expect("Toko Langit");expect("Toko Bumi");
    if(shown().contains("Sementara Uji"))throw new AssertionError("unsaved draft remained");
    pass("resuming never commits unfinished edits");
    tile("Toko Langit");tile("Shopee Affiliate · Etalase");expect("Nara · Admin");expect("Sudah dicatat");
    pass("original record preserved after backgrounding");
  }
  void startDraft(){
    tap("Kembali ke toko");tap("Semua toko");tile("Toko Langit");
    tap("Ubah profil toko");put("Nama toko","Sementara Uji");expect("Sementara Uji");
    pass("entered an unsaved draft");
  }
  void editRole(){
    tap("Ubah akun dan akses");tap("Admin");tap("Editor");tap("Simpan akun");expect("Nara · Editor");
    expect("Belum dikonfirmasi");
    if(shown().contains("Nara · Admin"))throw new AssertionError("old role remained");
    pass("role changed; previous review cleared");
    tap("Kembali ke toko");tap("Semua toko");expect("Perlu diperiksa · 2");pass("review count correct after role edit");
  }
  void checkEdit(){
    send("@akun");expect("Perlu diperiksa · 2");tile("Toko Langit");tile("Shopee Affiliate · Etalase");
    expect("Nara · Editor");expect("Belum dikonfirmasi");pass("new role retained after restart");
    tap("Hapus catatan akun");tap("Hapus catatan");expect("Belum ada akun");pass("confirmed deletion restricted to account in A");
    tap("Semua toko");expect("Perlu diperiksa · 1");verify();
  }
  void drive(){
    send("https://drive.google.com/drive/folders/UjiContoh_1-70");
    expect("Folder belum dibaca");waitFor("Baca daftar PDF di Drive",9000);pass("Drive folder review, not calculator");
    AccessibilityNodeInfo edit=null;
    for(AccessibilityNodeInfo v:tree())if(v.isEditable()&&s(v.getText()).contains("UjiContoh"))edit=v;
    if(edit==null)throw new AssertionError("review field");
    set(edit,"https://drive.google.com/drive/folders/UjiBaru_45678");
    expect("Tautan berubah");if(node("Baca daftar PDF di Drive")!=null||shown().contains("UjiContoh"))throw new AssertionError("stale review");
    pass("old confirmation invalidated");
    tap("Tinjau tautan");waitFor("Baca daftar PDF di Drive",9000);
    if(!shown().contains("UjiBaru_45678")||shown().contains("UjiContoh"))throw new AssertionError("wrong address");
    pass("new address reviewed, no request button pressed");
    chat();send("@pustaka kabarxyz");expect("Tidak ada kutipan");pass("empty library returns no matches");
    chat();
  }
  void margin(){
    send("@presisi Harga daftar Rp1.000.000 dipotong 15%, lalu 10% dari sisa. Biaya barang Rp612.000. Margin?");
    expect("Usulan saja");pass("proposal before computation");
    tap("Hitung dari isian");expect("20%");expect("25%");expect("Rp765.000");pass("net 765000 margin 20% markup 25%");
    tap("Bersihkan semua");expect("Data dibersihkan");if(shown().contains("Rp765.000"))throw new AssertionError("old result");
    pass("cleared calculation");chat();
  }
  void finalState(){
    send("@akun");expect("Perlu diperiksa · 1");tile("Toko Langit");expect("Belum ada akun");
    if(shown().contains("Etalase"))throw new AssertionError("deleted account returned");
    pass("deleted account still absent after restart");
    tap("Semua toko");verify();
  }
  void cancelSetup(){
    waitFor(BOX,35000);send("@akun");tap("Buka brankas");waitFor("Buat akun lokal & enkripsi data",35000);
    put("Nama akun (mis. nama Anda)","Uji Batal");
    put("Kata sandi baru (min. 8 karakter)",demo());
    put("Ulangi kata sandi",demo());
    tap("Buat akun lokal & enkripsi data");tap("Batal");
    expect("Buat akun lokal & enkripsi data");tap("Kembali ke akun toko");
    expect("Brankas wajib");pass("cancel before confirmation creates no vault");chat();
  }
  void precise(){
    chat();
    send("@tepat ambil stok | produk: teh; stok: 17");
    expect("Nilai dari isian");expect("17");tap("Tutup");pass("explicit field extracted on device");
    send("@tepat cek produk, stok | produk: teh");expect("Belum lengkap");expect("Perlu diisi: stok");tap("Tutup");
    pass("missing field reported, no invention");
    send("@tepat draf | harga | tas | besok");expect("Draf · belum dikirim");expect("Mohon konfirmasi harga tas untuk besok");tap("Tutup");pass("draft, no publication");
    send("@tepat siapa admin toko saya?");expect("Saran menu");expect("@akun");tap("Tutup");pass("only suggests a menu");
    send("@tepat ambil stok | stok: 1; stok: 2");expect("Perlu diperjelas");tap("Tutup");pass("duplicate fields rejected");
  }
  void run(){
    if(!Build.FINGERPRINT.toLowerCase(Locale.ROOT).contains("generic")&&!Build.MODEL.toLowerCase(Locale.ROOT).contains("sdk"))throw new AssertionError("emulator only");
    if("cancelSetup".equals(mode)){cancelSetup();return;}
    if("precise".equals(mode)){precise();return;}
    if("again".equals(mode)){unlock();reopen();return;}
    if("wizard".equals(mode)){waitFor("Lewati",35000);tap("Lewati");pass("wizard dismissed");return;}
    if("setup".equals(mode)){setup();return;}
    if("first".equals(mode)||"resumeFirst".equals(mode)||"saveFirst".equals(mode)){first();return;}
    if("second".equals(mode)){second();return;}
    if("verify".equals(mode)){verify();return;}
    if("locked".equals(mode)){protectedScreen();return;}
    if("unlock".equals(mode)){unlock();return;}
    if("reopen".equals(mode)){reopen();return;}
    if("draft".equals(mode)){startDraft();return;}
    if("return".equals(mode)){onReturn();return;}
    if("edit".equals(mode)){editRole();return;}
    if("edited".equals(mode)){checkEdit();return;}
    if("margin".equals(mode)){chat();margin();return;}
    if("drive".equals(mode)){chat();drive();return;}
    if("finalState".equals(mode)){finalState();return;}
    if("empty".equals(mode)){send("@akun");waitFor("Tambah toko",65000);expect("Mulai dengan satu toko");pass("empty ledger available after relaunch with owner unlock");return;}
    if("pair".equals(mode)){if(node("Tambah toko")==null)send("@akun");waitFor("Tambah toko",65000);expect("Mulai dengan satu toko");pass("empty ledger available after relaunch with owner unlock");first();second();verify();return;}
    if("check".equals(mode)){waitFor(BOX,15000);calc();return;}
    throw new AssertionError("case not known");
  }
  @Override public void onStart(){
    Bundle r=new Bundle();
    final String requested=mode;
    try{ui=getUiAutomation();nap(1500);run();if(!requested.equals(mode))throw new AssertionError("stage changed");if(count<1)throw new AssertionError("no checks");
        r.putString("stream","\nPASS "+mode+" "+count+"\n");finish(Activity.RESULT_OK,r);}
    catch(Throwable t){r.putString("stream","\nFAIL "+mode+" "+(t instanceof AssertionError?t.getMessage():t.getClass().getSimpleName())+"\n");finish(Activity.RESULT_CANCELED,r);}
  }
}
