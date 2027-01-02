package id.rusaai.models;

import java.io.*;
import java.net.*;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.security.spec.X509EncodedKeySpec;
import java.util.Base64;

/** Data-only release channel. The issuer cannot add URLs, formats or executable plugins. */
final class Release {
    static final String CHANNEL = "https://raw.githubusercontent.com/StrategyG/rusaai-mcp-universal/refs/heads/feat/rusaai-web-local-editor/rusaai-web/model-channel/";
    private static final String PUBLIC = "MIIBojANBgkqhkiG9w0BAQEFAAOCAY8AMIIBigKCAYEAmvjXCiPJ6ayDCJV7aXDGbCb3jTSNm1dXTiGbM43lApNKJq1O76OM5KQ2P/0I49lhp22vRKJsLw1nENbPWo36mzgBsXt4OG7BauotNvv9vnebNcToFQKBkLctBfQ9ppgbTod8NQ6HktO4OyxuFSPtlVrOnOZ4ElIRZhpk3GQ/77J3dJnL8hAXkMWOJosf5AL0KzJapnAnUgeiJVaEqWLZr7Xz93KqonguGg1Nte+ZHpCVhT6g1FgRVA2SsV2oGtcR5kCx3e/Q1vc8hcYQq9sAUfQu4QmGLhop4YegfgoFKISubmTKMASm286VReno0qSzXf/vzDFOYP9w8U59a+CcwV3n8WY1BnGgzQflutTqU2UpphALcu59OOKmZXXMMlqAPas4zmT04re8tV/j+fQfzkjZkIzE12fMmjMJztS+/gX02bNWyJG0/PHWGhC88M/E2czOFR37R9XbKraRhAqOGFCCXIeN0Ij6NP20+9DL+W28Bw+hcwYUbKXiFR2niLAVAgMBAAE=";
    private static final String TASK = "RUSA1|task|1|49bfd323c25c9dae2118906e1f3ffd16e0729b13|546660344|e608953f169aeb1bd7b9155fec2559825e08453fc209b84eda3a781ed0452fd2\nlFWT8fbqMNhwyD7jd23P7EkhSfob2vFMTuHM/7yV3DH0XzThadHtv9AEHU1rY1B2eYzoKG9lzAL1jFvc7FlBP2K5EWCJwlvUUwsplazf5/xZhDfaiKeJXAiPfTpsPd2GZnsceSAEGxoUXhCeCJjz9321YWMkOmsXi1hZfWjxVlYUttibhSRrGBxAqkHAZXUSxYh3HC2zGlMnPTeB1HwWTSIezdbQcaVfL5taovvvvxjSHJHVQIDiQxvL7e3quz2pdFxfaBapO/RMekk9c1zf+qHBpX42dhOIaZ78NJlkSXirW8+zaQaEwJJHcL7k9CMnwqnHLLnJOMGW99bqN8C4JvM/AL1D9GsamgljtZnv0imqEJq1ntmzIyBAty3CGoFtaqmNvyuk3VrgRbZQ57TOkBiwre87MxDUrE7lcC2hUpjKCOZXE7ywGjjZPcbha13D3XlNK0tuItgIFLBmc/NJde4n/FCbNOLd2L9UJVWKsZ/zJjuA22jY0OKyuXGinQBV\n";
    private static final String GGUF = "RUSA1|gguf|1|9217f5db79a29953eb74d5343926648285ec7e67|491400032|74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db\nDy1kP2U2TlUFwCfUO7sVrRf0FRSi99JFTS6LEKwX2J/mO/658tUnt04BW4R3d/QU/54NDzKKbHu/3sPCuOgfVy0FISDQM28+XMNHH/d4aulHU78aMkg4yHkjNkj2bNxUvu0jkBUX2wKuJvWlM9cNcWzZPkbt8EOh4U3cP1EEJRCeGwXWm4Lf/j62ANQOHO5/Mqr9HfO1B88akt4sXyE2mFi8W5vhHjf5ZO+SNhjMj/YJLbp805Ede53fxp3zhjpoqJZTsA7kJv4/hHoqW0abrLmYEVxJw2QhrmA1YED7dzBrJFA3zLrVjHnoCZ0ZJhDnV1n6LMgGr+vlVy1gMqC/LGtdKQ44flBgyBNrUL4kZiXsfu9ZSn92ObsyWXPHe3we9xhgxJjYPjfz/gmroBC7/5TfjzKk6ouTkMRCI2rSB6UpKW+C5ljO8UMIbkhaEyz8Zn4cOFfjXf17FtwsslxZF1BUXJEwMw4exP919uUes4yE5pQmMsrv0X6VM5adyj3x\n";
    final String kind,commit,sha,record;
    final long generation,bytes;
    private Release(String[] fields,String record) {
        this.record=record;
        kind=fields[1];generation=Long.parseLong(fields[2]);
        commit=fields[3];bytes=Long.parseLong(fields[4]);sha=fields[5];
    }
    static Release base(String kind) {
        try {return verify(kind,"gguf".equals(kind)?GGUF:TASK);}
        catch(IOException ex) {throw new IllegalArgumentException("Model tidak didukung.");}
    }
    static Release verify(String kind,String raw) throws IOException {
        try {
            if(raw==null||raw.length()>2048)throw new GeneralSecurityException();
            String[] line=raw.split("\n",-1);
            if(line.length!=3||!line[2].isEmpty()||
                  !line[0].matches("RUSA1\\|(task|gguf)\\|[1-9][0-9]{0,8}\\|[a-f0-9]{40}\\|[1-9][0-9]{7,8}\\|[a-f0-9]{64}"))
                throw new GeneralSecurityException();
            Signature verifier=Signature.getInstance("SHA256withRSA");
            verifier.initVerify(KeyFactory.getInstance("RSA").generatePublic(
                new X509EncodedKeySpec(Base64.getDecoder().decode(PUBLIC))));
            verifier.update(line[0].getBytes(StandardCharsets.US_ASCII));
            byte[] sig=Base64.getDecoder().decode(line[1]);
            if(!line[1].equals(Base64.getEncoder().encodeToString(sig))||!verifier.verify(sig))
                throw new GeneralSecurityException();
            Release r=new Release(line[0].split("\\|"),raw);
            if(!kind.equals(r.kind)||r.bytes>600000000L||r.bytes<300000000L)throw new GeneralSecurityException();
            return r;
        } catch(GeneralSecurityException|IllegalArgumentException ex) {
            throw new IOException("Tanda tangan atau format model tidak cocok.");
        }
    }
    URL source() throws MalformedURLException {
        return new URL("https://huggingface.co/"+("gguf".equals(kind)
            ?"Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/"+commit+"/qwen2.5-0.5b-instruct-q4_k_m.gguf"
            :"litert-community/Qwen2.5-0.5B-Instruct/resolve/"+commit+"/Qwen2.5-0.5B-Instruct_multi-prefill-seq_q8_ekv1280.task"));
    }
    static boolean allowed(URL u,boolean file) {
        if(!"https".equals(u.getProtocol())||u.getUserInfo()!=null||u.getRef()!=null||
            (u.getPort()!=443&&u.getPort()!=-1))return false;
        String h=u.getHost();
        if(!file)return h.equals("raw.githubusercontent.com");
        return h.equals("huggingface.co")||h.equals("cdn-lfs.huggingface.co")||
               h.equals("cas-bridge.xethub.hf.co")||h.equals("cdn-lfs.hf.co")||
               h.endsWith(".cdn.hf.co")||h.matches("cdn-lfs-[a-z]+\\.hf\\.co");
    }
    static boolean matches(File file,Release spec) throws IOException {
        if(!file.isFile()||file.length()!=spec.bytes)return false;
        try(InputStream in=new BufferedInputStream(new FileInputStream(file))) {
            MessageDigest md=MessageDigest.getInstance("SHA-256");
            byte[] buf=new byte[131072];
            for(int n;(n=in.read(buf))!=-1;)md.update(buf,0,n);
            StringBuilder out=new StringBuilder();
            for(byte b:md.digest())out.append(Integer.toHexString((b&255)+256).substring(1));
            return spec.sha.equals(out.toString());
        }catch(GeneralSecurityException bad){throw new IOException("Pemeriksaan SHA-256 gagal.");}
    }
}
