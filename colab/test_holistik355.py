import ast,json,re
from pathlib import Path
root=Path(__file__).resolve().parent
s="".join(json.loads((root/"RusaAi_Gratis_Holistik_355.ipynb").read_text())["cells"][1]["source"])
tree=ast.parse(s);names={"critical353","guard353","mode355","analysis354","prepare354","review354","budget355","jawab"}
env={"re":re};exec(compile(ast.Module(body=[x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name in names],type_ignores=[]),"<notebook>","exec"),env)
n=0
def ok(c):
 global n
 assert c
 n+=1
for mode,budget in [("analisis",512),("holistik",768),("evaluasi",768)]:
 q=env["prepare354"]("@"+mode+" proyek")
 ok(env["mode355"](q)==mode);ok(env["prepare354"](q)==q);ok(env["budget355"](mode)==budget)
 ok("belum terisi" in env["review354"]("TUJUAN: tujuan",mode))
 for bad in ["@"+mode,"@"+mode+" hitung margin"]:
  try:env["prepare354"](bad)
  except ValueError:n+=1
  else:raise AssertionError("blocked input passed")
ok(env["mode355"]("@holistikx")=="");ok(env["budget355"]("")==256)
class Fake:
 def tokenize(self,b,add_bos=False):return [0]*len(b)
 def create_chat_completion(self,**kw):
  self.kw=kw;return {"choices":[{"message":{"content":"hasil sintetis"}}]}
env["llm"]=Fake()
ok(env["jawab"](env["prepare354"]("@holistik proyek"),768)=="hasil sintetis");ok(env["llm"].kw["max_tokens"]==768)
try:env["jawab"]("x"*1200,768)
except ValueError:n+=1
else:raise AssertionError("context overflow")
ok("max_tokens=budget355(mode)" in s)
print(f"COLAB HOLISTIK 355: {n}/{n} PASS (fixture, no live model)")
