---
name: human-release
description: Keep the split "software generates, AI proposes, a person releases". Defines what an agent must never do (send, publish, sign, declare compliance, mark a fact verified, approve fixed texts) and how to wire the send-blocking hook so the rule is enforced rather than merely written. Use when preparing anything that leaves the organisation, when asked for "full autonomy", or when setting up an agent project.
---

# human-release

Three roles, never mixed:
- **Software generates**: fills documents only from fields backed by `VERIFIED` facts; same inputs give the same output.
- **AI proposes**: reads mail and attachments, drafts text, suggests values with their source, flags gaps.
- **A named person releases**: confirms facts, approves texts, sends, signs, declares.

## When to use
- Anything addressed to a customer, supplier, authority or colleague is ready.
- Someone asks you to "handle it end to end", "just send it" or "sign it".
- You set up a project, an agent or a scheduled run.
- A text drafted with an agent is about to be published.

## Agent never
- Sends, publishes, forwards, replies, schedules or auto-replies. Not for "trivial" messages, not when told to be autonomous, not when a rule or skill is silent.
- Signs, stamps, or applies a signature image.
- Declares compliance, or writes a legal conclusion as fact.
- Sets a fact to `VERIFIED`, approves a locked text, or edits the release log or locks manifest to let itself through.
- Changes hooks, permissions or deny lists to get around a block. If a tool refuses, report the refusal and the exact error.
- Tells a person it is "approved" because the gate passed. A passed gate means "checked", not "released".

## Steps
1. Finish the work to the `ready for release` point: draft in the client (`draft-gate` passed), attachments listed with hashes, facts listed with state.
2. Hand over a release packet in your report: what, to whom, from which sender, gate output, open `INFERRED` facts, and the single decision needed (a yes/no).
3. Wait. The person reviews, sends or signs with their own hands, and records it (skill `append-only-registers`).
4. After the person confirms, verify from evidence (sent folder, hash of the signed file), then update registers and open items. If the evidence does not show it, it did not happen.
5. If the person asks for autonomy, answer with this split and what can safely be automated (generation, reading, gates). Any move toward auto-send needs a written rule change by the person, a measured trial, and still excludes signing. Before any automatic send or reply, read the transparency rules of the EU AI Act (the `ai-act` guide says where) and ask the tool's supplier in writing how the agent tells the recipient that it is an AI and on whose behalf it acts. Without that answer, do not switch it on.

## Text that will be published
A message to one customer, an internal report and a public web page are not the same thing. Before a text drafted with an agent goes on a website, into a brochure or into a public report:
- A person who knows the subject reads the substance and checks each claim against its source. A passed gate is not that reading.
- After the person approves it, the agent does not change the substance. Any change goes back for a new reading.
- Record in a register who read it, who answers for the publication and how to reach that person or function. Put that contact where a reader can find it.
- If nobody can do this, do not publish it as it is. Read the transparency rules of the EU AI Act first (the `ai-act` guide says where) to decide whether, and how, the publication must say that AI was used.

## Enforce it: do not rely on this file
A SKILL.md is advice; the agent may not read it, or may misread it. Only hooks and permission lists run regardless. Wire them once per project:
1. Copy `core/scripts/block_send_hook.py` into the project (or point to it).
2. Register it as a `PreToolUse` hook and add send tools to the deny list. Settings snippet, test commands and honest limits: [references/hook-setup.md](references/hook-setup.md).
3. Test it with the commands there, including a command that must pass and one that must be blocked.
4. Copy the same settings into every sibling project folder; guardrails do not inherit.
5. Tell the user what the hook does not cover (listed in the reference) and that it only protects sessions started in that project.

## Check
```
python core/scripts/block_send_hook.py --selftest
echo '{"tool_name":"Bash","tool_input":{"command":"ls"}}' | python core/scripts/block_send_hook.py ; echo "exit=$?"
```
Expected: selftest exits 0; the `ls` case exits 0. A tool or command that looks like a send (see the reference for a test line) exits 2 with a message on stderr. An internal hook error also blocks (fail-closed); that is correct behaviour.

## Example
Report line: "Draft in the mail client, thread preserved, sender set. Gate output pasted below (PASS). Attachment ACME-001-declaration.pdf, SHA-256 <hash>. Two facts still INFERRED (F-002, F-004). Decision for you: send as is, yes/no? I have not sent anything."
