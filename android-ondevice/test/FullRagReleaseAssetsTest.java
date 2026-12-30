package id.rusaai.ondevice;

import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.Paths;
import java.security.MessageDigest;
import java.nio.charset.StandardCharsets;
import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Locale;

/** Release-only: trust approved immutable asset digests, no development placeholders. */
public final class FullRagReleaseAssetsTest {
    private static String sha256(Path f) throws Exception {
        MessageDigest md = MessageDigest.getInstance("SHA-256");
        try (InputStream in = Files.newInputStream(f)) {
            byte[] buf = new byte[65536];
            for (int n; (n = in.read(buf)) != -1;) md.update(buf, 0, n);
        }
        StringBuilder out = new StringBuilder();
        for (byte b : md.digest()) out.append(String.format(Locale.ROOT, "%02x", b & 255));
        return out.toString();
    }
    private static void require(boolean okay, String error) {
        if (!okay) throw new IllegalStateException(error);
    }
    public static void main(String[] args) throws Exception {
        Path assets = Paths.get(args[0]);
        Path model = assets.resolve(Logic.MODEL_ASSET_333);
        require(Files.isRegularFile(model) && Files.size(model)==Logic.MODEL_UKURAN_333,
                "BLOCKED: model bundel hilang atau beda ukuran");
        require(Logic.MODEL_SHA256_333.equals(sha256(model)), "BLOCKED: SHA-256 model tidak cocok");
        System.out.println("PASS model SHA-256 dan ukuran");
        Path manifest = assets.resolve(Logic.RAG337_MANIFEST);
        require(Files.isRegularFile(manifest), "BLOCKED: manifest RAG v6 resmi belum ada");
        require(Files.size(manifest)<=Logic.RAG337_CAP_MANIFEST, "BLOCKED: manifest terlalu besar");
        String pin = System.getenv("RUSAAI_RAG_MANIFEST_SHA256");
        require(pin!=null&&pin.matches("[0-9a-fA-F]{64}"), "BLOCKED: pin manifest RAG resmi belum disetujui");
        require(pin.equalsIgnoreCase(sha256(manifest)), "BLOCKED: pin manifest RAG berbeda");
        String json = new String(Files.readAllBytes(manifest), StandardCharsets.UTF_8);
        String[] valid = Logic.rag337ManifestValid(json);
        require("ok".equals(valid[0]), "BLOCKED: manifest ditolak");
        Map<String,byte[]> shards = new LinkedHashMap<>();
        for (String name : Logic.RAG337_SHARDS_WAJIB) {
            Path f = manifest.getParent().resolve(name);
            require(Files.isRegularFile(f)&&Files.size(f)<=Logic.RAG337_CAP_SHARD,
                    "BLOCKED: shard RAG hilang/terlalu besar: "+name);
            byte[] bytes=Files.readAllBytes(f);
            require("ok".equals(Logic.rag337VerifyShard(json,name,bytes)[0]),
                    "BLOCKED: shard RAG tidak cocok: "+name);
            shards.put(name,bytes);
        }
        Path report = manifest.getParent().resolve("gate0-report.json.gz");
        require(Files.isRegularFile(report)&&Files.size(report)<=Logic.RAG337_CAP_SHARD,
                "BLOCKED: laporan Gate0 belum ada");
        byte[] gate = Files.readAllBytes(report);
        require("ok".equals(Logic.rag337VerifyShard(json,"gate0-report.json.gz",gate)[0]),
                "BLOCKED: laporan Gate0 tidak cocok");
        shards.put("gate0-report.json.gz",gate);
        Logic.rag337Load(json,shards);
        System.out.println("PASS RAG v6 pin, shard, dan loader");
    }
}
