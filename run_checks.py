"""
Murphix Regression Checks
=========================
Run:  python run_checks.py

Verifies the core engine pieces without needing the API server:
  1. AI JSON auto-repair (trailing commas, unclosed braces, wrapped prose)
  2. Agent input coercion (bare string / positional list -> signature)
  3. File operations (create/read/append/collision/rename/copy/delete)
  4. Fuzzy file-name resolution
  5. Candidate selection parser
Live API smoke tests run too if the server is up.
"""

import os
import sys
import shutil

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
os.chdir(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.getcwd())

PASS, FAIL = [], []


def check(name, fn):
    try:
        fn()
        PASS.append(name)
        print(f"  [PASS] {name}")
    except Exception as e:
        FAIL.append((name, str(e)))
        print(f"  [FAIL] {name}: {e}")


print("=" * 60)
print("MURPHIX REGRESSION CHECKS")
print("=" * 60)

# ---------- 1. JSON repair ----------
from ai_interface import clean_ai_response
from agent import _coerce_input

def t_repair_trailing_commas():
    r = clean_ai_response('{"a": [1, 2,]}')
    assert r == {"a": [1, 2]}, r

def t_repair_unclosed_braces():
    r = clean_ai_response('{"task": "t", "steps": [{"step": 1, "function": "f", "input": {"x": 1}]}')
    assert r and r["steps"][0]["function"] == "f", r

def t_repair_mismatched_closer():
    raw = '{"steps": [{"input": {"file_path": "x", "overwrite": false}]}'
    r = clean_ai_response(raw)
    assert r["steps"][0]["input"]["file_path"] == "x", r

def t_repair_prose_wrapped():
    r = clean_ai_response('Here you go:\n```json\n{"task": "hi", "steps": []}\n```\nDone!')
    assert r == {"task": "hi", "steps": []}, r

def t_repair_none():
    assert clean_ai_response(None) is None
    assert clean_ai_response("") is None

print("\n[1] AI JSON repair")
check("trailing commas", t_repair_trailing_commas)
check("unclosed braces", t_repair_unclosed_braces)
check("mismatched closer", t_repair_mismatched_closer)
check("prose/fence wrapped", t_repair_prose_wrapped)
check("None/empty safe", t_repair_none)

# ---------- 2. Input coercion ----------
from modules import file_management as fm

def t_coerce_string():
    def fake(file_path, max_chars=100): pass
    assert _coerce_input(fake, "notes.txt") == {"file_path": "notes.txt"}

def t_coerce_list():
    def fake(source, destination): pass
    assert _coerce_input(fake, ["a", "b"]) == {"source": "a", "destination": "b"}

def t_coerce_dict_passthrough():
    def fake(file_path): pass
    assert _coerce_input(fake, {"file_path": "x"}) == {"file_path": "x"}

print("\n[2] Agent input coercion")
check("bare string -> first param", t_coerce_string)
check("positional list -> params", t_coerce_list)
check("dict passthrough", t_coerce_dict_passthrough)

# ---------- 3. File operations ----------
TEST_DIR = os.path.join(os.getcwd(), "_regtest")
shutil.rmtree(TEST_DIR, ignore_errors=True)
os.makedirs(TEST_DIR, exist_ok=True)

def t_create():
    r = fm.create_file("reg_a.txt", path=TEST_DIR, content="hello reg")
    assert "reg_a.txt" in r, r

def t_read():
    r = fm.read_file(os.path.join(TEST_DIR, "reg_a.txt"))
    assert "hello reg" in r, r

def t_append():
    fm.append_to_file(os.path.join(TEST_DIR, "reg_a.txt"), "line two")
    r = fm.read_file(os.path.join(TEST_DIR, "reg_a.txt"))
    assert "line two" in r, r

def t_collision():
    r = fm.create_file("reg_a.txt", path=TEST_DIR, content="x")
    assert "reg_a (2).txt" in r, r

def t_rename():
    r = fm.rename_file(os.path.join(TEST_DIR, "reg_a.txt"), "reg_b.txt")
    assert "reg_b" in r, r

def t_copy():
    r = fm.copy_file(os.path.join(TEST_DIR, "reg_b.txt"), os.path.join(TEST_DIR, "reg_c.txt"))
    assert os.path.isfile(os.path.join(TEST_DIR, "reg_c.txt")), r

def t_delete():
    r = fm.delete_file(os.path.join(TEST_DIR, "reg_c.txt"))
    assert not os.path.exists(os.path.join(TEST_DIR, "reg_c.txt")), r

def t_delete_gone():
    r = fm.delete_file(os.path.join(TEST_DIR, "ghost.txt"))
    assert "not found" in r.lower(), r

print("\n[3] File operations")
check("create with content", t_create)
check("read", t_read)
check("append", t_append)
check("collision -> (2)", t_collision)
check("rename", t_rename)
check("copy", t_copy)
check("delete", t_delete)
check("delete missing = friendly", t_delete_gone)

# ---------- 4. Fuzzy resolution ----------
def t_fuzzy_underscore():
    # reg_b.txt exists in TEST_DIR; "reg b" (space) should find it
    hit = fm.find_file_by_name("reg b", search_dirs=[TEST_DIR])
    assert hit and hit.endswith("reg_b.txt"), hit

def t_fuzzy_token():
    # "txt" is a real token in the filename; loose all-tokens match
    hit = fm.find_file_by_name("reg_b txt", search_dirs=[TEST_DIR])
    assert hit and "reg_b" in hit, hit

print("\n[4] Fuzzy name resolution")
check("space vs underscore", t_fuzzy_underscore)
check("token subset", t_fuzzy_token)

# ---------- 5. Candidate selection ----------
def t_selection():
    fm._last_candidates = [
        os.path.join(TEST_DIR, "reg_b.txt"),
        os.path.join(TEST_DIR, "reg_a (2).txt"),
    ]
    assert "reg_b" in fm.open_from_candidates("1")
    assert "reg_a (2)" in fm.open_from_candidates("second")
    assert "2 file" in fm.open_from_candidates("all").lower() or "2 file" in fm.open_from_candidates("1 and 2")
    assert "couldn't match" in fm.open_from_candidates("zzz").lower()

print("\n[5] Candidate selection")
check("number / ordinal / all / garbage", t_selection)

# ---------- cleanup ----------
shutil.rmtree(TEST_DIR, ignore_errors=True)

# ---------- 6. Live API (optional) ----------
print("\n[6] Live API smoke (if server running)")
def t_live():
    import json
    import urllib.request
    with urllib.request.urlopen("http://127.0.0.1:8765/api/health", timeout=5) as r:
        assert json.loads(r.read())["status"] == "healthy"

try:
    check("health endpoint", t_live)
except Exception:
    print("  [SKIP] server not running")

# ---------- summary ----------
print("\n" + "=" * 60)
print(f"RESULTS: {len(PASS)} passed, {len(FAIL)} failed")
for name, err in FAIL:
    print(f"  FAILED: {name} -> {err}")
print("=" * 60)
sys.exit(1 if FAIL else 0)
