import json, os, subprocess, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from joaat import joaat_exact
from namehash import exe_names

CLI = [sys.executable, os.path.join(ROOT, "namehash.py")]


def test_exe_names_skips_comments_and_blanks():
    text = "# header\n# more\nCMloRoomDef\n\n  awards  \n"
    assert list(exe_names(text)) == ["CMloRoomDef", "awards"]


def test_build_exe_uses_case_sensitive_joaat():
    with tempfile.TemporaryDirectory() as d:
        src = os.path.join(d, "names_exe.txt")
        with open(src, "w") as f:
            f.write("# comment\nCMloRoomDef\nawards\n")
        out = os.path.join(d, "exe.json")
        subprocess.run(CLI + ["build-exe", src, "-o", out,
                              "--confirmed", os.path.join(d, "none.json")],
                       check=True, capture_output=True)
        table = json.load(open(out))
        assert table == {"0b1811f1": ["CMloRoomDef"],
                         f"{joaat_exact('awards'):08x}": ["awards"]}


def test_resolve_tier_order_confirmed_exe_candidate():
    a, b, c = (joaat_exact(n) for n in ("Alpha", "Beta", "Gamma"))
    with tempfile.TemporaryDirectory() as d:
        def write(name, data):
            p = os.path.join(d, name)
            with open(p, "w") as f:
                json.dump(data, f)
            return p
        conf = write("conf.json", {f"{a:08x}": ["Alpha"]})
        exe = write("exe.json", {f"{a:08x}": ["AlphaExe"], f"{b:08x}": ["Beta"]})
        cand = write("cand.json", {f"{b:08x}": ["BetaCand"], f"{c:08x}": ["Gamma"]})
        r = subprocess.run(CLI + ["resolve", "-d", cand, "--confirmed", conf, "--exe", exe,
                                  f"{a:08x}", f"{b:08x}", f"{c:08x}", "00000001"],
                           check=True, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        lines = r.stdout.splitlines()
        assert lines == [f"{a:08x}\tAlpha\t[confirmed]",
                         f"{b:08x}\tBeta\t[exe]",
                         f"{c:08x}\tGamma\t[candidate]"]
        assert "1 confirmed, 1 exe, 1 candidate, 1 unresolved" in r.stderr


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); print("ok", name)
    print("all exe tests pass")
