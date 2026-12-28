"""
End-to-end Minutes-of-the-Meeting pipeline orchestrator.

For a given meeting folder it will:
  1. Transcribe every recording (.m4a/.mp3/.wav) into .txt/.srt/.md  -- if not
     already done (or when --force is given), via transcribe_gpu.py on the GPU.
  2. Export minutes.md into minutes.docx and minutes.pdf -- if minutes.md exists.

The minutes drafting itself (transcript -> minutes.md) is a manual step done
with the Cursor agent; this script does everything around it.

Usage (normally invoked through generate.bat):
  python pipeline.py                         # newest meeting under meetings\
  python pipeline.py meetings\2026-01-15-board-meeting
  python pipeline.py --meeting <path>
  python pipeline.py --force                 # re-transcribe even if transcript exists
  python pipeline.py --export-only           # skip transcription, just build docx/pdf
"""

import argparse
import glob
import os
import subprocess
import sys

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPT_DIR)
MEETINGS_DIR = os.path.join(REPO_ROOT, "meetings")

AUDIO_EXTS = (".m4a", ".mp3", ".wav", ".mp4", ".aac", ".flac")
MINUTES_NAME = "minutes.md"


def log(msg):
    print(f"[pipeline] {msg}", flush=True)


def find_audio(meeting_dir):
    recordings = []
    for entry in sorted(os.listdir(meeting_dir)):
        full = os.path.join(meeting_dir, entry)
        if os.path.isfile(full) and os.path.splitext(entry)[1].lower() in AUDIO_EXTS:
            recordings.append(full)
    return recordings


def newest_meeting_with_audio():
    if not os.path.isdir(MEETINGS_DIR):
        return None
    candidates = []
    for name in os.listdir(MEETINGS_DIR):
        d = os.path.join(MEETINGS_DIR, name)
        if os.path.isdir(d) and find_audio(d):
            candidates.append(d)
    if not candidates:
        return None
    candidates.sort(key=lambda d: os.path.getmtime(d), reverse=True)
    return candidates[0]


def resolve_meeting_dir(arg_path):
    if arg_path:
        d = arg_path
        if not os.path.isabs(d):
            d = os.path.join(REPO_ROOT, d)
        if not os.path.isdir(d):
            log(f"ERROR: meeting folder not found: {d}")
            sys.exit(1)
        return os.path.abspath(d)
    d = newest_meeting_with_audio()
    if not d:
        log(f"ERROR: no meeting folder with an audio file found under {MEETINGS_DIR}")
        log("       Create meetings\\<name>\\ and drop the recording into it.")
        sys.exit(1)
    return d


def run(cmd):
    log("$ " + " ".join(f'"{c}"' if " " in c else c for c in cmd))
    result = subprocess.run(cmd)
    if result.returncode != 0:
        log(f"ERROR: command failed (exit {result.returncode}).")
        sys.exit(result.returncode)


def transcribe(audio, extra_args):
    script = os.path.join(SCRIPT_DIR, "transcribe_gpu.py")
    cmd = [sys.executable, script, "--audio", audio] + list(extra_args)
    run(cmd)


def export_minutes(minutes_md):
    base = os.path.splitext(minutes_md)[0]
    docx_out = base + ".docx"
    pdf_out = base + ".pdf"
    run([sys.executable, os.path.join(SCRIPT_DIR, "md_to_docx.py"),
         "--input", minutes_md, "--output", docx_out])
    run([sys.executable, os.path.join(SCRIPT_DIR, "md_to_pdf.py"),
         "--input", minutes_md, "--output", pdf_out])
    log(f"exported: {docx_out}")
    log(f"exported: {pdf_out}")


def main():
    ap = argparse.ArgumentParser(
        description="MoM pipeline orchestrator",
        epilog="Options after -- go to transcribe_gpu.py, e.g. -- --model medium")
    ap.add_argument("meeting", nargs="?", default=None,
                    help="meeting folder (relative to repo root or absolute)")
    ap.add_argument("--meeting", dest="meeting_opt", default=None,
                    help="meeting folder (alternative to positional)")
    ap.add_argument("--force", action="store_true",
                    help="re-transcribe even if a transcript already exists")
    ap.add_argument("--export-only", action="store_true",
                    help="skip transcription; only build docx/pdf from minutes.md")
    # Split at -- by hand: argparse.REMAINDER also swallows our own flags when they
    # follow the meeting folder.
    argv = sys.argv[1:]
    split = argv.index("--") if "--" in argv else len(argv)
    args = ap.parse_args(argv[:split])
    extra = argv[split + 1:]

    meeting_dir = resolve_meeting_dir(args.meeting or args.meeting_opt)
    log(f"meeting folder: {meeting_dir}")

    # --- Phase 1: transcription ---
    if not args.export_only:
        recordings = find_audio(meeting_dir)
        if not recordings:
            log("no audio file found; skipping transcription.")
        for audio in recordings:
            transcript_txt = os.path.splitext(audio)[0] + ".txt"
            if args.force or not os.path.isfile(transcript_txt):
                log(f"transcribing: {os.path.basename(audio)}")
                transcribe(audio, extra)
            else:
                log(f"transcript exists, skipping (use --force to redo): "
                    f"{os.path.basename(transcript_txt)}")
    else:
        log("export-only: skipping transcription.")

    # --- Phase 2: export minutes ---
    minutes_md = os.path.join(meeting_dir, MINUTES_NAME)
    if os.path.isfile(minutes_md):
        log("building DOCX/PDF from minutes.md ...")
        export_minutes(minutes_md)
    else:
        log("NOTE: no minutes.md found in this meeting folder yet.")
        log("      Draft it with the Cursor agent from the transcript, then re-run")
        log("      'generate.bat --export-only' to build the DOCX/PDF.")

    log("done.")


if __name__ == "__main__":
    main()
