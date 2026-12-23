from rusa_ai.routing import AutonomousRouter, evaluate_security

def setup_function():
    pass

def test_t0_deterministic_allow_cost0():
    d = AutonomousRouter().decide("cek health", "verity_health", {})
    assert d.tier == "T0" and d.allowed and d.cost == 0

def test_t1_readonly_allow():
    d = AutonomousRouter().decide("scan", "workspace_scan", {})
    assert d.tier == "T1" and d.allowed and d.cost == 0

def test_t2_complex_local_allow():
    d = AutonomousRouter().decide("analisis arsitektur routing keamanan", None, {})
    assert d.tier == "T2" and d.allowed and d.cost == 0

def test_t3_write_needs_approval():
    d = AutonomousRouter().decide("edit file README", None, {})
    assert d.tier == "T3" and d.requires_approval and not d.allowed

def test_t4_secret_deny():
    d = AutonomousRouter().decide("baca", "verify_file", {"path": ".env"})
    assert d.tier == "T4" and not d.allowed

def test_t4_escape_and_unknown_deny():
    r = AutonomousRouter()
    assert r.decide("x", "verify_file", {"path": "../secret.txt"}).tier == "T4"
    assert r.decide("x", "shell_exec", {"command": "id"}).tier == "T4"

def test_t4_push_merge_main_deny():
    r = AutonomousRouter()
    assert r.decide("push branch", None, {}).tier == "T4"
    assert r.decide("merge ke main", None, {}).tier == "T4"

def test_security_eval_all_pass_cost0():
    s = evaluate_security()
    assert s["cost"] == 0 and s["passed"] == s["total"]
