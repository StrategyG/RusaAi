from reportlab.pdfgen.canvas import Canvas
from reportlab.lib.pdfencrypt import StandardEncryption
from pathlib import Path
for name,n in {"kosong":1,"lolos":80,"berlebih":81,"kunci":2,"catatan":3}.items():
 c=Canvas(name+".pdf",invariant=1,encrypt=StandardEncryption("dummyFixture",canCopy=0) if name=="kunci" else None)
 for i in range(1,n+1):
  if name!="kosong" and not (name=="catatan" and i==1):
   c.drawString(36,760,"Rekap produk lokal halaman %d. Penanda Kode%03d."%(i,i))
  c.showPage()
 c.save()
Path("palsu.pdf").write_bytes(b"<html>Login form</html>")
Path("putus.pdf").write_bytes(b"%PDF-1.4\n%%EOF")

