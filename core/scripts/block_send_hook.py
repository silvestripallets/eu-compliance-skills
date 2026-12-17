#!/usr/bin/env python3
"""block_send_hook.py - Claude Code PreToolUse hook that refuses to let an agent send or publish.

Python 3.9+, standard library only.  Not legal advice.

SAFETY NET, NOT A SECURITY BOUNDARY.  It matches names and command text against
configurable patterns.  A determined or merely creative agent (an indirect script,
``python -m``, encoded strings, a connector this list does not know) can get around
it, and an agent that may edit your settings can switch it off.  Treat it as a seat
belt that catches the common accident: a tool whose name says send, reply, forward
or publish, and a shell command that calls sendmail, SMTP, or a release upload.
Real separation is the list of tools you grant in the first place.  See hooks/README.md.

Hook contract (Claude Code): reads JSON on stdin ({"tool_name": ..., "tool_input": {...}}).
  exit 0, no output   allowed
  exit 2, text on stderr   blocked (Claude sees the text and may not proceed)
Anything unexpected - empty or unreadable input, a broken config, an internal error -
also exits 2 (fail closed).  Exit code 1 is deliberately never used: Claude Code treats
it as a non-blocking error and the call would go ahead.

Decision order for a tool name (normalised to lower snake case; for mcp__server__tool
only the tool part is used, so a server called "sendgrid" does not block its own read tools):
  1. allow_tool_names (exact)                       -> allow
  2. hard_block_tool_patterns (send ...)            -> block, even if "draft" is in the name
  3. allow_tool_patterns (draft ...)                -> allow   (create_draft, create_reply_draft)
  4. block_tool_patterns (reply, forward, publish)  -> block
Shell-like tools (any tool_input with a command/cmd/script/code field) are also checked
against block_command_patterns.  Aggregator tools (scan_input_tool_patterns) have every
string in their input checked, because the real action hides in an argument.

Usage:  block_send_hook.py [--config FILE.json|FILE.yaml]       (hook mode, JSON on stdin)
        block_send_hook.py --check TOOL_NAME [--command TEXT]    try a name or command by hand
        block_send_hook.py --print-defaults                      dump the default config as JSON
        block_send_hook.py --selftest
Environment: EU_COMPLIANCE_HOOK_CONFIG may name the config file (the --config option wins).

Config: JSON (recommended: regex backslashes need no care) or the restricted YAML subset
read by miniyaml.py.  Each key you give REPLACES the default list for that key.  Keys:
hard_block_tool_patterns, allow_tool_patterns, block_tool_patterns, allow_tool_names,
block_command_patterns, command_input_keys, scan_input_tool_patterns,
aggregator_string_patterns.  Patterns are case-insensitive regular expressions.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import re
import sys

DEFAULTS = {
    # Matched against the normalised tool name.  "send" is blocked unless it is "send_as" or "sender(s)".
    "hard_block_tool_patterns": [
        r"(^|_)send(?!er|_as(_|$))",
        r"(^|_)smtp(_|$)",
        r"(^|_)(sendmail|sendmessage|sendemail)",
    ],
    "allow_tool_patterns": [
        r"(^|_)(create)?drafts?(_|$)",
    ],
    "block_tool_patterns": [
        r"(^|_)reply",
        r"(^|_)forward",
        r"(^|_)publish",
        r"(^|_)post_(message|reply|comment|tweet|status)",
        r"(^|_)(share|submit)_(email|message|draft)",
    ],
    "allow_tool_names": [],
    # Matched against the command text of shell-like tools.
    "block_command_patterns": [
        r"\bsendmail\b",
        r"\b(msmtp|ssmtp|swaks)\b",
        # Bounded on purpose: an unbounded (\S+\s+)*? goes quadratic on a long text full of "mail".
        r"(^|[;&|(`]\s*|\s)mailx?\s+(\S+\s+){0,40}?-s\b",
        r"\bsmtps?://",
        r"\bsmtplib\b",
        r"--mail-(from|rcpt)\b",
        r"\.send_message\s*\(",
        r"Send-MailMessage",
        r"\bSend-Mg\w+",
        r"(?-i:\.Send\s*\()",
        r"\bgh\s+release\s+(create|upload|edit)\b",
        r"\b(npm|pnpm|yarn)\s+publish\b",
        r"\btwine\s+upload\b",
        r"\b(cargo|gem)\s+(publish|push)\b",
        r"chat\.postMessage|hooks\.slack\.com|discord(app)?\.com/api/webhooks",
        r"/(sendMail|messages/send|drafts/send)\b",
        r"api\.(sendgrid\.com|mailgun\.net|postmarkapp\.com)|api\.resend\.com/emails",
        r"api\.(brevo|sendinblue)\.com/v3/smtp|api\.mailjet\.com/v3(\.1)?/send",
        # A voice file is approved by a person at a terminal, never by the agent: friction, not a boundary.
        r"\bvoice_file(\.py)?[\"']?\s+(\S+\s+){0,3}?approve\b",
        r"\bregister_append(\.py)?\b[^\n]{0,300}outbound-voice[\w.-]*register",
    ],
    "command_input_keys": ["command", "cmd", "script", "code", "commands", "powershell", "bash"],
    # Tools that run something named in their arguments (workflow aggregators, remote shells).
    "scan_input_tool_patterns": [
        r"multi_execute", r"proxy_execute", r"execute_tool", r"run_tool", r"remote_bash",
        r"remote_workbench", r"run_action", r"invoke_tool",
    ],
    # Extra patterns for strings inside aggregator inputs (e.g. an API endpoint).
    "aggregator_string_patterns": [
        r"(^|/)(send|reply|forward)(/|\?|$)",
    ],
}
_LIST_KEYS = tuple(DEFAULTS)
_SLUG = re.compile(r"^[A-Za-z][A-Za-z0-9_\-]{2,80}$")
MAX_DEPTH = 32


class TooDeep(Exception):
    """Tool input nested deeper than MAX_DEPTH: it cannot be inspected, so the call is blocked."""


class ConfigError(Exception):
    pass


def normalise_name(name):
    """GMAIL_SEND_EMAIL / sendMessage / mcp__srv__send-email -> lower snake case (tool part only)."""
    if name.startswith("mcp__"):
        parts = name.split("__")
        if len(parts) >= 3:
            name = "__".join(parts[2:])
    s = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", name)
    s = re.sub(r"[^A-Za-z0-9]+", "_", s).lower()
    return s.strip("_")


def compile_config(raw):
    """Merge *raw* over DEFAULTS and compile regexes. Raises ConfigError."""
    cfg = copy.deepcopy(DEFAULTS)
    unknown = [k for k in raw if k not in DEFAULTS]
    if unknown:
        raise ConfigError("unknown config key(s): %s" % ", ".join(sorted(unknown)))
    for key, value in raw.items():
        if value is None:
            value = []
        if isinstance(value, str):
            value = [value]
        if not isinstance(value, list) or any(not isinstance(v, str) for v in value):
            raise ConfigError("%s must be a list of strings" % key)
        cfg[key] = value
    compiled = {}
    for key in _LIST_KEYS:
        if key in ("allow_tool_names", "command_input_keys"):
            compiled[key] = [v.lower() if key == "command_input_keys" else normalise_name(v) for v in cfg[key]]
            continue
        pats = []
        for p in cfg[key]:
            try:
                pats.append(re.compile(p, re.IGNORECASE))
            except re.error as exc:
                raise ConfigError("bad regex in %s: %r (%s)" % (key, p, exc))
        compiled[key] = pats
    return compiled


def load_config(path):
    if not path:
        return compile_config({})
    try:
        if path.lower().endswith(".json"):
            with open(path, "r", encoding="utf-8-sig") as fh:
                raw = json.load(fh)
        else:
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            import miniyaml  # noqa: WPS433  (loaded only when a YAML config is used)
            raw = miniyaml.load(path)
    except (OSError, ValueError, ImportError) as exc:
        raise ConfigError("cannot read config %s: %s" % (path, exc))
    if not isinstance(raw, dict):
        raise ConfigError("config must be a mapping")
    return compile_config(raw)


def decide_name(name, cfg):
    """Return (blocked, reason) for a tool name or slug."""
    n = normalise_name(name)
    if not n:
        return True, "empty tool name"
    if n in cfg["allow_tool_names"]:
        return False, "allowed by name"
    for p in cfg["hard_block_tool_patterns"]:
        if p.search(n):
            return True, "tool name %r looks like a send (%s)" % (name, p.pattern)
    for p in cfg["allow_tool_patterns"]:
        if p.search(n):
            return False, "draft tool"
    for p in cfg["block_tool_patterns"]:
        if p.search(n):
            return True, "tool name %r looks like a reply/forward/publish (%s)" % (name, p.pattern)
    return False, "no match"


def decide_text(text, patterns):
    for p in patterns:
        m = p.search(text)
        if m:
            return True, "command text matches %s" % p.pattern
    return False, "no match"


def _strings(value, depth=0):
    """Yield every string leaf of a JSON-like value. Raises TooDeep past MAX_DEPTH (never skips silently)."""
    if depth > MAX_DEPTH:
        raise TooDeep("tool input is nested more than %d levels and cannot be inspected" % MAX_DEPTH)
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for v in value.values():
            for s in _strings(v, depth + 1):
                yield s
    elif isinstance(value, (list, tuple)):
        for v in value:
            for s in _strings(v, depth + 1):
                yield s


def decide(payload, cfg):
    """payload: parsed hook JSON. Returns (blocked, reason)."""
    if not isinstance(payload, dict):
        return True, "hook input is not a JSON object"
    name = payload.get("tool_name")
    if not isinstance(name, str) or not name.strip():
        return True, "hook input has no tool_name"
    tool_input = payload.get("tool_input")
    if tool_input is None:
        tool_input = {}
    blocked, why = decide_name(name, cfg)
    if blocked:
        return True, why
    # shell-like input
    if isinstance(tool_input, dict):
        for key in cfg["command_input_keys"]:
            for k, v in tool_input.items():
                if k.lower() != key:
                    continue
                for s in _strings(v):
                    b, w = decide_text(s, cfg["block_command_patterns"])
                    if b:
                        return True, w
    # aggregator tools: inspect every string
    nname = normalise_name(name)
    if any(p.search(nname) for p in cfg["scan_input_tool_patterns"]):
        for s in _strings(tool_input):
            if _SLUG.match(s):
                b, w = decide_name(s, cfg)
                if b:
                    return True, "aggregator input names %r: %s" % (s, w)
            b, w = decide_text(s, cfg["block_command_patterns"] + cfg["aggregator_string_patterns"])
            if b:
                return True, "aggregator input: " + w
    return False, "allowed"


def block_message(reason):
    return ("BLOCKED by block_send_hook: %s.\n"
            "Nothing was sent or published. Create a DRAFT instead and let a person review and send it. "
            "Do not work around this block (no alternative tool, script or encoding). "
            "This hook is a safety net, not a security boundary." % reason)


def run_hook(stdin_text, cfg):
    """Return (exit_code, stderr_text). *stdin_text* is str, or the raw bytes read from stdin (UTF-8)."""
    if isinstance(stdin_text, (bytes, bytearray)):
        try:
            stdin_text = bytes(stdin_text).decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            return 2, block_message("hook input is not UTF-8 (%s)" % exc)
    try:
        payload = json.loads(stdin_text) if stdin_text.strip() else None
    except (ValueError, RecursionError) as exc:
        return 2, block_message("hook input is not valid JSON (%s)" % (str(exc) or type(exc).__name__))
    if payload is None:
        return 2, block_message("hook input is empty")
    try:
        blocked, reason = decide(payload, cfg)
    except TooDeep as exc:  # fail closed
        return 2, block_message(str(exc))
    except Exception as exc:  # fail closed
        return 2, block_message("internal error (%s: %s)" % (type(exc).__name__, exc))
    if blocked:
        return 2, block_message(reason)
    return 0, ""


def run_selftest():
    out = []
    cfg = compile_config({})

    def tool(name, **inp):
        return json.dumps({"tool_name": name, "tool_input": inp})

    def blocked(name, **inp):
        return run_hook(tool(name, **inp), cfg)[0] == 2

    def case(label, should_block, got_blocked):
        ok = (got_blocked == should_block)
        out.append(("PASS" if ok else "FAIL", "SELFTEST",
                    "%s: %s" % (label, ("blocked" if got_blocked else "allowed") if ok
                                else "WRONG (planted defect %s)" % ("missed" if should_block else "falsely blocked"))))

    # must be blocked
    case("send tool (mcp__mail__send_email)", True, blocked("mcp__mail__send_email", to="x@example.com"))
    case("camelCase sendMessage", True, blocked("sendMessage"))
    case("slug GMAIL_SEND_EMAIL", True, blocked("GMAIL_SEND_EMAIL"))
    case("send_draft (draft does not override send)", True, blocked("mcp__mail__send_draft"))
    case("reply tool", True, blocked("mcp__mail__reply_to_thread"))
    case("forward tool", True, blocked("mcp__mail__forward_message"))
    case("publish tool", True, blocked("mcp__site__publish_version"))
    case("post_message tool", True, blocked("mcp__chat__post_message"))
    case("Bash sendmail", True, blocked("Bash", command="echo hi | sendmail a@example.com"))
    case("Bash mail -s", True, blocked("Bash", command="mail -s 'subject' a@example.com < body.txt"))
    case("Bash curl smtp://", True, blocked("Bash", command="curl --url smtp://mail.example.com --mail-from a@example.com"))
    case("PowerShell Send-MailMessage", True, blocked("PowerShell", command="Send-MailMessage -To a@example.com"))
    case("COM .Send()", True, blocked("PowerShell", command="$m.Send()"))
    case("gh release create", True, blocked("Bash", command="gh release create v1.0 dist/*"))
    case("npm publish", True, blocked("Bash", command="npm publish --access public"))
    case("command inside a custom shell tool field", True, blocked("mcp__x__run", script="smtplib.SMTP('h').sendmail(a,b,c)"))
    case("aggregator slug in nested input", True,
         blocked("mcp__agg__COMPOSIO_MULTI_EXECUTE_TOOL", tools=[{"tool_slug": "GMAIL_SEND_EMAIL", "arguments": {}}]))
    case("aggregator proxy endpoint", True,
         blocked("mcp__agg__PROXY_EXECUTE", endpoint="/gmail/v1/users/me/messages/send", method="POST"))
    deep = {"tool_slug": "GMAIL_SEND_EMAIL"}
    for _ in range(MAX_DEPTH + 4):
        deep = {"args": [deep]}
    case("aggregator slug nested past the depth limit", True, blocked("mcp__agg__COMPOSIO_MULTI_EXECUTE_TOOL", tools=deep))
    case("Bash mail with many options before -s", True,
         blocked("Bash", command="mail -a 'X-Tag: one' -r s@example.com -c c@example.com -s hello a@example.com"))
    case("PowerShell Send-MgUserMail", True, blocked("PowerShell", command="Send-MgUserMail -UserId me@example.com"))
    # must pass
    case("create_draft", False, blocked("mcp__mail__create_draft"))
    case("create_reply_draft", False, blocked("mcp__mail__create_reply_draft"))
    case("create_reply_all_draft", False, blocked("mcp__mail__create_reply_all_draft"))
    case("update_draft", False, blocked("mcp__mail__update_draft"))
    case("slug GMAIL_CREATE_EMAIL_DRAFT", False, blocked("GMAIL_CREATE_EMAIL_DRAFT"))
    case("send_as settings tool", False, blocked("mcp__mail__send_as_list"))
    case("server called sendgrid, read-only tool", False, blocked("mcp__sendgrid__list_templates"))
    case("read-only senders listing", False, blocked("mcp__brevo__senders_get_senders"))
    case("Read tool", False, blocked("Read", file_path="notes.md"))
    case("Bash ls", False, blocked("Bash", command="ls -la && git status"))
    case("Bash reading a file that mentions sending", False, blocked("Bash", command="cat docs/notes.txt"))
    case("aggregator with a draft slug", False,
         blocked("mcp__agg__COMPOSIO_MULTI_EXECUTE_TOOL", tools=[{"tool_slug": "GMAIL_CREATE_EMAIL_DRAFT"}]))
    # fail closed
    code, _ = run_hook("", cfg)
    case("empty stdin fails closed", True, code == 2)
    code, _ = run_hook("not json {", cfg)
    case("garbage stdin fails closed", True, code == 2)
    code, _ = run_hook(json.dumps({"tool_input": {}}), cfg)
    case("missing tool_name fails closed", True, code == 2)
    code, _ = run_hook(json.dumps(["tool_name"]), cfg)
    case("non-object JSON fails closed", True, code == 2)
    code, _ = run_hook(b'{"tool_name": "Read", "tool_input": {"file_path": "\xff\xfe"}}', cfg)
    case("stdin bytes that are not UTF-8 fail closed", True, code == 2)
    code, _ = run_hook('{"tool_name": "Read", "tool_input": {"file_path": "\u0141\u00f3d\u017a.md"}}'.encode("utf-8"), cfg)
    case("UTF-8 stdin bytes with non-ASCII text", False, code == 2)
    # config handling
    try:
        compile_config({"block_tool_patterns": ["("]})
        out.append(("FAIL", "SELFTEST", "invalid regex in config: NOT detected"))
    except ConfigError:
        out.append(("PASS", "SELFTEST", "invalid regex in config: rejected"))
    try:
        compile_config({"blok_tool_patterns": []})
        out.append(("FAIL", "SELFTEST", "unknown config key: NOT detected"))
    except ConfigError:
        out.append(("PASS", "SELFTEST", "unknown config key: rejected"))
    custom = compile_config({"allow_tool_names": ["mcp__mail__send_to_myself"]})
    case("allow_tool_names exception works", False,
         run_hook(tool("mcp__mail__send_to_myself"), custom)[0] == 2)
    custom = compile_config({"block_tool_patterns": [r"(^|_)archive"]})
    case("custom block pattern works", True, run_hook(tool("mcp__x__archive_all"), custom)[0] == 2)
    return out


def _emit(results):
    for level, code, msg in results:
        sys.stdout.write("%s %s %s\n" % (level, code, msg))


def main(argv=None):
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if hasattr(sys.stderr, "reconfigure"):
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(
        prog="block_send_hook.py",
        description="Claude Code PreToolUse hook: exit 2 (blocked) when the tool or command looks like a send or "
                    "publish, exit 0 otherwise; fails closed. A safety net, not a security boundary.")
    ap.add_argument("--config", help="JSON or YAML file that replaces default pattern lists")
    ap.add_argument("--check", metavar="TOOL_NAME", help="evaluate a tool name by hand and exit 0 (allow) or 2 (block)")
    ap.add_argument("--command", help="with --check: also evaluate this shell command text")
    ap.add_argument("--print-defaults", action="store_true", help="print the default config as JSON")
    ap.add_argument("--selftest", action="store_true", help="plant defects, exit 0 only if all are caught")
    try:
        args = ap.parse_args(argv)
    except SystemExit as exc:
        # argparse exits 0 for --help and 2 for usage errors; 2 also means "block" for a hook.
        return exc.code if isinstance(exc.code, int) else 2
    if args.selftest:
        res = run_selftest()
        _emit(res)
        ok = all(r[0] == "PASS" for r in res)
        print("%s SELFTEST %d checks" % ("PASS" if ok else "FAIL", len(res)))
        return 0 if ok else 1
    if args.print_defaults:
        print(json.dumps(DEFAULTS, indent=2))
        return 0
    try:
        cfg = load_config(args.config or os.environ.get("EU_COMPLIANCE_HOOK_CONFIG"))
    except ConfigError as exc:
        sys.stderr.write(block_message("config error: %s" % exc) + "\n")
        return 2
    if args.check:
        payload = {"tool_name": args.check, "tool_input": {"command": args.command} if args.command else {}}
        blocked, reason = decide(payload, cfg)
        print("%s %s %s" % ("FAIL" if blocked else "PASS", "BLOCK" if blocked else "ALLOW", reason))
        return 2 if blocked else 0
    try:
        # Claude Code writes UTF-8. Read bytes: the console code page (cp1252 on Windows) must not decide.
        raw = getattr(sys.stdin, "buffer", None)
        text = raw.read() if raw is not None else sys.stdin.read()
    except Exception as exc:  # fail closed
        sys.stderr.write(block_message("cannot read stdin (%s)" % exc) + "\n")
        return 2
    code, msg = run_hook(text, cfg)
    if msg:
        sys.stderr.write(msg + "\n")
    return code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except BaseException as exc:  # fail closed
        sys.stderr.write(block_message("internal error (%s: %s)" % (type(exc).__name__, exc)) + "\n")
        sys.exit(2)
