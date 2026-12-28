---
name: draft-minutes
description: Draft a meeting's minutes.md from its transcript in this MoM pipeline repo. Use when the user asks to write/draft/generate minutes, create minutes.md, or summarize a meeting transcript into minutes for a folder under meetings/. Produces the exact markdown format the export scripts (md_to_docx.py / md_to_pdf.py) expect, then can build the DOCX/PDF.
---

# Draft Minutes

Turn a raw meeting transcript into a structured `minutes.md` for this repo's
pipeline. This replaces the manual drafting step between transcription and export.

## Inputs

A meeting folder under `meetings/<name>/` containing a transcript:
- `<recording>.md` — clean readable transcript (preferred source), or
- `<recording>.txt` — timestamped transcript (fallback).

A meeting recorded in parts has one transcript per recording. Read all of them, in
order, and write a single `minutes.md`.

The output is always `meetings/<name>/minutes.md` (this exact filename; the
export scripts depend on it).

## Workflow

```
- [ ] 1. Identify the target meeting folder (ask if ambiguous)
- [ ] 2. Read the transcript fully (it may be long; read in chunks)
- [ ] 3. Extract metadata, decisions, action items, pending matters
- [ ] 4. Write minutes.md using the template below
- [ ] 5. Build the documents: generate.bat --export-only (or pipeline.py --export-only)
```

**Step 2 — read fully.** Transcripts can be large; read in chunks so nothing is
missed. Conversational/code-switched (mixed-language) speech is common.

**Step 3 — what to capture.** Be concise and skip routine chatter. Classify every
substantive item into one of three buckets:
- **For Action** — something someone must do, with a responsible party and target.
- **Approved / Accepted** — decisions, motions carried, reports accepted, budgets.
- **Pending** — unresolved items awaiting info, review, or a later decision.

**Step 4 — language.** Match the transcript's dominant language. For mixed-language
meetings, draft in the dominant language and keep terms in their original language
when there is no natural equivalent (e.g. proper nouns, technical terms). Keep it
plain and readable.

**Step 5 — export.** From the repo root:
```bat
generate.bat meetings\<name> --export-only
```
This produces `minutes.docx` and `minutes.pdf` in the meeting folder.

## Output template

Fill this in. Keep the three summary headings' keywords intact — the export
script shades each summary table by detecting **FOR ACTION**, **APPROVED**, and
**PENDING** (case-insensitive) in the heading directly above it.

```markdown
# MINUTES OF THE MEETING
## <Organization> — <Meeting Type>

**Date:** <Month DD, YYYY>
**Type:** <e.g. Regular / Quarterly Board Meeting>
**Chaired by:** <name or role>
**Recorded by:** <name or role>
**Next Meeting:** <date or "TBD">

> *Note: These minutes were drafted from the meeting recording's transcript. Verify any names or figures that were unclear in the audio against the written committee reports before finalizing.*

---

## AT-A-GLANCE SUMMARY

### 🟦 ITEMS FOR ACTION
| # | Action Item | Responsible | Target / Note |
|---|-------------|-------------|---------------|
| 1 | <what to do> | <who> | <when / note> |

### 🟩 APPROVED / ACCEPTED
| # | Approved Item | Detail |
|---|---------------|--------|
| 1 | <decision> | <details, amounts, effectivity> |

### 🟨 PENDING MATTERS
| # | Pending Item | Status / Next Step |
|---|--------------|--------------------|
| 1 | <open item> | <what is awaited> |

---

## 1. Opening and Agenda
<short prose>

## 2. Reports
- **<Committee/Role>:** <key points only>

## 3. New Business
- <decisions and discussion>

## 4. Adjournment
<closing line + next meeting>
```

## Format rules (so export works)

- Use real Markdown tables with a header row and a `---` separator row.
- Keep the emoji + keyword in each summary heading (`FOR ACTION`, `APPROVED`,
  `PENDING`). The keyword is what triggers the table color; the emoji is cosmetic
  and is stripped on export.
- Use `**bold**` for emphasis inside cells and paragraphs; it renders in both
  DOCX and PDF.
- Currency symbols (₱, $) are fine — the PDF embeds Arial to render them.

## Example

See the tracked sample for a complete, correctly-formatted file:
`meetings/sample-board-meeting/minutes.md`.
