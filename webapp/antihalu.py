"""Gerbang anti-halu matematika saja: Bayesian, Monte Carlo, deterministik.
Model bahasa hanya penulis; matematika penjaga gerbang. Tanpa dependensi."""
import ast, math, operator, random, re

SYSTEM_PROMPT = (
 "Jawab bahasa Indonesia ringkas. WAJIB jujur: bila tidak tahu atau tidak "
 "yakin, katakan 'Saya tidak tahu' — dilarang mengarang nama, buku, "
 "undang-undang, pasal, sitasi, angka, atau fakta. Koreksi premis salah. "
 "Bedakan fakta terbukti dari dugaan; dugaan labeli 'belum terverifikasi'. "
 "Untuk opini, saran, draf, dan obrolan non-faktual jawab langsung "
 "membantu, jangan menjawab 'Saya tidak tahu'. Pertanyaan menurutmu "
 "wajib dijawab dengan pilihan dan alasan singkat.")

class BayesianTrust:
    """Skor kepercayaan Beta(alpha,beta) per sumber/agent dari bukti nyata."""
    def __init__(self, alpha=2.0, beta=2.0): self.alpha, self.beta = alpha, beta
    def update(self, benar): 
        if benar: self.alpha += 1
        else: self.beta += 1
        return self.mean
    @property
    def mean(self): return self.alpha / (self.alpha + self.beta)

_TRUST = {}
def trust(source):
    return _TRUST.setdefault(source, BayesianTrust())
def record_outcome(source, benar): return trust(source).update(benar)

def monte_carlo_halu(p_halu_dasar=0.15, kepercayaan=0.5, n=2000, seed=42):
    """Peluang halu jalur: simulasi seeded, dapat direproduksi.
    Kepercayaan Bayesian tinggi menurunkan peluang efektif."""
    p = max(0.0, min(1.0, p_halu_dasar * (1.5 - kepercayaan)))
    rng = random.Random(seed)
    return sum(1 for _ in range(n) if rng.random() < p) / n

_OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
        ast.Div: operator.truediv, ast.Mod: operator.mod, ast.Pow: operator.pow,
        ast.USub: operator.neg, ast.UAdd: operator.pos}
def _eval(node):
    if isinstance(node, ast.Expression): return _eval(node.body)
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)): return node.value
    if isinstance(node, ast.BinOp) and type(node.op) in _OPS:
        a, b = _eval(node.left), _eval(node.right)
        if isinstance(node.op, ast.Pow) and abs(b) > 12: raise ValueError("pangkat")
        return _OPS[type(node.op)](a, b)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _OPS: return _OPS[type(node.op)](_eval(node.operand))
    raise ValueError("bukan hitungan aman")

def deterministic_arithmetic(message):
    """Hitungan pola murni -> jawaban pasti (halu nol), selain itu None."""
    m = re.search(r"(-?\d+(?:[.,]\d+)?(?:\s*[-+*/x×:()]\s*-?\d+(?:[.,]\d+)?)+)", message or "")
    if not m: return None
    expr = m.group(1).replace("x", "*").replace("×", "*").replace(":", "/").replace(",", ".")
    try: val = _eval(ast.parse(expr, mode="eval"))
    except Exception: return None
    if isinstance(val, float) and val.is_integer(): val = int(val)
    return "%s = %s" % (m.group(1).strip(), val)

_FACTUAL = re.compile(r"\b(siapa|kapan|di mana|berapa|apa|pasal|undang|penulis|presiden|tertinggi|terpanjang|terbesar|ibu kota)\b", re.I)
def gate(message, source="model_gguf_lokal", ambang=0.10):
    """Keputusan gerbang: peluang halu Monte Carlo + label wajib."""
    p = monte_carlo_halu(kepercayaan=trust(source).mean)
    factual = bool(_FACTUAL.search(message or ""))
    return {"peluang_halu": round(p, 4), "faktual": factual,
            "label_belum_terverifikasi": factual and p > ambang,
            "kepercayaan_bayesian": round(trust(source).mean, 4)}
