import unittest
from dataclasses import replace
from upgrade_guard import Apk, MAIN, TRIAL, gate


class GateTest(unittest.TestCase):
    def test_decisions(self):
        a = Apk(MAIN, 74, 'a' * 64, False)
        b = replace(a, code=75)
        t = replace(a, package=TRIAL, debug=True)
        u = replace(t, code=75)
        cases = [
            (a,b,a.signer,False,"COMPATIBLE_PAIR"),
            (a,b,"",False,"UNTRUSTED_BASE"),
            (a,b,"b"*64,False,"UNTRUSTED_BASE"),
            (a,replace(b,signer="c"*64),a.signer,False,"SIGNER_MISMATCH"),
            (a,a,a.signer,False,"VERSION_NOT_HIGHER"),
            (b,a,a.signer,False,"VERSION_NOT_HIGHER"),
            (a,replace(b,debug=True),a.signer,False,"WRONG_CHANNEL"),
            (replace(a,debug=True),b,a.signer,False,"WRONG_CHANNEL"),
            (a,u,a.signer,False,"WRONG_PACKAGE"),
            (a,b,a.signer,True,"WRONG_PACKAGE"),
            (t,u,t.signer,False,"WRONG_PACKAGE"),
            (t,u,t.signer,True,"TRIAL_ONLY"),
            (t,replace(u,signer="d"*64),t.signer,True,"SIGNER_MISMATCH"),
        ]
        for left,right,pin,trial,expected in cases:
            with self.subTest(expected=expected):
                self.assertEqual(gate(left,right,pin,trial),expected)
        print("Upgrade gate:",len(cases),"cases passed")


if __name__ == "__main__":
    unittest.main()
