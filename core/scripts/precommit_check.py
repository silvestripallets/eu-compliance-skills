#!/usr/bin/env python3
"""precommit_check - look for real data in what is about to be committed, and in the history already there.

Python 3.9+, standard library only (git must be on the PATH; gitleaks is used when it is installed).
For the maintainers of this repository.  It reads and reports; it changes nothing, sends nothing and never
shows the text it matched, because the output of a public repository's CI is public.

What it looks at, with the same rules as tests/test_no_private_data.py (the file is loaded from the tests
folder, so this script needs the whole repository, not core/scripts alone):
  --staged    the staged version of every added or changed text file: e-mail addresses outside the
              reserved example domains, drive and network paths, IBAN, VAT and tax-code shapes, telephone
              numbers and every term of the local ``private/denylist.txt`` (a gitignored file).
  --history   every line ever added in any commit on any branch, with the same rules, and the author and
              committer e-mail address of every commit: each must end with @users.noreply.github.com.
  --gitleaks  ``gitleaks git --staged --redact`` when gitleaks is installed (WARN when it is not).
With no option it runs --staged and --gitleaks.  Install it as a git hook with hooks/git/pre-commit.

Output lines: ``PASS|WARN|FAIL <CODE> <message>``.  Exit: 0 no FAIL, 1 FAIL, 2 usage / IO error.
"""
import argparse
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import types

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NOREPLY = "@users.noreply.github.com"


def _git(args, cwd, check=True):
    r = subprocess.run(["git"] + args, cwd=cwd, capture_output=True)
    if check and r.returncode != 0:
        raise RuntimeError("git %s failed: %s" % (" ".join(args[:2]), r.stderr.decode("utf-8", "replace").strip()[:200]))
    return r.stdout


def _rules(root):
    """Load scan_line and load_denylist from the privacy test of the repository at *root*."""
    path = os.path.join(root, "tests", "test_no_private_data.py")
    if not os.path.isfile(path):
        raise FileNotFoundError("tests/test_no_private_data.py not found under %s" % root)
    spec = importlib.util.spec_from_file_location("_privacy_rules", path)
    mod = importlib.util.module_from_spec(spec)
    had_pytest = False
    try:
        import pytest  # noqa: F401
        had_pytest = True
    except Exception:  # missing or broken: the rules file only uses it for test decorators
        stub = types.ModuleType("pytest")

        class _Mark:
            def __getattr__(self, _name):
                return lambda *a, **k: (lambda f: f)
        stub.mark = _Mark()
        sys.modules["pytest"] = stub
    try:
        spec.loader.exec_module(mod)
    finally:
        if not had_pytest:
            sys.modules.pop("pytest", None)
    deny = mod.load_denylist(__import__("pathlib").Path(root) / "private" / "denylist.txt")
    return mod.scan_line, deny


def _is_text(data):
    return b"\x00" not in data[:8192]


def check_staged(root):
    scan_line, deny = _rules(root)
    res = []
    names = _git(["diff", "--cached", "--name-only", "--diff-filter=ACM", "-z"], root).split(b"\0")
    n_files = 0
    for raw in names:
        if not raw:
            continue
        name = raw.decode("utf-8", "replace")
        data = _git(["show", ":" + name], root, check=False)
        if not data or not _is_text(data) or len(data) > 2000000:
            continue
        n_files += 1
        for rule in scan_line(name, deny):
            res.append(("FAIL", "PRIVACY_STAGED", "%s: %s (in the file name)" % (name, rule)))
        for n, line in enumerate(data.decode("utf-8", "replace").splitlines(), start=1):
            for rule in scan_line(line, deny):
                res.append(("FAIL", "PRIVACY_STAGED", "%s:%d  %s" % (name, n, rule)))
    if not any(r[0] == "FAIL" for r in res):
        res.append(("PASS", "PRIVACY_STAGED", "%d staged text file(s) checked, nothing found" % n_files))
    return res


def check_history(root):
    scan_line, deny = _rules(root)
    res = []
    out = _git(["log", "--all", "--no-color", "--unified=0", "--format=%x01%H %ae %ce", "-p"], root)
    commit, n_lines, n_commits = "", 0, 0
    for raw in out.decode("utf-8", "replace").splitlines():
        if raw.startswith("\x01"):
            n_commits += 1
            parts = raw[1:].split()
            commit = parts[0][:10] if parts else "?"
            for who, addr in (("author", parts[1] if len(parts) > 1 else ""), ("committer", parts[2] if len(parts) > 2 else "")):
                if not addr.lower().endswith(NOREPLY):
                    res.append(("FAIL", "PRIVACY_HISTORY_IDENTITY", "commit %s: the %s e-mail address is not a GitHub no-reply address" % (commit, who)))
            continue
        if raw.startswith("+") and not raw.startswith("+++"):
            n_lines += 1
            for rule in scan_line(raw[1:], deny):
                res.append(("FAIL", "PRIVACY_HISTORY", "commit %s: an added line matches %s" % (commit, rule)))
    if not any(r[0] == "FAIL" for r in res):
        res.append(("PASS", "PRIVACY_HISTORY", "%d commit(s), %d added line(s) checked, nothing found" % (n_commits, n_lines)))
    return res


def check_gitleaks(root):
    exe = shutil.which("gitleaks")
    if not exe:
        return [("WARN", "GITLEAKS_MISSING", "gitleaks is not installed: secrets were not checked here (CI runs it)")]
    r = subprocess.run([exe, "git", "--staged", "--redact", "--no-banner", "--exit-code", "1"], cwd=root, capture_output=True)
    if r.returncode == 0:
        return [("PASS", "GITLEAKS", "gitleaks found nothing in the staged changes")]
    return [("FAIL", "GITLEAKS", "gitleaks exit code %d on the staged changes (run it by hand for the redacted report)" % r.returncode)]


