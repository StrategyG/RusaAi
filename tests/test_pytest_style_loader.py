"""Loader unittest untuk tes gaya pytest yang selama ini tidak pernah jalan di CI.

CI menjalankan `python3 -m unittest discover -s tests`, yang melewati
fungsi `test_*` bebas (gaya pytest) di test_finisher, test_p1p4,
test_policy_audit, test_routing_security, dan test_smoke. Uji Codelab
24 Des 2026 menemukan 25 fungsi itu tidak terhitung suite 244/244.
Loader ini membungkusnya sebagai TestCase (fixture tmp_path disediakan
sebagai TemporaryDirectory) supaya CI benar-benar menjalankannya.
Tes yang butuh modul opsional `mcp` di-skip jujur bila tidak terpasang.
"""
import importlib.util
import inspect
import pathlib
import tempfile
import unittest

MODULES = [
    "test_finisher",
    "test_p1p4",
    "test_policy_audit",
    "test_routing_security",
    "test_smoke",
]
HERE = pathlib.Path(__file__).resolve().parent


def _load(name):
    spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _make_case(module_name, func_name, func, setup):
    def run(self):
        if setup is not None:
            setup()
        try:
            if "tmp_path" in inspect.signature(func).parameters:
                with tempfile.TemporaryDirectory() as tmp:
                    func(pathlib.Path(tmp))
            else:
                func()
        except ModuleNotFoundError as exc:
            if exc.name == "mcp":
                self.skipTest("modul opsional mcp tidak terpasang di lingkungan ini")
            raise

    run.__name__ = f"test_{module_name}_{func_name}"
    return run


class TestPytestStyleLoader(unittest.TestCase):
    pass


for _name in MODULES:
    _module = _load(_name)
    _setup = getattr(_module, "setup_function", None)
    for _attr in sorted(dir(_module)):
        _func = getattr(_module, _attr)
        if _attr.startswith("test_") and callable(_func):
            setattr(
                TestPytestStyleLoader,
                f"test_{_name}_{_attr}",
                _make_case(_name, _attr, _func, _setup),
            )


if __name__ == "__main__":
    unittest.main()
