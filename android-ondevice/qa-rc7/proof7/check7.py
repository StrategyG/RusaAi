"""Periksa APK RC7 di komputer dengan Python 3.11+ dan Android build-tools 35.0.0 pada PATH."""
from pathlib import Path
import zipfile,struct,sys,re,subprocess,hashlib
if not __debug__: raise RuntimeError("Mode -O tidak didukung")
apk=Path(sys.argv[1]).resolve()
pin=(Path(__file__).parent/"rc7.cert").read_text().strip()
app="id.rusaai.ondevice.bisnis.rc160g"
def run(*args):
    return subprocess.run(list(args)+[str(apk)],check=True,text=True,capture_output=True).stdout
with apk.open('rb') as stream: digest=hashlib.file_digest(stream,"sha256").hexdigest()
print("APK", apk.name, apk.stat().st_size, "bytes\nSHA256",digest)
check=Path(__file__).parent/"APK.sha256"
if check.exists():assert digest==check.read_text().split()[0]
sig=run("apksigner","verify","--verbose","--print-certs")
print(sig.strip())
assert "Verified using v2 scheme (APK Signature Scheme v2): true" in sig
assert "Number of signers: 1\n" in sig
assert re.findall(r"^Signer #\d+ certificate SHA-256 digest: (\w+)",sig,re.M)==[pin]
assert "android debug" not in sig.lower() and "Isolated Trial" in sig
run("zipalign","-c","-P","16","4")
badging=run("aapt","dump","badging")
for part in [f"package: name='{app}' versionCode='83' versionName='3.61-bisnis-rc7'","sdkVersion:'26'","targetSdkVersion:'35'","native-code: 'arm64-v8a'","application-label:'RusaAi Bisnis RC7'","launchable-activity: name='id.rusaai.ondevice.MainActivity'"]:
    assert part in badging,part
    print(part)
assert "application-debuggable" not in badging
def xml(path):
    return subprocess.check_output(["aapt","dump","xmltree",str(apk),path],text=True)
m=xml("AndroidManifest.xml")
assert not re.search(r"android:(debuggable|testOnly)\(.*\)=\(type 0x12\)0x[1-9a-f]",m)
assert re.search("android:allowBackup.*0x0$",m,re.M)
assert f'"{app}.paket"' in m and f'"{app}"' in next(x for x in m.splitlines() if 'android:scheme(' in x)
s=xml(re.search(r"xml/shortcuts\s+\(\) \(file\) ([^ ]+)",run("aapt2","dump","resources"))[1])
assert sum('android:targetPackage' in t and f'"{app}"' in t for t in s.splitlines())==2
assert sum('android:targetClass' in t and '"id.rusaai.ondevice.MainActivity"' in t for t in s.splitlines())==2
print("PASS: release flags, backup disabled, provider, callback and 2 shortcuts isolated")
with zipfile.ZipFile(apk) as z:
    assert len(z.namelist())==len(set(z.namelist()))
    assert z.testzip() is None
    assert not any(n.lower().endswith(('.p12','.jks','.keystore','.key','.pem','.env')) for n in z.namelist())
    subprocess.run([sys.executable,str(Path(__file__).resolve().parents[2]/"test/verify-core-apk.py"),str(apk)],check=True)
    with z.open("assets/qwen25-05b-q8.task") as stream:
        assert z.getinfo("assets/qwen25-05b-q8.task").file_size==546660344
        h=hashlib.file_digest(stream,"sha256").hexdigest()
        assert h=="e608953f169aeb1bd7b9155fec2559825e08453fc209b84eda3a781ed0452fd2"
        print("Qwen SHA256:",h)
    libs=[f for f in z.infolist() if f.filename.endswith(".so")]
    assert libs
    for f in libs:
        assert f.compress_type==0 and f.filename.startswith("lib/arm64-v8a/")
        b=z.read(f)
        assert b[:6]==b"\x7fELF\x02\x01" and int.from_bytes(b[18:20],"little")==183
        offset=struct.unpack_from("<Q",b,32)[0]
        size,num=struct.unpack_from("<HH",b,54)
        load=[struct.unpack_from("<IIQQQQQQ",b,offset+size*i) for i in range(num)]
        align=[v[7] for v in load if v[0]==1]
        assert align and min(align)>=16384
        print(f.filename,"PT_LOAD min alignment:",min(align))
    idx=b''.join(z.read(f) for f in z.namelist() if f.endswith(".dex"))
    for name in ["MainActivity","RumusBisnis","PanelRumus","UsulRumus","Logic","PustakaPdf","AkunToko"]:
        assert ("Lid/rusaai/ondevice/"+name+";").encode() in idx
    for n in [b"PanelRumusTest;",b"RumusBisnisTest;",b"/robolectric/"]: assert n not in idx
print("PASS: CRC, ZIP 16 KiB alignment, ARM64 ELF, Core model, DEX classes")