# --------------------------------------------------------------------------
# selftest: a throw-away repository with planted defects
# --------------------------------------------------------------------------
def run_selftest():
    out = []
    if not shutil.which("git"):
        return [("FAIL", "SELFTEST_NOGIT", "git is not on the PATH")]
    at = "@"
    bad_mail = "info" + at + "azienda-reale.it"
    noreply = "bot" + NOREPLY
    with tempfile.TemporaryDirectory() as tmp:
        os.makedirs(os.path.join(tmp, "tests"))
        shutil.copy(os.path.join(ROOT, "tests", "test_no_private_data.py"), os.path.join(tmp, "tests"))
        os.makedirs(os.path.join(tmp, "private"))

        def git(*a, env=None):
            e = dict(os.environ, GIT_AUTHOR_NAME="t", GIT_COMMITTER_NAME="t", GIT_AUTHOR_EMAIL=noreply,
                     GIT_COMMITTER_EMAIL=noreply, GIT_CONFIG_GLOBAL=os.devnull, GIT_CONFIG_SYSTEM=os.devnull)
            e.update(env or {})
            r = subprocess.run(["git"] + list(a), cwd=tmp, capture_output=True, env=e)
            return r

        def write(name, text):
            with open(os.path.join(tmp, name), "w", encoding="utf-8", newline="") as fh:
                fh.write(text)

        def case(name, res, code, want_fail):
            got = any(r[0] == "FAIL" and r[1] == code for r in res)
            ok = got == want_fail
            label = "SELFTEST_CAUGHT" if want_fail else "SELFTEST_CLEAN"
            out.append(("PASS" if ok else "FAIL", label if ok else "SELFTEST_MISSED", "%s -> %s" % (name, code if want_fail else "no FAIL")))

        git("init", "-q")
        write("ok.md", "Example Pallets Ltd writes to someone" + at + "example.com.\n")
        git("add", "ok.md")
        case("a clean staged file", check_staged(tmp), "PRIVACY_STAGED", False)
        write("bad.md", "Scrivere a " + bad_mail + " per ogni dubbio.\n")
        git("add", "bad.md")
        case("a real-looking address in a staged file", check_staged(tmp), "PRIVACY_STAGED", True)
        findings = " ".join(r[2] for r in check_staged(tmp))
        out.append(("PASS" if "azienda-reale" not in findings else "FAIL", "SELFTEST_CLEAN", "findings do not show the matched text"))
        git("rm", "-q", "--cached", "bad.md")
        os.unlink(os.path.join(tmp, "bad.md"))
        write(os.path.join("private", "denylist.txt"), "bianchi\n")
        write("deny.md", "Nel tono ricordare Bianchi sempre.\n")
        git("add", "deny.md")
        case("a term of the local denylist in a staged file", check_staged(tmp), "PRIVACY_STAGED", True)
        git("rm", "-q", "--cached", "deny.md")
        os.unlink(os.path.join(tmp, "deny.md"))
        os.unlink(os.path.join(tmp, "private", "denylist.txt"))
        git("commit", "-q", "-m", "first")
        case("a clean history", check_history(tmp), "PRIVACY_HISTORY", False)
        write("later.md", "Telefono " + " ".join(["+39", "0461", "123456"]) + "\n")
        git("add", "later.md")
        git("commit", "-q", "-m", "second")
        write("later.md", "nothing here\n")
        git("add", "later.md")
        git("commit", "-q", "-m", "third")
        case("a telephone number added in an earlier commit and removed later", check_history(tmp), "PRIVACY_HISTORY", True)
        write("who.md", "x\n")
        git("add", "who.md")
        git("commit", "-q", "-m", "fourth", env={"GIT_AUTHOR_EMAIL": "someone" + at + "private-host.it"})
        case("an author address that is not a no-reply address", check_history(tmp), "PRIVACY_HISTORY_IDENTITY", True)
    return out


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        prog="precommit_check.py",
        description="Look for real data in the staged changes and in the history, and run gitleaks on the staged changes. "
                    "Read-only; never shows the matched text. Exit: 0 pass, 1 FAIL, 2 usage/IO error.")
    ap.add_argument("--staged", action="store_true", help="scan the staged files (default)")
    ap.add_argument("--history", action="store_true", help="scan every added line in every commit, and the commit identities")
    ap.add_argument("--gitleaks", action="store_true", help="run gitleaks on the staged changes (default; WARN if not installed)")
    ap.add_argument("--root", default=ROOT, help="repository to check (default: this one)")
    ap.add_argument("--selftest", action="store_true", help="plant defects in a throw-away repository and check each is caught")
    args = ap.parse_args(argv)
    if args.selftest:
        res = run_selftest()
        for level, code, msg in res:
            print("%s %s %s" % (level, code, msg))
        ok = all(r[0] == "PASS" for r in res)
        print("%s PRECOMMIT_SELFTEST %d checks" % ("PASS" if ok else "FAIL", len(res)))
        return 0 if ok else 1
    chosen = [n for n in ("staged", "history", "gitleaks") if getattr(args, n)] or ["staged", "gitleaks"]
    res = []
    try:
        for name in chosen:
            res += {"staged": check_staged, "history": check_history, "gitleaks": check_gitleaks}[name](args.root)
    except (OSError, RuntimeError) as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 2
    for r in res:
        print("%s %s %s" % r)
    failed = any(r[0] == "FAIL" for r in res)
    print("%s PRECOMMIT_SUMMARY %s" % ("FAIL" if failed else "PASS", "do not commit" if failed else "nothing found"))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
