"""Versioned notebooks; guard runs before model setup, no server/API."""
import json
from pathlib import Path
root=Path(__file__).resolve().parent
guard=r'''
import re
def critical353(text):
    if not isinstance(text,str): return True
    return bool(re.search(r"\b(margin|markup|diskon|pajak|ppn|pph|profit|laba|rugi|modal|bunga|aritmetika|hitung|kebijakan|kepatuhan|aturan platform|terms of service|berapa persen|persentase|rasio|ditambah|dikurangi|dikali|dibagi)\b|\d\s*[+*/×÷-]\s*\d",text,re.I))
def guard353(text):
    if critical353(text):
        raise ValueError("Tugas kritis ditahan. Gunakan kode @hitung/@margin/@faq di APK dan simpan hasil/bukti; AI Colab tidak menghitung atau memutuskan kebijakan.")
'''
def save(source_name,dest_name,flow):
    nb=json.loads((root/source_name).read_text())
    intro="".join(nb["cells"][0]["source"])
    nb["cells"][0]["source"]=("# Deterministic-First 3.53\n"
        "Colab hanya menyusun draf nonkritis. Hitungan, margin, pajak, dan kebijakan dilakukan di APK lewat kode atau manusia. "
        "Input kritis ditahan sebelum model dimuat; tidak ada eksekusi kode pengguna. Gunakan APK @hitung, @margin, @faq, lalu simpan hasil yang diperiksa ke proyek. "
        "Hasil model bukan fakta/keputusan terverifikasi.\n\n"+intro).splitlines(True)
    src="".join(nb["cells"][1]["source"])
    if flow:
        # same schema/root and transition rules as 3.52: existing project recoverable
        mark='    pesan="Bantu menyusun draf untuk tugas berikut.'
        assert mark in src
        src=src.replace(mark,"\n".join("    "+x if x else "" for x in guard.splitlines())+
            '\n    guard353(active["title"]+"\\n"+(artefak or active["artifact"]))\n'+mark,1)
    else:
        mark='if not isinstance(pesan,str) or len(pesan)>4000:'
        assert mark in src
        src=src.replace(mark,guard+"\nif pesan.strip(): guard353(pesan)\n"+mark,1)
    nb["cells"][1]["source"]=src.splitlines(True)
    nb["metadata"]["colab"]["name"]=dest_name
    (root/dest_name).write_text(json.dumps(nb,ensure_ascii=False,indent=1)+"\n")
save("RusaAi_Gratis_Satu_Run.ipynb","RusaAi_Gratis_Satu_Run_353.ipynb",False)
save("RusaAi_Flow_Checkpoint.ipynb","RusaAi_Flow_Checkpoint_353.ipynb",True)
