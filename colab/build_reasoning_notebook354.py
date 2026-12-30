"""Build a bounded analysis mode in the free interactive notebook; no backend."""
import json
from pathlib import Path
root=Path(__file__).resolve().parent
nb=json.loads((root/"RusaAi_Gratis_Satu_Run_353.ipynb").read_text())
intro="".join(nb["cells"][0]["source"])
nb["cells"][0]["source"]=("# Penalaran terstruktur 3.54\n"
    "Tempel draf dari APK atau awali pesan dengan @analisis. Model CPU sama; "
    "maksimum 512 token keluaran analisis, tujuh bagian dicek secara deterministik. "
    "Kelengkapan format bukan bukti benar; analisis kritis ditahan. Satu inferensi per Run, tidak ada eksekusi eksternal.\n\n"+intro).splitlines(True)
s="".join(nb["cells"][1]["source"])
old='if pesan.strip(): guard353(pesan)\nif not isinstance(pesan,str) or len(pesan)>4000:'
new='''def analysis354(t):
    return isinstance(t,str) and (t.strip().lower().startswith("@analisis ") or t.strip().lower().startswith("@analisis\\n") or t.startswith("[Analisis terstruktur 3.54]\\n"))
def prepare354(t):
    if not isinstance(t,str) or len(t)>4000: raise ValueError("Pesan terlalu panjang atau bukan teks.")
    if t.strip(): guard353(t)
    if analysis354(t) and not t.startswith("[Analisis terstruktur 3.54]\\n"):
        t="[Analisis terstruktur 3.54]\\nJawab dengan subjudul TUJUAN:, DATA:, ASUMSI:, OPSI:, RISIKO:, UJI:, KESIMPULAN:. Pisahkan data dari dugaan; alternatif, trade-off, tes. Jangan mengaku bertindak atau memverifikasi data.\\n\\nData pengguna:\\n"+t
    if len(t)>4000: raise ValueError("Analisis lebih dari batas teks. Ringkas dulu.")
    return t
def review354(t):
    headings=("TUJUAN","DATA","ASUMSI","OPSI","RISIKO","UJI","KESIMPULAN")
    lines=t.splitlines()
    missing=[h for h in headings if not any(re.match(r"^[ \\t]*(?:#{1,4}[ \\t]*)?(?:\\*\\*)?"+h+r"(?:\\*\\*)?[ \\t]*:[ \\t]*(?:\\*\\*)?[^\\s].{2,}$",line,re.I) for line in lines)]
    return "Draf analisis belum diverifikasi"+(" · bagian belum terisi: "+", ".join(missing) if missing else " · format lengkap, bukan validasi fakta")
pesan=prepare354(pesan)
if not isinstance(pesan,str) or len(pesan)>4000:'''
assert old in s;s=s.replace(old,new,1)
old='''    if len(llm.tokenize(prompt.encode("utf-8"),add_bos=False))>1600:
        raise ValueError("Pesan terlalu banyak token; ringkas dahulu.")'''
new='''    if max_tokens not in (16,256,512):
        raise ValueError("Batas keluaran tidak sah.")
    # Keep 128 token reserve for ChatML framing and future special tokens.
    if len(llm.tokenize(prompt.encode("utf-8"),add_bos=False))+max_tokens>1920:
        raise ValueError("Pesan terlalu banyak token; ringkas dahulu.")'''
assert old in s;s=s.replace(old,new,1)
old='''    hasil=jawab(pesan)
    print("HASIL COLAB (periksa dan salin manual):")
    print(hasil)'''
new='''    mendalam=analysis354(pesan)
    hasil=jawab(pesan,max_tokens=512 if mendalam else 256)
    print(review354(hasil) if mendalam else "HASIL COLAB (periksa dan salin manual):")
    print(hasil)'''
assert old in s;s=s.replace(old,new,1)
nb["cells"][1]["source"]=s.splitlines(True)
nb["metadata"]["colab"]["name"]="RusaAi_Gratis_Analisis_354.ipynb"
(root/"RusaAi_Gratis_Analisis_354.ipynb").write_text(json.dumps(nb,ensure_ascii=False,indent=1)+"\n")
