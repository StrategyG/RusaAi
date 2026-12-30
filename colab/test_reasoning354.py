import ast,json,re
from pathlib import Path
root=Path(__file__).resolve().parent
s="".join(json.loads((root/"RusaAi_Gratis_Analisis_354.ipynb").read_text())["cells"][1]["source"])
tree=ast.parse(s)
names={"critical353","guard353","analysis354","prepare354","review354","jawab"}
node=ast.Module(body=[x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name in names],type_ignores=[])
env={"re":re};exec(compile(node,"<notebook-functions>","exec"),env)
check=0
def ok(cond):
 global check
 assert cond
 check+=1
ok(env["analysis354"]("@analisis proyek"));ok(not env["analysis354"]("@analisisx"))
p=env["prepare354"]("@analisis proyek");ok(p.startswith("[Analisis terstruktur 3.54]"));ok(env["prepare354"](p)==p)
for bad in ("@analisis hitung margin",123,"x"*4001):
 try:env["prepare354"](bad)
 except ValueError:check+=1
 else:raise AssertionError("invalid accepted")
ok("bagian belum terisi" in env["review354"]("TUJUAN: tujuan"))
ok("format lengkap, bukan validasi fakta" in env["review354"]("\n".join(h+": isi benar" for h in ["TUJUAN","DATA","ASUMSI","OPSI","RISIKO","UJI","KESIMPULAN"])))
class Fake:
 def tokenize(self,b,add_bos=False):return [0]*len(b)
 def create_chat_completion(self,**kw):
  self.kw=kw;return {"choices":[{"message":{"content":"hasil sintetis"}}]}
env["llm"]=Fake()
ok(env["jawab"](p,512)=="hasil sintetis");ok(env["llm"].kw["max_tokens"]==512)
for prompt,budget in [("x"*1500,512),("x",700)]:
 try:env["jawab"](prompt,budget)
 except ValueError:check+=1
 else:raise AssertionError("budget accepted")
ok('max_tokens=512 if mendalam else 256' in s)
print(f"COLAB REASONING 354: {check}/{check} PASS (fixture, no live model)")
