# Hook: block sends and publishes

`core/scripts/block_send_hook.py` is a Claude Code `PreToolUse` hook. Before a tool runs, Claude Code passes it the tool name and input as JSON. The hook refuses (exit code 2, reason on stderr) when the tool name or the shell command looks like sending or publishing, and lets draft-creation tools through.

This is principle 3 of `docs/DESIGN.md` made mechanical: the software generates, the AI proposes, a person releases. The agent can prepare a draft; a person presses send.

## It is a safety net, not a security boundary

Read this before relying on it.

- It matches **names and command text** against patterns. It does not understand what a tool does.
- It does **not** cover: a script or module that sends on its own and is only *named* in the command, `python -m ...`, encoded or concatenated strings, `.bat`/`.exe` helpers, a web mail client driven by a browser tool, connectors whose names the patterns do not know, and any other agent platform.
- Known misses of the default patterns, found by trying them: a tool whose name avoids the listed words (`dispatch_email`, `emails_create`, `resend_invitation`) or runs them together with no separator (`GMAILSENDEMAIL`); an aggregator call that gives the action as a JSON key instead of a value; the Send method of a mail object written in lower case (`$mail.send()`, which PowerShell accepts); a mail API that is not on the short list; `mail` with more than 40 words before `-s`; anything that posts to a tracker or a repository (`gh issue comment`, `gh pr create`, `git push`). Add patterns for the ones that matter to you.
- An agent that is allowed to edit your settings or this script can switch it off. A user can too.
- It produces false positives (a command that merely *contains* `sendmail` is refused) and false negatives. Two of them concern tools that Claude Code itself can offer: `SendMessage` (messages between agent sessions) and `SendUserFile` match the `send` pattern and are blocked. If you use them, list them in `allow_tool_names`. A false positive costs you one message; a false negative can cost a sent email. The default patterns lean towards blocking.
- If the hook command cannot start (Python missing, wrong path) or runs past its `timeout`, Claude Code may let the call through. The example sets `"onFailure": "block"` for this reason (needs a recent Claude Code; on older versions remove that line, use a single `command` string, and test that a missing script really blocks).

For real separation, **do not grant the agent send-capable tools or credentials in the first place** and use the `deny` list of your Claude Code permissions as well. Use this hook as the second line.

## Install

1. Copy the hook entry from `claude-settings.example.json` into your project's `.claude/settings.json` (or merge it into the `hooks.PreToolUse` list you already have). `${CLAUDE_PROJECT_DIR}` is expanded by Claude Code; adjust the path if you keep the scripts elsewhere, and use `python3` or `py` instead of `python` if that is what your system calls it.
2. The `matcher` is a regular expression on the tool name: shell tools (`Bash`, `PowerShell`), every MCP tool (`mcp__...`) and any tool whose name contains send, reply, forward, publish or post_message. The hook itself then decides. Narrow the matcher if the extra process start-up bothers you.
3. Test it (see below) **in your own project** before you trust it.

## How it decides

For a tool name (lower-cased, camelCase and `-` turned into `_`; for `mcp__server__tool` only the tool part is used, so a server called `sendgrid` does not block its own read-only tools):

| Step | Pattern list | Result |
|---|---|---|
| 1 | `allow_tool_names` (exact) | allow |
| 2 | `hard_block_tool_patterns`: `send...` (but not `send_as`, not `senders`) | block, even with `draft` in the name, so `send_draft` is blocked |
| 3 | `allow_tool_patterns`: `draft`, `drafts`, `create_draft` | allow, so `create_draft`, `create_reply_draft`, `update_draft` pass |
| 4 | `block_tool_patterns`: `reply...`, `forward...`, `publish...`, `post_message`... | block |

For shell-like input (`command`, `cmd`, `script`, `code`) the text is checked against `block_command_patterns`: `sendmail`, `mail -s`, `swaks`/`msmtp`, `smtp://`, `smtplib`, `Send-MailMessage`, the Send method of a mail COM object, `gh release create`, `npm publish`, `twine upload`, webhook and mail-API endpoints. `git push` is **not** in the default list; add it if you want it.

For aggregator tools (names matching `scan_input_tool_patterns`, e.g. workflow runners that take an action slug as an argument) every string in the input is checked, because the real action hides in an argument.

Anything unexpected exits 2: empty or unreadable input, input that is not UTF-8, input nested more than 32 levels deep (it cannot be inspected), a broken config file, an internal error. Exit code 1 is never used on purpose, because Claude Code treats it as a non-blocking error.

Two default command patterns concern the voice file. One matches a shell command that runs `voice_file approve`, the other a `register_append` call that names an `outbound-voice` register. Approval is meant to be made by a person at a terminal, so an agent that tries it through the shell is stopped. This is friction and not a boundary: the patterns do not see a script, another file name, or an editor tool that writes the register directly. The check that catches such a row is the head kept by the person, see `docs/LIMITS.md`.

## A git hook for private data

`hooks/git/pre-commit` is a separate hook, for git and not for Claude Code. It runs `core/scripts/precommit_check.py --staged --gitleaks` and refuses a commit that adds private-data patterns (addresses, telephone and bank shapes, paths) or a local denylist term. Install it in your clone with:

```
git config core.hooksPath hooks/git
```

It uses patterns, so it misses what no pattern describes. `precommit_check.py --history` runs the same rules on every commit already made, and also refuses a commit whose author or committer address is not a noreply address. The hook itself does not run that check, so run it by hand before publishing.

## Configure the patterns

```
python core/scripts/block_send_hook.py --print-defaults > hook-config.json
```

Edit `hook-config.json`, then point the hook at it: add `"--config", "${CLAUDE_PROJECT_DIR}/hook-config.json"` to `args`, or set the environment variable `EU_COMPLIANCE_HOOK_CONFIG`. JSON is recommended (regular expressions contain backslashes); a file ending in anything but `.json` is read as the restricted YAML subset. Each key you provide **replaces** the default list for that key, so start from the printed defaults. Patterns are case-insensitive regular expressions. Keys: `hard_block_tool_patterns`, `allow_tool_patterns`, `block_tool_patterns`, `allow_tool_names`, `block_command_patterns`, `command_input_keys`, `scan_input_tool_patterns`, `aggregator_string_patterns`.

## Test it

Try names and commands by hand (exit 0 allowed, 2 blocked):

```
python core/scripts/block_send_hook.py --check mcp__mail__create_reply_draft
python core/scripts/block_send_hook.py --check mcp__mail__send_draft
python core/scripts/block_send_hook.py --check Bash --command "ls -la"
```

Feed it the hook JSON as Claude Code would:

```
echo '{"tool_name":"mcp__mail__send_email","tool_input":{}}' | python core/scripts/block_send_hook.py ; echo $?
```

Run the planted-defect self-test with `python core/scripts/block_send_hook.py --selftest`.

The real proof is the live one: in a throw-away session, ask the agent to send a test message and confirm the hook blocks it and the message text appears. Do this again after every Claude Code upgrade.
