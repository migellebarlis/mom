# Minutes-of-the-Meeting (MoM) Pipeline

Drop a meeting recording into its folder, run one command, and get a transcript
plus polished `minutes.docx` / `minutes.pdf`. Transcription runs on an NVIDIA
GPU via [`faster-whisper`](https://github.com/SYSTRAN/faster-whisper); document
export uses `python-docx` and `reportlab`. Everything runs inside one Miniconda
environment named `mom-transcribe`.

The minutes drafting itself (turning the raw transcript into a structured
`minutes.md`) is done manually with an AI agent; the scripts automate everything
around that step.

## Folder structure

```
mom\
  meetings\
    2026-01-15-board-meeting\
      <recording>.m4a                 (input: drop your audio here)
      <recording>.txt / .srt / .md    (transcript, auto-generated)
      minutes.md                      (you draft this from the transcript)
      minutes.docx / minutes.pdf      (auto-generated from minutes.md)
  scripts\
    transcribe_gpu.py    (audio -> transcript, on GPU)
    md_to_docx.py        (minutes.md -> .docx)   [--input/--output]
    md_to_pdf.py         (minutes.md -> .pdf)    [--input/--output]
    pipeline.py          (orchestrator)
  setup.bat              (one-time environment + dependency install)
  generate.bat           (the single command)
  README.md
```

Real meeting data is intentionally kept out of version control (see
`.gitignore`). Only a small generic sample under `meetings\sample-board-meeting\`
is tracked to illustrate the layout.

## One-time setup

1. Install **Miniconda** (or Anaconda) - https://docs.conda.io/projects/miniconda/
   (the scripts auto-detect conda; no need to add it to PATH).
2. Make sure you have an **NVIDIA GPU + recent GeForce driver** (no separate CUDA
   Toolkit needed; the CUDA 12 runtime DLLs are installed via pip into the env).
3. Double-click **`setup.bat`**. It creates the `mom-transcribe` env and installs
   `faster-whisper` + CUDA libs, plus `python-docx` and `reportlab`.

## Workflow for a new meeting

1. Create a folder under `meetings\`, e.g. `meetings\2026-01-15-board-meeting\`.
2. Drop the recording (`.m4a`, also `.mp3`/`.wav`) into that folder. If the
   meeting was recorded in parts, drop them all in.
3. Run **`generate.bat`** - it transcribes every recording in the newest meeting
   folder and writes `.txt` / `.srt` / `.md` for each.
4. Draft the minutes from the transcript and save it as `minutes.md` inside the
   same meeting folder. In Cursor, ask the agent to *"draft the minutes"* for the
   folder — the project skill `draft-minutes` (in `.cursor/skills/`) generates
   `minutes.md` in the exact format the export scripts expect.
5. Run **`generate.bat --export-only`** - it builds `minutes.docx` and
   `minutes.pdf` from `minutes.md`.

If `minutes.md` already exists when you run `generate.bat`, it will both
(re-)transcribe as needed and rebuild the documents in one pass.

## `generate.bat` usage

```bat
generate.bat                                   :: newest meeting folder
generate.bat meetings\2026-01-15-board-meeting :: a specific meeting
generate.bat --export-only                     :: skip transcription; rebuild docx/pdf
generate.bat --force                           :: re-transcribe even if a transcript exists
```

Extra transcription options are forwarded to `transcribe_gpu.py` after `--`:

```bat
generate.bat -- --model medium      :: faster, slightly lower quality
generate.bat -- --language en       :: force a specific language (skip auto-detect)
generate.bat -- --device cpu        :: ignore GPU, run on CPU
```

## Running the steps manually (optional)

From an Anaconda Prompt with the env active (`conda activate mom-transcribe`):

```bat
python scripts\pipeline.py meetings\2026-01-15-board-meeting
python scripts\transcribe_gpu.py --audio "meetings\...\<recording>.m4a"
python scripts\md_to_docx.py --input "meetings\...\minutes.md"
python scripts\md_to_pdf.py  --input "meetings\...\minutes.md"
```

## Notes / troubleshooting

- The transcriber auto-detects language and handles mixed-language
  (e.g. code-switched) speech; pass `--language <code>` to force one.
  `large-v3` (the default model) gives the best accuracy available.
- The first transcription run downloads the `large-v3` model (~3 GB) from Hugging
  Face, so it needs internet once; later runs reuse the cached model.
- If GPU initialization fails, transcription automatically falls back to CPU
  (much slower).
- `Library cublas64_12.dll is not found...`: the CUDA runtime is missing. Fix:
  `conda activate mom-transcribe` then `pip install nvidia-cuda-runtime-cu12`,
  then re-run. (`setup.bat` already installs this.)
- The PDF embeds Arial so currency symbols (e.g. ₱, $) render correctly.

## Removing the environment later

```bat
conda env remove -n mom-transcribe
```
