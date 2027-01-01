package id.rusaai.ondevice;
import java.util.*;
import java.security.SecureRandom;
import static id.rusaai.ondevice.AkunToko.*;
public final class BookLoad {
    static long now=1800000000000L;
    static void check(boolean ok){if(!ok)throw new AssertionError();}
    public static void main(String[] args)throws Exception{
        byte[] key=new byte[32];new SecureRandom().nextBytes(key);
        AkunToko b=new AkunToko();
        List<String> storeIds=new ArrayList<>();
        for(int i=0;i<12;i++){
            Store s=new Store(fresh(),"Toko "+i,"","",Collections.emptyList());
            storeIds.add(s.key);b=b.replace(null,s);
            Store next=s;
            for(int j=0;j<48;j++){
                List<Holder> h=new ArrayList<>();
                for(int k=0;k<5;k++)h.add(new Holder("Label "+i+" Tim "+k,k));
                next=next.replace(null,Account.save(null,"shop_aff","Etalase "+j,1,7,h,true,now));
            }
            b=b.replace(s,next);
        }
        check(b.due(now)==0&&b.due(now+7*DAY)==576);
        String blob=prepare(key,null,null,b);
        // Re-open fresh objects for every edit: indices and aliases intentionally repeat.
        for(int r=0;r<24;r++){
            AkunToko opened=AkunToko.open(key,blob);
            Store s=opened.get(storeIds.get(r%12));int slot=r/12;
            Account old=s.accounts.get(slot);
            Account edited=Account.save(old,old.platform,old.alias,2,7,old.holders,false,now+r+1);
            String next=prepare(key,blob,blob,opened.replace(s,s.replace(old,edited)));
            check(!next.equals(blob));blob=next;
            AkunToko restored=AkunToko.open(key,blob);
            check(restored.due(now+1000)==r+1);check(restored.stores.size()==12);
            for(int i=0;i<12;i++){
                Store t=restored.get(storeIds.get(i));check(t.accounts.size()==48);
                for(int j=0;j<48;j++){
                    Account a=t.accounts.get(j);check(a.alias.equals("Etalase "+j));
                    check(a.status==(j*12+i<=r?2:1));check(a.holders.size()==5);
                    for(int k=0;k<5;k++)check(a.holders.get(k).alias.equals("Label "+i+" Tim "+k));
                }
            }
        }
        System.out.println("PASS synthetic translated DEX book: 12 stores, 576 accounts, 2880 roles; 24/24 edit, encrypt, reopen and full roster comparisons");
        System.out.println("Encrypted size (characters, short synthetic aliases): "+blob.length());
    }
}
