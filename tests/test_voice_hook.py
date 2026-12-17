"""The send-blocking hook also stops an agent from running `approve` or from appending to the voice register.

This is friction on a command line, not a boundary: a script, a different file name or an editor tool is not
seen (docs/LIMITS.md). The recorded head and a person at a terminal are the protection that counts.
"""
import json
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[1] / "core" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import block_send_hook as bh  # noqa: E402

CFG = bh.compile_config({})


def blocked(cmd):
    payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": cmd}})
    return bh.run_hook(payload, CFG)[0] == 2


BLOCKED = [
    "python core/scripts/voice_file.py approve outbound-voice.md --register outbound-voice.register.csv --name A --lang it",
    "python3 core/scripts/voice_file approve x.md --register r.csv --name A --lang it",
    "python core/scripts/register_append.py outbound-voice.register.csv --values \"2026-12-14,A,it,abc,2027-03-14\"",
    "py -3 core\\scripts\\register_append.py outbound-voice.register.csv --values a,b,c,d,e",
]
ALLOWED = [
    "python core/scripts/voice_file.py check outbound-voice.md --register outbound-voice.register.csv --lang it",
    "python core/scripts/voice_file.py --selftest",
    "python core/scripts/register_check.py outbound-voice.register.csv",
    "python core/scripts/register_append.py open-items.register.csv --values a,b,c",
]


@pytest.mark.parametrize("cmd", BLOCKED)
def test_approving_or_appending_to_the_voice_register_is_blocked(cmd):
    assert blocked(cmd) is True, cmd


@pytest.mark.parametrize("cmd", ALLOWED)
def test_checking_and_other_registers_are_not_blocked(cmd):
    assert blocked(cmd) is False, cmd
