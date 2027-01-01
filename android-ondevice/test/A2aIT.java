package id.rusaai.ondevice;

import java.nio.file.*;

/** Uji integrasi agent A2A (pengganti BridgeIT 3.18; jembatan MCP<->A2A
 *  dihapus total di 3.23, jadi uji jembatan/MCP-nya ikut dihapus —
 *  salinan lama ada di backup-3.22-sebelum-3.23/). Respons NYATA agent
 *  A2A palsu lokal (test/a2a_fake_server.py) diambil via HTTP lokal oleh
 *  test/run-a2a-it.sh, diverifikasi dengan Logic yang sama dengan APK.
 *  Argumen: folder berisi agent-card.json, send-message.json. */
public class A2aIT {
    static int pass = 0, fail = 0;
    static void ok(String name, boolean cond) {
        if (cond) { pass++; System.out.println("PASS " + name); }
        else { fail++; System.out.println("FAIL " + name); }
    }
    static String baca(String dir, String nama) throws Exception {
        return Files.readString(Path.of(dir, nama));
    }
    public static void main(String[] args) throws Exception {
        String dir = args.length > 0 ? args[0] : "/tmp/a2a-it";
        int port = args.length > 1 ? Integer.parseInt(args[1]) : 18766;
        if(port < 1 || port > 65535) throw new IllegalArgumentException("port");
        String a2aBase = "http://127.0.0.1:" + port;
        // 1) Kartu agent nyata -> terbaca + skill + endpoint.
        String cardResp = baca(dir, "agent-card.json");
        String[] cek = Logic.a2aParseCard(a2aBase, cardResp, 200, "");
        String skills = Logic.a2aCardSkills(cardResp);
        ok("it a2a kartu ok + skill", "ok".equals(cek[0]) && skills.contains("cari"));
        ok("it a2a endpoint dari kartu", (a2aBase + "/a2a").equals(cek[2]));
        // 2) Gerbang keputusan: bawaan antre, aturan bebas jalan, mati tolak.
        ok("it a2a bawaan antre",
            "antre".equals(Logic.a2aKeputusan(Logic.aturanDefault(), true)));
        String aturanBebas = "{\"boleh_baca_sendiri\":true,\"tanya_sebelum_tulis\":true,"
            + "\"tanya_sebelum_alat_luar\":false,\"catatan\":\"\"}";
        ok("it a2a aturan bebas jalan",
            "jalan".equals(Logic.a2aKeputusan(aturanBebas, true)));
        ok("it a2a nonaktif tolak",
            "tolak".equals(Logic.a2aKeputusan(aturanBebas, false)));
        // 3) Respons SendMessage nyata agent -> completed + artefak.
        String[] hasil = Logic.a2aParseTask(baca(dir, "send-message.json"), 200, "");
        ok("it SendMessage agent nyata completed", "ok".equals(hasil[0])
            && "completed".equals(hasil[3]) && hasil[4].contains("jawaban agent"));
        System.out.println("\nHASIL IT: " + pass + " PASS, " + fail + " FAIL");
        if (fail > 0) System.exit(1);
    }
}
