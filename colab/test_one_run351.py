"""Actual CPU integration test of the notebook, no Colab account or website."""
import ast,contextlib,io,json,os,pathlib,tempfile
p=pathlib.Path(__file__).with_name("RusaAi_Gratis_Satu_Run.ipynb")
nb=json.loads(p.read_text())
cells=[c for c in nb["cells"] if c["cell_type"]=="code"]
assert len(cells)==1
src="".join(cells[0]["source"])
ast.parse(src)
assert src.count('pesan = "" #@param')==1
g={}
with tempfile.TemporaryDirectory(prefix="rusaai-one-run-") as d:
    old=os.getcwd();os.chdir(d)
    def run(msg):
        output=io.StringIO()
        with contextlib.redirect_stdout(output):
            exec(compile(src.replace('pesan = "" #@param',f'pesan = {msg!r} #@param'),str(p),'exec'),g)
        out=output.getvalue();print(out,end="");return out
    try:
        first=run("Jawab angka saja: 4 + 3 = ?")
        assert "Uji awal: 5" in first and g["hasil"]=="7"
        first_engine=g["llm"]
        print("PASS: one cell downloads/validates/loads and returns 7")
        second=run("Jawab angka saja: 2 + 3 = ?")
        assert g["llm"] is first_engine and g["hasil"]=="5"
        print("PASS: repeat keeps engine, returns 5")
        empty=run("")
        assert "HASIL COLAB" not in empty and "hasil" not in g and g["llm"] is first_engine
        print("PASS: empty no prompt inference")
        try:run("x"*4001)
        except ValueError:print("PASS: oversize rejected")
        else:raise AssertionError("oversize not rejected")
        print("COLAB SINGLE CELL: 4/4 PASS (real local CPU, not Google login)")
    finally:
        if g.get("llm") is not None:g["llm"].close()
        os.chdir(old)
