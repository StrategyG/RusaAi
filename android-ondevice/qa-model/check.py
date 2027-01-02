"""Only for trial. Owner-signed releases still require ../test/verify-core-apk.py."""
import hashlib, subprocess, sys, zipfile
from pathlib import Path
if not __debug__: raise RuntimeError("do not run -O")
app=Path(__file__).resolve().parents[1]/"app"/"src"/"main"
apk=Path(sys.argv[1])
tools=Path(sys.argv[2])
abi=sys.argv[3]
def tool(cmd,*args):
    return subprocess.check_output([tools/cmd,*args],text=True)
pkg='id.rusaai.ondevice.modeltrial01'
assert abi in ('arm64-v8a','x86_64')
tool('zipalign','-c','-P','16','4',apk)
assert 'RusaAi Utama Test Only' in tool('apksigner','verify','--print-certs',apk)
manifest=tool('aapt','dump','xmltree',apk,'AndroidManifest.xml')
badging=tool('aapt','dump','badging',apk)
assert "package: name='"+pkg+"'" in badging
assert "launchable-activity: name='id.rusaai.ondevice.UiBaruActivity'" in badging
assert pkg+'.paket' in manifest and 'id.rusaai.ondevice.MainActivity"' in manifest
assert 'android.permission.INTERNET' in manifest and 'android.permission.ACCESS_NETWORK_STATE' in manifest
assert 'rc160i1' not in manifest+tool('aapt','dump','xmltree',apk,'res/xml/shortcuts.xml')
with zipfile.ZipFile(apk) as z:
    names=[i.filename for i in z.infolist() if not i.is_dir()]
    assert len(names)==len(set(names)) and z.testzip() is None
    assert all(not n.lower().endswith(('.task','.gguf','.tflite','.bin','.jks','.pem','.key')) for n in names)
    assert [n for n in names if n.startswith('lib/')] == ['lib/'+abi+'/libllm_inference_engine_jni.so']
    ui=['assets/rusaai-ui/'+n for n in ['index.html','style.css','app.js']]
    for n in ui: assert z.read(n)==(app/n).read_bytes()
    res=sorted(n for n in names if n.startswith('assets/') and n not in ui)
    digest=hashlib.sha256(''.join(n+':'+hashlib.sha256(z.read(n)).hexdigest()+'\n' for n in res).encode()).hexdigest()
    assert len(res)==112 and digest=='a6119ebc9aa8fb67c7a65bf53347fe6b4b244b045da90420e1f9b75ac1cecc73'
    dex=b''.join(z.read(n) for n in names if n.endswith('.dex'))
    for name in ['ondevice/LocalEngine','ondevice/MainActivity','ondevice/UiBaruActivity','models/ModelSetup','models/ModelStore','models/Release']:
        assert ('Lid/rusaai/'+name+';').encode() in dex
    assert b'Lcom/google/mediapipe/tasks/genai/llminference/LlmInference;' in dex
    assert b'/resolve/main/Qwen2.5-0.5B' not in dex
    print(abi,'PASS trial signature + alignment + package + launcher + permissions + isolated shortcuts; 3 UI + 112 PDF assets; JNI, runtime + model manager present; no bundled weights')
    print(apk.name,apk.stat().st_size,'bytes',hashlib.sha256(apk.read_bytes()).hexdigest())
