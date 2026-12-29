"""Generate self-contained, no remote Python import; source is versioned here."""
import json
from pathlib import Path
root=Path(__file__).resolve().parent
core=(root/"flow_checkpoint352.py").read_text()
intro="""# RusaAi Flow · Proyek + Google Drive
Notebook interaktif gratis. Run setelah memilih tindakan. Login dan izin Drive oleh pengguna, bukan APK. Gunakan satu runtime penulis per proyek. Jangan beri izin Drive kepada notebook tak tepercaya. File proyek disimpan di MyDrive/RusaAi_Flow; tidak ada chat otomatis, kunci rahasia, server/tunnel, atau eksekusi kode proyek dari teks.

1. Buat proyek dengan ID unik dan daftar tugas (satu baris per tugas).
2. Kerjakan tugas aktif di notebook/komputer milik Anda. Tempel hanya artefak teks (kode, catatan, log yang telah dibersihkan), bukan rahasia.
3. Pilih Buat draf AI untuk meminta Qwen lokal di runtime CPU menyusun draf tugas aktif. Hasil langsung masuk checkpoint, tetapi tugas tetap menunggu pemeriksaan. Pilih Simpan progres untuk menyimpan draf tanpa menyelesaikan tugas. Pilih Selesaikan tahap hanya setelah Anda memeriksa bukti pengujian.
4. Jika runtime putus: buka notebook, pilih Pulihkan, masukkan ID yang sama lalu Run; checkpoint valid terakhir dan tugas berikutnya tampil. Jangan menjalankan ulang tugas A2A eksternal tanpa memeriksa ID dan status agent dahulu.
5. Copy laporan yang diperiksa ke RusaAi secara manual. Modul tidak menjalankan agent eksternal, commit, atau build otomatis. Kolom artefak/referensi kosong mempertahankan isi sebelumnya. File besar/biner tetap di Drive/GitHub milik Anda secara terpisah; simpan referensinya dalam artefak.

Checkpoint utuh diperiksa dengan SHA-256 dan pembacaan ulang; bukan tanda tangan atau jaminan sinkronisasi Google. File rusak tidak menimpa checkpoint lama, tetapi jika rantai putus atau bercabang pemulihan diblokir. Jangan mengedit file jurnal sendiri. Jangan simpan token/password/key; Drive bukan penyimpanan lokal HP. [FAQ Colab](https://research.google.com/colaboratory/intl/id/faq.html).
"""
form='''#@title Mode Flow — simpan atau lanjutkan proyek
tindakan = "Pulihkan" #@param ["Pulihkan","Buat proyek","Buat draf AI","Simpan progres","Selesaikan tahap"]
proyek = "proyek-demo" #@param {type:"string"}
daftar_tugas = "" #@param {type:"string"}
id_tugas = "" #@param {type:"string"}
artefak = "" #@param {type:"string"}
referensi_a2a = "" #@param {type:"string"}
bukti = "" #@param {type:"string"}
konfirmasi_simpan = False #@param {type:"boolean"}
# Read-only restore is permitted after manual Drive consent; writes require a
# separate explicit confirmation on each form run.
require(tindakan in ("Pulihkan","Buat proyek","Buat draf AI","Simpan progres","Selesaikan tahap"),"Tindakan salah.")
require(tindakan=="Pulihkan" or konfirmasi_simpan is True,"Centang konfirmasi untuk menyimpan teks pilihan ke Drive.")
require(isinstance(proyek,str) and bool(ID.fullmatch(proyek)),"ID proyek tidak sah.")
from google.colab import drive
drive.mount("/content/drive")
folder=Path("/content/drive/MyDrive")
require(folder.is_dir(),"Google Drive belum terpasang.")
journal=Journal(folder/"RusaAi_Flow",proyek)
if tindakan=="Pulihkan":
    result=journal.read()
elif tindakan=="Buat proyek":
    result=journal.create([line.strip() for line in daftar_tugas.splitlines() if line.strip()])
elif tindakan=="Buat draf AI":
    state,expected,_=journal.read()
    require(state is not None,"Proyek belum ada.")
    active=next((t for t in state["tasks"] if t["state"]=="menunggu"),None)
    require(active is not None and active["id"]==id_tugas,"Pilih ID tugas aktif.")
    pesan="Bantu menyusun draf untuk tugas berikut. Jangan mengklaim sudah menjalankan kode atau pengujian.\\nTugas: "+active["title"]+"\\nCatatan/draf yang dipilih: "+(artefak or active["artifact"])
    require(len(pesan)<=4000,"Ringkas catatan yang dipilih hingga muat dalam konteks.")
    __RUSA_AI_ENGINE__
    result=journal.update(id_tugas,hasil,referensi_a2a,expected=expected)
else:
    result=journal.update(id_tugas,artefak,referensi_a2a,bukti if tindakan=="Selesaikan tahap" else None)
report(result)
konfirmasi_simpan=False
'''
# Reuse the exact prior pinned CPU setup/inference cell. No user code is executed.
old=json.loads((root/"RusaAi_Gratis_Satu_Run.ipynb").read_text())
engine="".join(old["cells"][1]["source"])
engine=engine[engine.index("if not isinstance(pesan,str)"):]
form=form.replace("    __RUSA_AI_ENGINE__","\n".join("    "+line if line else "" for line in engine.splitlines()))
nb={"cells":[{"cell_type":"markdown","metadata":{},"source":intro.splitlines(True)},
             {"cell_type":"code","metadata":{},"execution_count":None,"outputs":[],"source":(form.split("# Read-only")[0]+core+"\n# Read-only"+form.split("# Read-only",1)[1]).splitlines(True)}],
    "metadata":{"colab":{"name":"RusaAi_Flow_Checkpoint.ipynb","provenance":[]},"kernelspec":{"display_name":"Python 3","name":"python3"},"language_info":{"name":"python"}},"nbformat":4,"nbformat_minor":0}
(root/"RusaAi_Flow_Checkpoint.ipynb").write_text(json.dumps(nb,ensure_ascii=False,indent=1)+"\n")
