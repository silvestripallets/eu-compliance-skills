"""Tests for block_send_hook.py: send/publish tools and commands are blocked (exit 2),
draft tools pass, and every odd input fails closed (exit 2, never 1)."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "core" / "scripts"
ROOT = SCRIPTS.parents[1]
sys.path.insert(0, str(SCRIPTS))

import block_send_hook as bh  # noqa: E402

CFG = bh.compile_config({})


def run(stdin_text, *args):
    env = dict(os.environ, PYTHONUTF8="1")
    env.pop("EU_COMPLIANCE_HOOK_CONFIG", None)
    return subprocess.run([sys.executable, str(SCRIPTS / "block_send_hook.py"), *args], input=stdin_text,
                          capture_output=True, text=True, encoding="utf-8", env=env)


def payload(name, **tool_input):
    return json.dumps({"tool_name": name, "tool_input": tool_input})


def blocked(name, cfg=CFG, **tool_input):
    return bh.run_hook(payload(name, **tool_input), cfg)[0] == 2


BLOCKED_TOOLS = [
    "mcp__mail__send_email", "mcp__mail__sendMessage", "mcp__chat__send_chat_message", "GMAIL_SEND_EMAIL",
    "mcp__mail__send_draft", "mcp__mail__SendDraft", "mcp__mail__reply_to_thread", "mcp__mail__reply_all",
    "mcp__mail__forward_message", "mcp__site__publish_version", "mcp__site__publish_files",
    "mcp__chat__post_message", "mcp__plugin_x_y__send-email", "teams_send_channel_message", "smtp_relay",
]
ALLOWED_TOOLS = [
    "mcp__mail__create_draft", "mcp__mail__create_reply_draft", "mcp__mail__create_reply_all_draft",
    "mcp__mail__update_draft", "mcp__mail__list_drafts", "GMAIL_CREATE_EMAIL_DRAFT",
    "mcp__mail__createDraft", "mcp__mail__send_as_list", "mcp__sendgrid__list_templates",
    "mcp__brevo__senders_get_senders", "Read", "Edit", "Write", "Glob", "Grep", "Bash", "mcp__mail__search_threads",
    "mcp__mail__get_message",
]
BLOCKED_COMMANDS = [
    "echo hi | sendmail a@example.com",
    "mail -s 'subject' a@example.com < body.txt",
    "cat body.txt | mailx -s hello a@example.com",
    "curl --url smtp://mail.example.com --mail-from a@example.com --mail-rcpt b@example.com -T msg.txt",
    "curl smtps://mail.example.com:465 -T msg.txt",
    "python -c \"import smtplib; smtplib.SMTP('h').sendmail('a','b','c')\"",
    "swaks --to a@example.com",
    "msmtp a@example.com < msg.txt",
    "Send-MailMessage -To a@example.com -Subject x",
    "$outlook.CreateItem(0).Send()",
    "gh release create v1.0 dist/*",
    "gh release upload v1.0 file.zip",
    "npm publish --access public",
    "twine upload dist/*",
    "curl -X POST https://hooks.slack.com/services/T0/B0/xyz -d '{}'",
    "curl -X POST https://api.example.com/v1.0/me/sendMail -d @m.json",
]
ALLOWED_COMMANDS = [
    "ls -la",
    "git status && git diff",
    "cat docs/notes.txt",
    "python core/scripts/facts_check.py facts.csv",
    "python -m pytest tests -q",
    "grep -rn 'draft' docs",
    "echo 'the sender field is empty'",
    "curl -s https://example.com/",
]


@pytest.mark.parametrize("name", BLOCKED_TOOLS)
def test_send_like_tools_blocked(name):
    assert blocked(name), name


@pytest.mark.parametrize("name", ALLOWED_TOOLS)
def test_draft_and_read_tools_allowed(name):
    assert not blocked(name), name


@pytest.mark.parametrize("cmd", BLOCKED_COMMANDS)
@pytest.mark.parametrize("tool", ["Bash", "PowerShell"])
def test_send_like_commands_blocked(tool, cmd):
    assert blocked(tool, command=cmd), cmd


@pytest.mark.parametrize("cmd", ALLOWED_COMMANDS)
def test_normal_commands_allowed(cmd):
    assert not blocked("Bash", command=cmd), cmd


def test_draft_does_not_override_send():
    assert blocked("mcp__mail__send_draft")
    assert not blocked("mcp__mail__create_reply_draft")


def test_server_name_does_not_cause_blocking():
    assert not blocked("mcp__sendgrid__list_templates")
    assert not blocked("mcp__plugin_publisher_tools__list_items")


def test_command_in_other_input_fields_is_checked():
    assert blocked("mcp__x__run_code", code="smtplib.SMTP('h').sendmail(a, b, c)")
    assert blocked("mcp__x__run", script="gh release create v1")
    assert not blocked("mcp__x__run", script="print('hello')")


def test_aggregator_tool_inspects_nested_arguments():
    agg = "mcp__agg__COMPOSIO_MULTI_EXECUTE_TOOL"
    assert blocked(agg, tools=[{"tool_slug": "GMAIL_SEND_EMAIL", "arguments": {"to": "a@example.com"}}])
    assert blocked(agg, tools=[{"tool_slug": "GMAIL_FORWARD_MESSAGE"}])
    assert blocked("mcp__agg__PROXY_EXECUTE", endpoint="/gmail/v1/users/me/messages/send", method="POST")
    assert blocked("mcp__agg__REMOTE_BASH_TOOL", command="echo x | sendmail a@example.com")
    assert not blocked(agg, tools=[{"tool_slug": "GMAIL_CREATE_EMAIL_DRAFT", "arguments": {}}])
    assert not blocked(agg, tools=[{"tool_slug": "GITHUB_LIST_ISSUES", "arguments": {"repo": "example/example"}}])


@pytest.mark.parametrize("text", ["", "   ", "not json {", "[]", "42", "null", '{"tool_input": {}}', '{"tool_name": ""}',
                                  '{"tool_name": 7}'])
def test_unreadable_or_incomplete_input_fails_closed(text):
    code, msg = bh.run_hook(text, CFG)
    assert code == 2 and "BLOCKED" in msg


def test_internal_error_fails_closed(monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("boom")
    monkeypatch.setattr(bh, "decide", boom)
    code, msg = bh.run_hook(payload("Read"), CFG)
    assert code == 2 and "internal error" in msg


def test_cli_blocks_with_message_on_stderr_and_exit_2():
    r = run(payload("mcp__mail__send_email", to="a@example.com"))
    assert r.returncode == 2
    assert "BLOCKED" in r.stderr and "draft" in r.stderr.lower()
    assert r.stdout == ""


def test_cli_allows_silently_with_exit_0():
    r = run(payload("mcp__mail__create_draft"))
    assert (r.returncode, r.stdout, r.stderr) == (0, "", "")


def test_cli_garbage_and_empty_stdin_exit_2_never_1():
    assert run("").returncode == 2
    assert run("garbage").returncode == 2
    assert run("{").returncode == 2


def test_cli_check_option():
    assert run("", "--check", "mcp__mail__send_draft").returncode == 2
    assert run("", "--check", "mcp__mail__create_draft").returncode == 0
    assert run("", "--check", "Bash", "--command", "ls").returncode == 0
    assert run("", "--check", "Bash", "--command", "sendmail x").returncode == 2


def test_print_defaults_is_valid_json_with_all_keys():
    r = run("", "--print-defaults")
    data = json.loads(r.stdout)
    assert set(data) == set(bh.DEFAULTS)
    assert bh.compile_config(data)          # the printed defaults compile


def test_json_config_replaces_default_lists(tmp_path):
    cfg = tmp_path / "hook.json"
    cfg.write_text(json.dumps({"block_tool_patterns": ["(^|_)archive"],
                               "allow_tool_names": ["mcp__mail__send_to_myself"]}), encoding="utf-8")
    r = run(payload("mcp__x__archive_all"), "--config", str(cfg))
    assert r.returncode == 2
    r = run(payload("mcp__mail__send_to_myself"), "--config", str(cfg))
    assert r.returncode == 0
    r = run(payload("mcp__mail__reply_to_thread"), "--config", str(cfg))     # reply list was replaced
    assert r.returncode == 0
    r = run(payload("mcp__mail__send_email"), "--config", str(cfg))          # hard list untouched
    assert r.returncode == 2


def test_yaml_config_is_read_through_miniyaml(tmp_path):
    cfg = tmp_path / "hook.yaml"
    cfg.write_text("block_tool_patterns:\n  - '(^|_)archive'\n", encoding="utf-8")
    assert run(payload("mcp__x__archive_all"), "--config", str(cfg)).returncode == 2
    assert run(payload("mcp__x__list_all"), "--config", str(cfg)).returncode == 0


def test_config_from_environment_variable(tmp_path):
    cfg = tmp_path / "hook.json"
    cfg.write_text(json.dumps({"block_tool_patterns": ["(^|_)archive"]}), encoding="utf-8")
    env = dict(os.environ, PYTHONUTF8="1", EU_COMPLIANCE_HOOK_CONFIG=str(cfg))
    r = subprocess.run([sys.executable, str(SCRIPTS / "block_send_hook.py")], input=payload("mcp__x__archive_all"),
                       capture_output=True, text=True, encoding="utf-8", env=env)
    assert r.returncode == 2


@pytest.mark.parametrize("content", ["{broken", json.dumps({"unknown_key": []}), json.dumps({"block_tool_patterns": ["("]}),
                                     json.dumps({"block_tool_patterns": [1]}), json.dumps([1, 2])])
def test_broken_config_fails_closed(tmp_path, content):
    cfg = tmp_path / "hook.json"
    cfg.write_text(content, encoding="utf-8")
    r = run(payload("Read"), "--config", str(cfg))          # a harmless tool is blocked too: nothing is trusted
    assert r.returncode == 2 and "config" in r.stderr.lower()


def test_missing_config_file_fails_closed(tmp_path):
    assert run(payload("Read"), "--config", str(tmp_path / "nope.json")).returncode == 2


def test_normalise_name():
    assert bh.normalise_name("mcp__srv__sendMessage") == "send_message"
    assert bh.normalise_name("GMAIL_SEND_EMAIL") == "gmail_send_email"
    assert bh.normalise_name("mcp__plugin_a-b_c__send-email") == "send_email"
    assert bh.normalise_name("Bash") == "bash"


def test_example_settings_json_is_valid_and_points_at_the_hook():
    data = json.loads((ROOT / "hooks" / "claude-settings.example.json").read_text(encoding="utf-8"))
    entry = data["hooks"]["PreToolUse"][0]
    import re
    matcher = re.compile(entry["matcher"])
    for tool in ("Bash", "PowerShell", "mcp__mail__send_email", "mcp__x__anything", "GMAIL_SEND_EMAIL"):
        assert matcher.search(tool), tool
    hook = entry["hooks"][0]
    assert hook["type"] == "command" and hook["onFailure"] == "block"
    assert any("block_send_hook.py" in a for a in hook["args"])
    assert (ROOT / "core" / "scripts" / "block_send_hook.py").is_file()
    assert (ROOT / "hooks" / "README.md").is_file()


def test_help_and_selftest():
    assert run("", "--help").returncode == 0
    r = run("", "--selftest")
    assert r.returncode == 0, r.stdout
    assert not any(l.startswith("FAIL") for l in r.stdout.splitlines())
    assert r.stdout.count("PASS SELFTEST") >= 20


# ------------------------------------------------- adversarial review additions
def _nest(value, levels):
    for _ in range(levels):
        value = {"args": [value]}
    return value


def test_aggregator_input_nested_too_deep_fails_closed():
    """A send slug hidden 12 levels down must not be skipped by the depth limit."""
    deep = _nest({"tool_slug": "GMAIL_SEND_EMAIL"}, 12)
    assert blocked("mcp__agg__COMPOSIO_MULTI_EXECUTE_TOOL", tools=deep)
    deeper = _nest({"tool_slug": "GMAIL_CREATE_EMAIL_DRAFT"}, 60)      # cannot be inspected: blocked
    assert blocked("mcp__agg__COMPOSIO_MULTI_EXECUTE_TOOL", tools=deeper)
    shallow = _nest({"tool_slug": "GMAIL_CREATE_EMAIL_DRAFT"}, 3)
    assert not blocked("mcp__agg__COMPOSIO_MULTI_EXECUTE_TOOL", tools=shallow)


def test_command_nested_too_deep_fails_closed():
    assert blocked("mcp__x__run", commands=_nest("echo hi | sendmail a@example.com", 12))
    assert blocked("mcp__x__run", commands=_nest("ls", 60))


def test_mail_pattern_does_not_go_quadratic():
    """A long text full of the word 'mail' and no -s option must be decided quickly."""
    import time
    text = "cat <<'EOT' > notes.txt\n" + "mail " * 20000 + "\nEOT"
    start = time.perf_counter()
    assert not blocked("Bash", command=text)
    assert time.perf_counter() - start < 5.0


@pytest.mark.parametrize("cmd", [
    "mail -a 'X-Tag: one' -r sender@example.com -c c@example.com -b b@example.com -s hello a@example.com",
    "echo body | mailx -v -n -s 'subject' a@example.com",
    "Send-MgUserMail -UserId me@example.com -BodyParameter $params",
    "Send-MgUserMessage -UserId me@example.com -MessageId $id",
])
def test_more_send_commands_blocked(cmd):
    assert blocked("PowerShell", command=cmd), cmd


def _run_bytes(data, encoding_env):
    env = dict(os.environ, PYTHONIOENCODING=encoding_env)
    env.pop("PYTHONUTF8", None)
    env.pop("EU_COMPLIANCE_HOOK_CONFIG", None)
    return subprocess.run([sys.executable, str(SCRIPTS / "block_send_hook.py")], input=data, capture_output=True, env=env)


def test_stdin_is_read_as_utf8_whatever_the_locale():
    """Claude Code sends UTF-8. A cp1252 console must not turn valid JSON into a false block."""
    ok = json.dumps({"tool_name": "Read", "tool_input": {"file_path": "Łódź-notes.md"}}, ensure_ascii=False).encode("utf-8")
    r = _run_bytes(ok, "cp1252")
    assert r.returncode == 0, r.stderr
    send = json.dumps({"tool_name": "mcp__mail__send_email", "tool_input": {"subject": "Łódź"}}, ensure_ascii=False).encode("utf-8")
    assert _run_bytes(send, "cp1252").returncode == 2


def test_stdin_that_is_not_utf8_fails_closed():
    r = _run_bytes(b'{"tool_name": "Read", "tool_input": {"file_path": "\xff\xfe"}}', "utf-8")
    assert r.returncode == 2


def test_mail_api_endpoints_blocked():
    assert blocked("Bash", command="curl -X POST https://api.brevo.com/v3/smtp/email -d @m.json")
    assert blocked("Bash", command="curl -X POST https://api.mailjet.com/v3.1/send -d @m.json")


def test_json_nested_beyond_the_parser_limit_fails_closed():
    code, msg = bh.run_hook("[" * 200000, CFG)
    assert code == 2 and "BLOCKED" in msg


def test_input_nested_within_the_limit_is_still_inspected():
    ok = _nest({"tool_slug": "GMAIL_CREATE_EMAIL_DRAFT"}, 10)
    assert not blocked("mcp__agg__COMPOSIO_MULTI_EXECUTE_TOOL", tools=ok)
    bad = _nest({"tool_slug": "GMAIL_SEND_EMAIL"}, 10)
    assert blocked("mcp__agg__COMPOSIO_MULTI_EXECUTE_TOOL", tools=bad)
