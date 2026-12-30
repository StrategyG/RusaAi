"""Pinned free interactive notebook with three explicit analysis depths."""
import json
from pathlib import Path
root=Path(__file__).resolve().parent
nb=json.loads((root/"RusaAi_Gratis_Analisis_354.ipynb").read_text())
nb["cells"][0]["source"]=("# Analisis holistik 3.55\n"
    "@analisis: tujuh bagian, maksimal 512 token; @holistik: sembilan bagian, "
    "@evaluasi: delapan bagian, maksimal 768 token. Qwen 0.5B CPU sama, "
    "satu inferensi per Run; struktur lengkap tidak membuktikan fakta. "
    "Login/Run manual, tidak ada backend, data kritis ditahan.\n\n"+"".join(nb["cells"][0]["source"])).splitlines(True)
s="".join(nb["cells"][1]["source"])
st=s.index("def analysis354(t):")
en=s.index("pesan=prepare354(pesan)",st)
s=s[:st]+'''def mode355(t):
    if not isinstance(t,str):return ""
    a=t.strip().lower()
    for k,mark in (("holistik","[Analisis holistik 3.55]"),("evaluasi","[Evaluasi terstruktur 3.55]"),("analisis","[Analisis terstruktur 3.54]")):
        if a=="@"+k or a.startswith("@"+k+" ") or a.startswith("@"+k+"\\n") or t.startswith(mark+"\\n"):return k
    return ""
def analysis354(t):return bool(mode355(t))
def prepare354(t):
    if not isinstance(t,str) or len(t)>4000:raise ValueError("Pesan terlalu panjang atau bukan teks.")
    if t.strip():guard353(t)
    m=mode355(t)
    if m and t.strip().lower()=="@"+m:raise ValueError("Isi tujuan dan data analisis.")
    if m and t.strip().startswith("@"):
        formats={
            "analisis":("[Analisis terstruktur 3.54]","TUJUAN:, DATA:, ASUMSI:, OPSI:, RISIKO:, UJI:, KESIMPULAN:"),
            "holistik":("[Analisis holistik 3.55]","TUJUAN:, DATA:, FAKTOR:, HUBUNGAN:, HIPOTESIS:, SKENARIO:, RISIKO:, UJI:, KESIMPULAN:"),
            "evaluasi":("[Evaluasi terstruktur 3.55]","TUJUAN:, BUKTI:, KESENJANGAN:, ALTERNATIF:, KRITIK:, PRIORITAS:, UJI:, KESIMPULAN:")}
        mark,heads=formats[m]
        t=mark+"\\nJawab dengan subjudul "+heads+" Pisahkan data dari dugaan; pertimbangkan faktor, ketergantungan, alternatif, risiko, kontra-bukti dan uji terukur. Korelasi bukan sebab. Nyatakan data kurang. Jangan mengaku bertindak atau memverifikasi sumber.\\n\\nData pengguna:\\n"+t
    if len(t)>4000:raise ValueError("Analisis lebih dari batas teks. Ringkas dulu.")
    return t
def review354(t,mode="analisis"):
    headings={"analisis":("TUJUAN","DATA","ASUMSI","OPSI","RISIKO","UJI","KESIMPULAN"),"holistik":("TUJUAN","DATA","FAKTOR","HUBUNGAN","HIPOTESIS","SKENARIO","RISIKO","UJI","KESIMPULAN"),"evaluasi":("TUJUAN","BUKTI","KESENJANGAN","ALTERNATIF","KRITIK","PRIORITAS","UJI","KESIMPULAN")}[mode]
    lines=t.splitlines()
    missing=[h for h in headings if not any(re.match(r"^[ \\t]*(?:#{1,4}[ \\t]*)?(?:\\*\\*)?"+h+r"(?:\\*\\*)?[ \\t]*:[ \\t]*(?:\\*\\*)?[^\\s].{2,}$",line,re.I) for line in lines)]
    return "Draf "+mode+" belum diverifikasi"+(" · bagian belum terisi: "+", ".join(missing) if missing else " · format lengkap, bukan validasi fakta")
def budget355(m):return 768 if m in ("holistik","evaluasi") else 512 if m=="analisis" else 256
''' +s[en:]
s=s.replace('max_tokens not in (16,256,512)','max_tokens not in (16,256,512,768)')
s=s.replace('''    mendalam=analysis354(pesan)
    hasil=jawab(pesan,max_tokens=512 if mendalam else 256)
    print(review354(hasil) if mendalam else "HASIL COLAB (periksa dan salin manual):")''','''    mode=mode355(pesan)
    hasil=jawab(pesan,max_tokens=budget355(mode))
    print(review354(hasil,mode) if mode else "HASIL COLAB (periksa dan salin manual):")''')
nb["cells"][1]["source"]=s.splitlines(True)
nb["metadata"]["colab"]["name"]="RusaAi_Gratis_Holistik_355.ipynb"
(root/"RusaAi_Gratis_Holistik_355.ipynb").write_text(json.dumps(nb,ensure_ascii=False,indent=1)+"\n")
