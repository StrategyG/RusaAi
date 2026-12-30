package id.rusaai.ondevice;

import java.net.URI;
import java.util.Locale;

/** Curated navigation only. No user-controlled URI, embedded login or session inspection. */
final class Kanal361 {
    private Kanal361(){}
    static final String[] GROUPS={"Iklan berbayar","Organik dan konten","Marketplace dan affiliate",
        "Analitik dan pelacakan","CRM dan pesan","Pembuatan konten"};
    static final String[] STATUS={"Belum diperiksa","Sudah punya akun","Perlu akses admin","Menunggu verifikasi","Siap dipakai manual","Belum punya akun"};
    static boolean command(String input){
        if(input==null)return false;
        String s=input.trim().toLowerCase(Locale.ROOT);
        for(String k:new String[]{"@platform","@registrasi","@kanal"})
            if(s.equals(k)||(s.startsWith(k)&&s.length()>k.length()&&
                    (Character.isWhitespace(s.charAt(k.length()))||Character.isSpaceChar(s.charAt(k.length())))))return true;
        return false;
    }
    static final class Channel{
        final int group; final String id,title,url,help;
        Channel(int group,String id,String title,String link,String help){
            this.group=group;this.id=id;this.title=title;this.help=help;
            URI uri=URI.create("https://"+link);
            if(uri.getHost()==null||uri.getUserInfo()!=null||uri.getPort()!=-1||uri.getFragment()!=null)
                throw new IllegalArgumentException("Alamat tidak valid");
            this.url=uri.toASCIIString();
        }
    }
    static final Channel[] ALL={
        new Channel(0,"meta_ads","Meta Ads","www.facebook.com/business/tools/ads-manager","Pilih bisnis dan akun iklan yang benar. Periksa izin untuk Halaman dan Instagram."),
        new Channel(0,"google_ads","Google Ads","ads.google.com/","Pilih akun iklan. Untuk Search, YouTube atau Display, periksa tujuan konversi sebelum mengatur anggaran."),
        new Channel(0,"tiktok_ads","TikTok Ads","ads.tiktok.com/","Periksa akun pengiklan dan Business Center. Akun kreator saja belum membuktikan hak iklan."),
        new Channel(0,"shopee_ads","Shopee Ads","seller.shopee.co.id/","Pilih toko di Seller Centre lalu periksa menu Iklan Shopee. Hak API perlu dicek terpisah."),
        new Channel(0,"tokopedia_ads","Tokopedia Ads","ads.tiktok.com/resources/help/article/about-product-shopping-ads-on-tokopedia?lang=id","Baca panduan penempatan Tokopedia. Cek integrasi Seller Center dan ketersediaan produk iklan di akun Anda."),
        new Channel(0,"ms_ads","Microsoft Ads","ads.microsoft.com/","Masuk dengan akun bisnis dan periksa hak pengelolaan pengiklan."),
        new Channel(0,"x_ads","X Ads","ads.x.com/","Periksa kelayakan profil dan akses akun iklan."),
        new Channel(0,"li_ads","LinkedIn Ads","business.linkedin.com/marketing-solutions/best-practices/ad-tips/create-your-first-campaign","Gunakan panduan Campaign Manager. Pastikan hak Halaman perusahaan dan peran akun iklan."),
        new Channel(0,"snap_ads","Snapchat Ads","forbusiness.snapchat.com/","Periksa organisasi bisnis serta akun iklan di Ads Manager."),
        new Channel(0,"pin_ads","Pinterest Ads","ads.pinterest.com/","Periksa akses bisnis dan ketersediaan iklan untuk negara akun."),
        new Channel(1,"youtube","YouTube","support.google.com/youtube/answer/1646861?hl=ID","Gunakan kanal yang ada. Bila belum ada, ikuti panduan pembuatan kanal. Periksa peran di Studio."),
        new Channel(1,"tiktok","TikTok","www.tiktok.com/","Periksa nama profil, pemilik dan akses unggah. Jangan buat akun ganda."),
        new Channel(1,"ig","Instagram","www.instagram.com/","Gunakan profil yang benar. Cek akses profesional dan statistik bila diperlukan."),
        new Channel(1,"fb","Facebook Page","www.facebook.com/pages/create/","Periksa Halaman yang sudah dikelola sebelum membuat yang baru. Minta peran yang sesuai bila bukan pemilik."),
        new Channel(1,"threads","Threads","www.threads.com/","Cek profil yang ditautkan sebelum membuat profil merek."),
        new Channel(1,"x","X","help.x.com/id/using-x/create-x-account","Gunakan akun aktif atau ikuti panduan pendaftaran resmi."),
        new Channel(1,"pin","Pinterest","help.pinterest.com/id/business/article/get-a-business-account","Pilih akun bisnis yang benar, lalu periksa papan produk dan domain."),
        new Channel(1,"blog","Blog / SEO","support.google.com/blogger/answer/1623800?hl=id","Gunakan CMS yang ada. Blogger hanya contoh bila belum punya blog. Cek kepemilikan domain."),
        new Channel(2,"shop_aff","Shopee Affiliate","affiliate.shopee.co.id/","Cek status program afiliasi pada akun lama dan persyaratan kanal promosi."),
        new Channel(2,"toko_aff","Tokopedia Affiliate","business.tiktokshop.com/id/affiliate","Periksa jalur afiliasi terintegrasi dan kelayakan di akun. Pendaftaran Tokopedia terpisah belum dipastikan."),
        new Channel(2,"tt_aff","TikTok Shop Affiliate","business.tiktokshop.com/id/affiliate","Pilih jalur kreator atau penjual. Periksa produk dan syarat komisi."),
        new Channel(2,"lazada","Lazada Affiliate","www.lazada.co.id/lazada-affiliate-program/","Periksa ketentuan kanal dan persetujuan program Lazada Indonesia."),
        new Channel(2,"amazon","Amazon Associates","affiliate-program.amazon.com/","Portal AS. Pastikan wilayah program dan media promosi sesuai sebelum mengajukan."),
        new Channel(3,"ga4","GA4","analytics.google.com/","Periksa properti, aliran data dan akses baca laporan. API memerlukan otorisasi terpisah."),
        new Channel(3,"gtm","Google Tag Manager","tagmanager.google.com/","Pilih kontainer yang tepat. Gunakan pratinjau sebelum menerbitkan perubahan."),
        new Channel(3,"gsc","Search Console","search.google.com/search-console/about","Gunakan properti terverifikasi atau minta akses baca dari pemilik situs."),
        new Channel(3,"meta_events","Meta Pixel / Events Manager","business.facebook.com/events_manager2/","Periksa sumber data dan akses bisnis sebelum menguji peristiwa pembelian."),
        new Channel(3,"tt_pixel","TikTok Pixel","ads.tiktok.com/resources/help/article/how-to-create-and-access-tiktok-pixel-id?lang=id","Baca panduan Events Manager dan periksa sumber data untuk toko yang tepat."),
        new Channel(3,"looker","Looker Studio","lookerstudio.google.com/","Pilih laporan dan sumber data. Periksa siapa yang bisa membaca hasilnya."),
        new Channel(3,"hotjar","Hotjar","help.hotjar.com/","Periksa ruang kerja dan situs. Atur penyamaran input sebelum mempertimbangkan rekaman."),
        new Channel(4,"wa","WhatsApp Business","business.whatsapp.com/","Periksa nomor bisnis dan pengelola. Aplikasi dan akses API adalah dua hal berbeda."),
        new Channel(4,"email","Email marketing","www.brevo.com/","Gunakan penyedia saat ini. Brevo hanya contoh. Periksa domain pengirim dan izin penerima."),
        new Channel(4,"hub","HubSpot","www.hubspot.com/products/crm","Periksa portal yang benar dan peran baca kontak sebelum impor."),
        new Channel(4,"sf","Salesforce","www.salesforce.com/ap/","Minta admin organisasi memberikan akses sesuai tugas. Jangan membuat organisasi ganda."),
        new Channel(4,"mail","Mailchimp","mailchimp.com/","Periksa audiens, domain pengirim dan persetujuan berlangganan."),
        new Channel(5,"canva","Canva","www.canva.com/","Pilih tim dan folder merek. Pastikan hak mengedit terpisah dari hak membagikan."),
        new Channel(5,"capcut","CapCut","www.capcut.com/","Pilih ruang kerja dan periksa hak aset sebelum ekspor."),
        new Channel(5,"flow","Google Flow","labs.google/flow/about","Berbeda dari Mode Flow RusaAi. Periksa ketersediaan dan biaya kredit sebelum membuat media."),
        new Channel(5,"studio","Google AI Studio","aistudio.google.com/","Periksa proyek dan kuota. Jangan menempelkan kunci API di chat.")
    };
    static final class Plan {
        final boolean draft,site;
        final String instruction;
        Plan(boolean draft,boolean site,String instruction){
            this.draft=draft;this.site=site;this.instruction=instruction;
        }
    }
    static Plan plan(int status){
        switch(status){
            case 0:return new Plan(false,true,"Cek apakah akun sudah ada. Jangan mendaftar dulu. Setelah diperiksa, pilih Status.");
            case 1:case 4:return new Plan(false,true,"Gunakan login akun yang ada. Jangan daftar ulang. Periksa akses bisnis setelah masuk.");
            case 2:return new Plan(false,false,"Hentikan pendaftaran. Minta peran yang diperlukan dari admin, lalu perbarui status.");
            case 3:return new Plan(false,false,"Pengajuan sedang ditinjau. Jangan ajukan ulang. Tunggu hasil resmi lalu perbarui status.");
            case 5:return new Plan(true,true,"Siapkan draf di HP. Lanjutkan manual hanya jika belum ada akun dan Anda berwenang.");
            default:return new Plan(false,false,"Status tidak valid. Periksa kembali.");
        }
    }
    static String destination(Channel c,int status){
        if(!plan(status).site)return "";
        for(Channel allowed:ALL)if(c==allowed){
            if(status!=5&&"fb".equals(c.id))return "https://www.facebook.com/";
            return c.url;
        }
        return "";
    }
    static final class Consent {
        private final Channel chosen;
        private final int state;
        private final long issued,epoch;
        private boolean used;
        Consent(Channel c,int s,long start,long generation){
            chosen=c;state=s;issued=start;epoch=generation;
        }
        synchronized boolean consume(Channel c,int s,String url,long now,long generation,boolean active){
            if(used)return false;
            used=true;
            return active&&issued>=0&&now>=issued&&now-issued<120000L&&generation==epoch
                &&c==chosen&&s==state&&url!=null&&!url.isEmpty()&&url.equals(destination(c,s));
        }
    }
    static String guard(int group){
        switch(group){
            case 0:return "Jangan aktifkan kampanye atau pembayaran sebelum target, batas biaya dan izin disepakati.";
            case 1:return "Siapkan draf. Tinjau hak konten dan tujuan sebelum menerbitkan.";
            case 2:return "Kelayakan ditentukan platform. Isi identitas dan rekening hanya di portal resmi.";
            case 3:return "Mulai dari baca saja. Jangan pasang pelacak tanpa izin situs dan perlindungan data.";
            case 4:return "Jangan impor atau mengirim pesan ke daftar tanpa izin penerima.";
            default:return "Gunakan aset berizin. Periksa biaya sebelum ekspor atau generasi.";
        }
    }
}
