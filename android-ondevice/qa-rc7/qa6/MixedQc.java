package id.rusaai.ondevice;
import java.util.*;
import static id.rusaai.ondevice.AkunToko.*;
/** Synthetic rule-vs-observation comparison; no Android, no network. */
public class MixedQc {
 static void ok(boolean value,String label){if(!value)throw new AssertionError(label);}
 static final int N=6, K=7;
 static long now=1800000000123L;
 static int count=0;
 static class E {int s,days,role;long at;String name;E(String n){name=n;}}
 public static void main(String[] argv)throws Exception{
  final int[] days={1,3,7,14,30,90};
  Random rng=new Random(20270102);
  byte[] secret=new byte[32]; new java.security.SecureRandom().nextBytes(secret);
  AkunToko book=new AkunToko();String[] sk=new String[N];String[][] ids=new String[N][K];
  E[][] ref=new E[N][K];int[] opCounts=new int[8];int saves=0;String prev=null;
  for(int t=0;t<N;t++){
   sk[t]=fresh();book=book.replace(null,new Store(sk[t],"Usaha "+t,"","",Collections.emptyList()));
  }
  for(int i=0;i<2500;i++){
   int t=rng.nextInt(N), j=rng.nextInt(K),op=rng.nextInt(8); opCounts[op]++;
   now+=rng.nextInt(7200000)+1;
   Store st=book.get(sk[t]); String id=ids[t][j];
   Account a=id==null?null:st.account(id); E x=ref[t][j]; boolean mark=false;
   if(x==null){
    x=new E("Akun "+j);ref[t][j]=x;x.s=1;x.days=7;x.role=1;
   }else if(op==0){
    book=book.replace(st,st.replace(a,null));ref[t][j]=null;ids[t][j]=null;
   }else if(op==1){
    int v=rng.nextInt(5);if(x.s!=v)x.at=0;x.s=v;
   }else if(op==2){
    x.days=days[rng.nextInt(days.length)];
   }else if(op==3){
    int v=rng.nextInt(6);if(x.role!=v)x.at=0;x.role=v;
   }else if(op==4&&x.s!=0){
    mark=true;x.at=now;
   }else if(op==5){
    x.name=(x.name.startsWith("Akun")?"Baru ":"Akun ")+j;x.at=0;
   }else if(op==6){
    now+=86400000L*3;
   }
   if(ref[t][j]!=null){
    Account next=Account.save(a,"shop_aff",x.name,x.s,x.days,Collections.singletonList(new Holder("Tim "+t,x.role)),mark,now);
    if(a!=null)ok(a.key.equals(next.key),"id drift");
    book=book.replace(st,st.replace(a,next));ids[t][j]=next.key;
   }
   if(i%10==9){
    prev=prepare(secret,prev,prev,book);book=AkunToko.open(secret,prev);saves++;
   }
   int expectedDue=0;
   for(int u=0;u<N;u++){
    int local=0,rows=0;Store got=book.get(sk[u]);ok(got.name.equals("Usaha "+u),"store name");
    for(int v=0;v<K;v++){
     E r=ref[u][v];if(r==null)continue;rows++;count++;
     Account seen=got.account(ids[u][v]);
     ok(seen.alias.equals(r.name)&&seen.status==r.s&&seen.days==r.days,"field drift");
     ok(seen.holders.size()==1&&seen.holders.get(0).alias.equals("Tim "+u)&&seen.holders.get(0).role==r.role,"role drift");
     ok(seen.checked==r.at,"confirmation drift");
     boolean due=r.at==0||now-r.at>=r.days*86400000L;
     if(due)local++;ok(due==seen.due(now),"reminder");
    }
    ok(rows==got.accounts.size()&&local==got.due(now),"store count");expectedDue+=local;
   }
   ok(expectedDue==book.due(now),"book count");
  }
  System.out.println("PASS seed=20270102 steps=2500 stores=6 slots=42 seal/reopen="+saves+" compared record snapshots="+count);
  System.out.println("Draw counts (0..7, empty slot always inserts): "+Arrays.toString(opCounts));
 }
}
