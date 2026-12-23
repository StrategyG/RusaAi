"""Redaksi anti-bocor: email, token, kunci, OTP tidak pernah keluar utuh."""
import re
_EMAIL=re.compile(r"([A-Za-z0-9._%+-])[A-Za-z0-9._%+-]*@([A-Za-z0-9.-]+\.[A-Za-z]{2,})")
_SECRET=re.compile(r"(?i)\b(password|passwd|token|secret|api[_-]?key|cookie|otp|authorization)\s*[:=]\s*\S+")
_BEARER=re.compile(r"(?i)bearer\s+[A-Za-z0-9._~+/=-]{8,}")
_LONG=re.compile(r"\b[A-Za-z0-9_\-]{32,}\b")
def mask_email(e):
    m=re.match(r"([^@])[^@]*@(.+)",str(e)); return f"{m.group(1)}***@{m.group(2)}" if m else "***"
def redact(v):
    if isinstance(v,dict): return {k:("[REDACTED]" if re.search(r"(?i)pass|token|secret|cookie|otp|api.?key|auth",str(k)) else redact(x)) for k,x in v.items()}
    if isinstance(v,(list,tuple)): return [redact(x) for x in v]
    if isinstance(v,str):
        # Bearer dulu: "Authorization: Bearer X" — bila _SECRET jalan
        # duluan ia hanya menelan kata Bearer dan token X lolos.
        s=_BEARER.sub("Bearer [REDACTED]",v); s=_SECRET.sub(lambda m:m.group(1)+"=[REDACTED]",s)
        s=_EMAIL.sub(lambda m:m.group(1)+"***@"+m.group(2),s); return _LONG.sub("[REDACTED]",s)
    return v
def contains_secret(v): return redact(v)!=v
