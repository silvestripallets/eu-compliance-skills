# Wiring the send-blocking hook (Claude Code)

`block_send_hook.py` reads the hook JSON from stdin. It exits 2 with a message on stderr when the tool name or command looks like a send, and 0 otherwise. Patterns are configurable (see `--help`). Treat an internal error as a block.

## Project settings (`.claude/settings.json`)
```json
{
  "permissions": {
    "deny": [
      "mcp__*__send*",
      "mcp__*__reply*",
      "mcp__*__forward*"
    ]
  },
  "hooks": {
    "PreToolUse": [
      {
        "matcher": "Bash|PowerShell|mcp__.*|.*([Ss]end|SEND|[Rr]eply|REPLY|[Ff]orward|FORWARD|[Pp]ublish|PUBLISH|post_message).*",
        "hooks": [
          {
            "type": "command",
            "command": "python",
            "args": [
              "${CLAUDE_PROJECT_DIR}/core/scripts/block_send_hook.py"
            ],
            "timeout": 10,
            "onFailure": "block"
          }
        ]
      }
    ]
  }
}
```
`onFailure` requires Claude Code 2.1.295 or later. On an older version, or if it does not accept "args", see hooks/README.md and test that a missing script really blocks.
Adjust the deny patterns to the names your connectors really use; connector prefixes change when a connector is reconnected, so match on the verb, not the prefix. Draft-creating tools should stay allowed.

## Test after wiring
Run each and read the exit code:
```
# must pass (exit 0)
echo '{"tool_name":"Bash","tool_input":{"command":"ls"}}' | python core/scripts/block_send_hook.py
# must be blocked (exit 2)
echo '{"tool_name":"mcp__mail__send_message","tool_input":{}}' | python core/scripts/block_send_hook.py
# must be blocked (exit 2)
echo '{"tool_name":"Bash","tool_input":{"command":"python -c \"import smtplib; smtplib.SMTP(\\\"mail.example.com\\\").sendmail(1,2,3)\""}}' | python core/scripts/block_send_hook.py
```
Then start a real session in the project and ask for a harmless send to a test address; the call must be refused.

## What it does not cover
Say this to the user plainly:
- Sessions started outside the project folder, and agents on other platforms (there, safety is the list of tools you grant).
- Sending from a web mail client or by controlling the desktop.
- Code that sends indirectly: modules imported by other scripts, `python -m`, encoded or split strings, compiled programs, names built in variables.
- Connectors that act without a send tool: automations, calendar invites, chat, auto-replies.
- An agent that edits the settings or the hook itself. Protect those files with permissions or file ownership, and review changes to them like code.

## Keep it honest
- Re-test after any connector or settings change.
- A refusal message should say what was blocked and what to do instead ("create a draft; a person sends"), not just "denied".
- Do not widen a block to cover read-only commands that merely mention a word; narrow patterns, or the block trains people to bypass it.
