"""Registry akun: hanya label+email+platform. Password/token/cookie/OTP DITOLAK, tak disimpan."""
import json,os,re
from .redact import mask_email
_FORBIDDEN={"password","passwd","token","secret","cookie","otp","api_key","apikey","authorization","session"}
class AccountRegistry:
    def __init__(self,path=None):
        self.path=path or os.path.join(os.path.dirname(__file__),"..","storage","accounts.json")
        self.path=os.path.abspath(self.path)
    def _load(self):
        try: return json.load(open(self.path,encoding="utf-8"))
        except Exception: return {}
    def _save(self,d):
        os.makedirs(os.path.dirname(self.path),exist_ok=True)
        tmp=self.path+".tmp"; json.dump(d,open(tmp,"w",encoding="utf-8"),indent=2); os.replace(tmp,self.path)
        try: os.chmod(self.path,0o600)
        except OSError: pass
    def register(self,label,email,platform,**extra):
        bad=_FORBIDDEN & {k.casefold() for k in extra}
        if bad: raise ValueError("field rahasia ditolak: "+",".join(sorted(bad)))
        if extra: raise ValueError("field tak dikenal ditolak")
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+",str(email)): raise ValueError("email tidak valid")
        if not re.fullmatch(r"[A-Za-z0-9_.-]{1,64}",str(label)): raise ValueError("label tidak valid")
        d=self._load(); d[label]={"email":email,"platform":str(platform)[:64]}; self._save(d)
        return {"label":label,"email_masked":mask_email(email),"platform":str(platform)[:64],"password_stored":False}
    def list_masked(self):
        return [{"label":k,"email_masked":mask_email(v["email"]),"platform":v["platform"]} for k,v in sorted(self._load().items())]
    def namespace(self,label):
        """Isolasi per akun: folder kerja terpisah, tak berbagi sesi."""
        if label not in self._load(): raise KeyError("akun tak terdaftar")
        return os.path.join(os.path.dirname(self.path),"accounts",label)
