Come questa azienda scrive le email in uscita. Solo tono, nessuna autorità.
schema_version: 1
status: draft
owner: <your company name>
approved_by:
default_lang: en

# Tone
How do we sound to a customer we have never met? One or two plain sentences, then the points below.
- Register: <formal "you", first names, or a mix, and when each applies>
- Length: <how many sentences a message usually has>
- Directness: <do we say no, and how do we say it>
- Warmth: <what we do when a customer is in a hurry or upset>

# Asking and answering
- <How we ask for something we are missing: one question, with the reason.>
- <How we say that we do not have something yet, without promising a date.>
- <How often we thank, and how.>

# Authority
This file describes tone only. It is not proof of anything and it gives nobody authority to sign or to declare.
The hard rules live in the release layer and win over this file when they differ: promises, version labels,
claims of conformity, copies, who signs, which mailboxes are used, open commitments. Read them in the draft
gate (`core/skills/draft-gate/SKILL.md`), in the send-blocking hook and in `profile.yaml`.

# Signature
Describe the form only, for example "first name only" or "first name and role". Never write a name here.

## lang: en
Openings: <for example "Good morning," or "Dear ...,">
Closings: <for example "Kind regards,">

## lang: it
Openings: <per esempio "Buongiorno," oppure "Gentile ...,">
Closings: <per esempio "Cordiali saluti,">
