#!/usr/bin/env python3
"""Run only on a dedicated test phone with a fresh RusaAi 3.57 Core pilot.
No install, clear data, account access, logcat upload, settings edits or network.
User turns airplane mode on and disables WiFi before launch.
"""
import argparse, json, re, subprocess, time, xml.etree.ElementTree as ET
from pathlib import Path
PKG='id.rusaai.ondevice'
DETERMINISTIC=[
    ("@hitung 0.1+0.2","Hasil kode deterministik: 0.3"),
    ("@margin modal=50000 harga=100000 qty=2 diskon=10 pajak=11","Margin: 44.44%"),
    ("@faq tidakdikenal","Tidak ada fact-card"),
]
PROMPTS=[f"Tulis satu kalimat tentang rusa di hutan. Draf uji {i+1}." for i in range(10)]
def req(ok,msg):
    if not ok: raise RuntimeError(msg)
def bounds(n):
    a,b,c,d=map(int,re.fullmatch(r'\[(\d+),(\d+)\]\[(\d+),(\d+)\]',n.get('bounds','')).groups())
    return str((a+c)//2),str((b+d)//2)
def node(r,k,v):
    return next((n for n in r.iter('node') if n.get(k)==v),None)
def texts(r):return '\n'.join(n.get('text','') for n in r.iter('node') if n.get('text'))
def preflight(qemu,abi,bridge,plane,wifi,pkg):
    req(qemu not in ('1','true'),'BLOCKED: emulator, bukan HP fisik')
    req('arm64-v8a' in abi and bridge in ('','0','none'),'BLOCKED: bukan ARM64 native')
    req(plane=='1' and wifi=='0','BLOCKED: aktifkan mode pesawat dan matikan WiFi dulu')
    req(re.search(r'\bversionCode=71\b',pkg) and '3.57-ondevice-core' in pkg,'BLOCKED: bukan APK 3.57 Core')
class Phone:
    def __init__(self,serial):self.args=['adb','-s',serial]
    def adb(self,*args,timeout=40):
        p=subprocess.run(self.args+list(args),capture_output=True,text=True,timeout=timeout,check=True)
        return p.stdout.strip()
    def prop(self,k):return self.adb('shell','getprop',k)
    def setting(self,k):return self.adb('shell','settings','get','global',k)
    def root(self):
        raw=self.adb('exec-out','uiautomator','dump','/dev/tty',timeout=45)
        start=raw.find('<?xml');end=raw.rfind('</hierarchy>')
        req(start>=0 and end>=start,'UI dump tidak terbaca')
        return ET.fromstring(raw[start:end+12])
    def tap(self,n):
        req(n is not None,'Kontrol UI tidak ditemukan')
        self.adb('shell','input','tap',*bounds(n))
    def wait(self,fn,seconds,label):
        t=time.monotonic()
        while time.monotonic()-t<seconds:
            try:
                r=self.root()
                if fn(r):return r
            except (subprocess.SubprocessError,ET.ParseError,RuntimeError):pass
            time.sleep(2)
        raise RuntimeError('FAIL: '+label)
    def battery(self):
        d=self.adb('shell','dumpsys','battery')
        return {k:int(v) for k,v in re.findall(r'^\s*(level|temperature):\s*(-?\d+)\s*$',d,re.M)}
    def pss(self):
        d=self.adb('shell','dumpsys','meminfo',PKG)
        m=re.search(r'TOTAL PSS:\s*(\d+)',d)
        if not m:m=re.search(r'^\s*TOTAL\s+(\d+)',d,re.M)
        return int(m.group(1)) if m else None
def main(a):
    p=Phone(a.serial)
    preflight(p.prop('ro.kernel.qemu') or p.prop('ro.boot.qemu'),p.prop('ro.product.cpu.abilist'),
              p.prop('ro.dalvik.vm.native.bridge'),p.setting('airplane_mode_on'),p.setting('wifi_on'),
              p.adb('shell','dumpsys','package',PKG))
    req(not a.out.exists(),'File output sudah ada; pilih nama baru')
    report={'scope':'isolated native ARM64, synthetic messages only','android_api':p.prop('ro.build.version.sdk'),
            'offline':'airplane_mode_on=1, wifi_on=0','battery_before':p.battery(),'turns':[]}
    try:
        p.adb('shell','am','start','-W','-n',PKG+'/.MainActivity')
        r=p.wait(lambda r:node(r,'content-desc','Kotak tulis pesan') is not None or node(r,'text','Lewati') is not None,60,'buka APK')
        if node(r,'text','Lewati') is not None:p.tap(node(r,'text','Lewati'))
        for prompt,expected,kind in [(q,v,'deterministic') for q,v in DETERMINISTIC]+[(q,'Draf AI (belum diverifikasi)','local_draft') for q in PROMPTS]:
            # Refuse any previously entered composer text; do not modify private drafts.
            r=p.wait(lambda r:node(r,'content-desc','Kotak tulis pesan') is not None,45,'composer')
            inp=node(r,'content-desc','Kotak tulis pesan')
            req(inp.get('text','') in ('','Tulis pesan','Tulis pesan…','Tulis pesan...'),'Composer tidak kosong')
            before=texts(r); p.tap(inp)
            p.adb('shell','input','text',prompt.replace(' ','%s'))
            r=p.wait(lambda r:node(r,'content-desc','Kirim') is not None,30,'tombol kirim')
            t=time.monotonic();p.tap(node(r,'content-desc','Kirim'))
            # Completion evidence must match this route, not stale previous
            # model status. The send control returns only after generation ends.
            r=p.wait(lambda r:(
                expected in texts(r) and texts(r)!=before
                and (prompt in texts(r) or kind=='deterministic')
                and node(r,'content-desc','Kirim') is not None
                and (kind=='deterministic' or 'Dijawab di HP ini' in texts(r))),
                180 if kind=='local_draft' else 30,kind)
            transcript=texts(r)
            if kind=='local_draft':
                req('Belum terjawab' not in transcript.split('Draf AI (belum diverifikasi)')[-1],'Jawaban model belum terverifikasi')
            req(p.setting('airplane_mode_on')=='1' and p.setting('wifi_on')=='0','Jaringan berubah selama uji')
            meta=next((x for x in texts(r).splitlines() if x.startswith('Dijawab di HP ini')),'') if kind=='local_draft' else expected
            report['turns'].append({'case':len(report['turns'])+1,'route':kind,'generation':'PASS','wall_ms':int((time.monotonic()-t)*1000),'meta':meta,'pss_kb':p.pss(),'battery':p.battery()})
            print('PASS turn',len(report['turns']),meta,flush=True)
        report['status']='PASS 3 deterministic and 10 local-draft turns; not release or factual-quality certification'
    except Exception as exc:
        report['status']='FAIL';report['reason']=str(exc);raise
    finally:
        try:report['battery_after']=p.battery()
        except Exception:pass
        a.out.write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
def self_test():
    n=0
    pkg='versionCode=71 versionName=3.57-ondevice-core'
    preflight('0','arm64-v8a','0','1','0',pkg);n+=1
    for fields in [('1','arm64-v8a','0','1','0',pkg),('0','x86_64','0','1','0',pkg),('0','arm64-v8a','libndk_translation.so','1','0',pkg),('0','arm64-v8a','0','0','0',pkg),('0','arm64-v8a','0','1','1',pkg),('0','arm64-v8a','0','1','0','versionCode=63')]:
        try:preflight(*fields);raise AssertionError('invalid accepted')
        except RuntimeError:n+=1
    r=ET.fromstring('<hierarchy><node content-desc="Kirim" bounds="[0,0][48,48]"/><node text="Dijawab di HP ini"/></hierarchy>')
    assert bounds(node(r,'content-desc','Kirim'))==('24','24');n+=1
    assert texts(r)=='Dijawab di HP ini';n+=1
    assert len(DETERMINISTIC)==3 and len(PROMPTS)==10 and len(set(PROMPTS))==10;n+=1
    assert DETERMINISTIC[0][1]=='Hasil kode deterministik: 0.3';n+=1
    print(f'HP QC PREFLIGHT/PARSER {n}/{n} PASS (fixture only)')
if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--self-test',action='store_true');ap.add_argument('--serial')
    ap.add_argument('--isolated-test-device',action='store_true')
    ap.add_argument('--out',type=Path,default=Path('rusaai353-hp-qc.json'))
    a=ap.parse_args()
    if a.self_test:self_test()
    else:
        if not a.serial or not a.isolated_test_device:ap.error('requires explicit --serial and --isolated-test-device')
        main(a)
