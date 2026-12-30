"""Bounded A2A academic draft assembly. No retrieval, LLM, publication, or claim verification."""
import re
import urllib.parse

SECTIONS=("Abstrak","Kata kunci","Pendahuluan","Metode","Pembahasan","Kesimpulan","Daftar pustaka")
OPS=["susun_struktur","rakit_draf_dari_catatan","verifikasi_struktur_dan_sitasi"]
SOURCE_HOSTS={"nvlpubs.nist.gov","www.oecd.org","oecd.org","legalinstruments.oecd.org","a2a-protocol.org","doi.org"}

def exact(value,keys):
    if type(value) is not dict or set(value)!=set(keys):raise ValueError("Skema jurnal tidak sah")

def txt(v,n):
    if not isinstance(v,str) or not 1<=len(v.strip())<=n or any(ord(c)<32 or 127<=ord(c)<=159 or 0xd800<=ord(c)<=0xdfff for c in v):raise ValueError("Teks jurnal tidak sah")
    return v.strip()

def validate(j):
    exact(j,("kind","judul","fokus","analisis","sumber"))
    if j["kind"]!="jurnal":raise ValueError("Jenis tugas tidak sah")
    title=txt(j["judul"],140);focus=txt(j["fokus"],320);analysis=txt(j["analisis"],600)
    sources=j["sumber"]
    if type(sources) is not list or not 2<=len(sources)<=4:raise ValueError("Butuh 2–4 catatan sumber")
    seen=set();validated=[]
    for s in sources:
        exact(s,("ref","judul","url","catatan"))
        ref=txt(s["ref"],70);url=txt(s["url"],250);part=urllib.parse.urlsplit(url)
        if part.scheme!="https" or part.hostname not in SOURCE_HOSTS or part.username or part.password or part.fragment or part.port not in (None,443):
            raise ValueError("Hanya URL sumber resmi pilot; URL tidak diakses")
        if ref in seen or url in {x["url"] for x in validated}:raise ValueError("Sumber duplikat")
        seen.add(ref)
        validated.append({"ref":ref,"judul":txt(s["judul"],150),"url":url,"catatan":txt(s["catatan"],450)})
    result={"kind":"jurnal","judul":title,"fokus":focus,"analisis":analysis,"sumber":validated}
    # Keep full evidence within APK display boundary.
    if len(render(result))>3300:raise ValueError("Draf terlalu panjang untuk satu hasil APK")
    return result

def render(j):
    refs=j["sumber"]
    lines=[f"# {j['judul']}","Draf artikel konseptual; belum peer review atau terbit.",
        "## Abstrak",j["fokus"]+" Artikel ini membahas kerangka implementasi dan tata kelola berdasarkan catatan sumber yang diberikan, tanpa data eksperimen baru.",
        "## Kata kunci","kecerdasan buatan; A2A; tata kelola; verifikasi",
        "## Pendahuluan",refs[0]["catatan"]+" ("+refs[0]["ref"]+").",
        "## Metode","Telaah konseptual terbatas terhadap catatan sumber terpilih; bukan tinjauan sistematis atau pengujian empiris. Tidak ada pengambilan sumber otomatis.",
        "## Pembahasan"]
    for s in refs[1:]:
        lines.append(s["catatan"]+" ("+s["ref"]+").")
    lines += [j["analisis"],"## Kesimpulan",
              "Pendekatan yang diajukan menempatkan pembagian tugas, pemeriksaan hasil dan kendali manusia sebagai rancangan kerja. Efektivitasnya masih perlu diuji pada kondisi nyata; tidak ada klaim peningkatan kinerja terukur.",
              "## Daftar pustaka"]
    for s in refs:
        lines.append(f'{s["ref"]}. {s["judul"]}. {s["url"]}')
    return "\n\n".join(lines)

def plan(j):
    return {"project":validate(j),"operations":OPS}

def work(p):
    exact(p,("project","operations"))
    if p["operations"]!=OPS:raise ValueError("Operasi jurnal di luar izin")
    j=validate(p["project"]);return {"kind":"jurnal","content":render(j)}

def verify(j,artifact):
    normalized=validate(j)
    exact(artifact,("kind","content"))
    if artifact["kind"]!="jurnal" or artifact["content"]!=render(normalized):raise ValueError("Draf berubah dari catatan yang disetujui")
    # Check actual headings order, known references and exact URLs. No external
    # fact verification, originality, publication or peer-review claim.
    body=artifact["content"]
    headings=re.findall(r"^## (.+)$",body,re.M)
    if tuple(headings)!=SECTIONS:raise ValueError("Struktur berubah")
    for s in normalized["sumber"]:
        if body.count(s["url"])!=1 or "("+s["ref"]+")" not in body:
            raise ValueError("Sitasi/tautan hilang")
    return {"passed":True,"sections":len(SECTIONS),"sources":len(normalized["sumber"])}

def report(j,artifact,qc):
    if qc!={"passed":True,"sections":len(SECTIONS),"sources":len(j["sumber"])}:raise ValueError("QC jurnal tidak sesuai")
    result=artifact["content"]+f"\n\nQC A2A: {qc['sections']}/{len(SECTIONS)} struktur, {qc['sources']}/{len(j['sumber'])} sitasi terkait. Verifikasi struktur dan kesesuaian input saja; belum peer review atau verifikasi kebenaran sumber otomatis."
    if len(result)>3500:raise ValueError("Hasil terlalu panjang")
    return result
