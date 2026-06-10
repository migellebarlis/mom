"""
GPU-accelerated transcription for a meeting recording.

Designed for an NVIDIA RTX GPU (e.g. RTX 4070 Super) using faster-whisper
(CTranslate2). Falls back to CPU automatically if CUDA is unavailable.

Outputs three files next to the audio:
  - <name>.txt  : timestamped plain text
  - <name>.srt  : subtitles
  - <name>.md   : clean readable transcript (no timestamps)

Usage (after running setup.bat once):
  python transcribe_gpu.py --audio "recording.m4a"
  python transcribe_gpu.py --audio "recording.m4a" --model large-v3
  python transcribe_gpu.py --audio "recording.m4a" --language tl   # force a language
  python transcribe_gpu.py --audio "recording.m4a" --device cpu    # force CPU
"""

import argparse
import datetime as dt
import glob
import os
import sys
import time

DEFAULT_AUDIO = "recording.m4a"


def add_cuda_dll_dirs():
    """Make NVIDIA cuBLAS/cuDNN DLLs from pip packages loadable on Windows.

    Python 3.8+ hardens DLL search (SetDefaultDllDirectories), so CTranslate2's
    runtime ``LoadLibrary("cublas64_12.dll")`` searches neither PATH nor the
    site-packages ``nvidia\\*\\bin`` folders. The reliable fix is to *preload*
    each CUDA DLL by its full path here: once a module is in memory, a later
    LoadLibrary by base name returns the already-loaded handle without any
    filesystem search.
    """
    if os.name != "nt":
        return
    import ctypes

    bin_dirs = []
    for base in sys.path:
        nvidia_dir = os.path.join(base, "nvidia")
        if not os.path.isdir(nvidia_dir):
            continue
        for bin_dir in glob.glob(os.path.join(nvidia_dir, "*", "bin")):
            if bin_dir not in bin_dirs:
                bin_dirs.append(bin_dir)

    for d in bin_dirs:
        try:
            os.add_dll_directory(d)
        except OSError:
            pass
        os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")

    all_dlls = []
    for d in bin_dirs:
        all_dlls.extend(glob.glob(os.path.join(d, "*.dll")))

    # Multiple passes resolve inter-dependencies (e.g. cublas needs cudart;
    # cudnn needs cublas) without hard-coding load order.
    pending = list(all_dlls)
    loaded = 0
    for _ in range(6):
        if not pending:
            break
        still_pending = []
        for dll in pending:
            try:
                ctypes.WinDLL(dll)
                loaded += 1
            except OSError:
                still_pending.append(dll)
        if len(still_pending) == len(pending):
            break  # no progress this pass
        pending = still_pending

    print(f"[cuda] dirs={len(bin_dirs)} preloaded={loaded}/{len(all_dlls)} CUDA DLLs", flush=True)


def td(seconds: float) -> str:
    return str(dt.timedelta(seconds=int(seconds)))


def srt_ts(seconds: float) -> str:
    if seconds < 0:
        seconds = 0
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--audio", default=None, help="path to audio file")
    ap.add_argument("--model", default="large-v3")
    ap.add_argument("--device", default="auto", choices=["auto", "cuda", "cpu"])
    ap.add_argument("--language", default=None, help="e.g. 'tl' or 'en'; default auto-detect")
    ap.add_argument("--compute-type", default=None, help="override compute type")
    args = ap.parse_args()

    script_dir = os.path.dirname(os.path.abspath(__file__))
    audio = args.audio or os.path.join(script_dir, DEFAULT_AUDIO)
    if not os.path.isfile(audio):
        # also look in the script directory by basename
        alt = os.path.join(script_dir, os.path.basename(audio))
        if os.path.isfile(alt):
            audio = alt
        else:
            print(f"[error] audio file not found: {audio}", flush=True)
            print("        Put the .m4a in this folder or pass --audio <path>.", flush=True)
            sys.exit(1)

    add_cuda_dll_dirs()
    from faster_whisper import WhisperModel

    device = args.device
    if device == "auto":
        device = "cuda"  # try GPU first; fall back below on failure

    compute_type = args.compute_type or ("float16" if device == "cuda" else "int8")

    def load(dev, ctype):
        print(f"[load] model={args.model} device={dev} compute_type={ctype} ...", flush=True)
        return WhisperModel(args.model, device=dev, compute_type=ctype)

    try:
        model = load(device, compute_type)
    except Exception as e:  # noqa: BLE001
        if device == "cuda":
            print(f"[warn] CUDA load failed ({e}). Falling back to CPU.", flush=True)
            device = "cpu"
            compute_type = args.compute_type or "int8"
            model = load(device, compute_type)
        else:
            raise

    kwargs = dict(
        beam_size=5,
        vad_filter=True,
        vad_parameters=dict(min_silence_duration_ms=500),
    )
    if args.language:
        kwargs["language"] = args.language

    print("[run] starting transcription (this streams as it goes)...", flush=True)
    t0 = time.time()
    segments, info = model.transcribe(audio, **kwargs)
    total = float(info.duration) if getattr(info, "duration", None) else 0.0
    print(f"[info] language={info.language} prob={info.language_probability:.2f} "
          f"audio_len={td(total)}", flush=True)

    base = os.path.splitext(audio)[0]
    txt_path = base + ".txt"
    srt_path = base + ".srt"
    md_path = base + ".md"

    f_txt = open(txt_path, "w", encoding="utf-8")
    f_srt = open(srt_path, "w", encoding="utf-8")
    f_md = open(md_path, "w", encoding="utf-8")

    title = os.path.basename(base)
    f_md.write(f"# Transcript: {title}\n\n")
    f_md.write(f"- Audio length: {td(total)}\n")
    f_md.write(f"- Detected language: {info.language} (confidence {info.language_probability:.2f})\n")
    f_md.write(f"- Model: {args.model} on {device}\n\n---\n\n")

    last_log = time.time()
    processed = 0.0
    idx = 0
    for seg in segments:
        idx += 1
        text = seg.text.strip()
        f_txt.write(f"[{td(seg.start)} -> {td(seg.end)}] {text}\n")
        f_srt.write(f"{idx}\n{srt_ts(seg.start)} --> {srt_ts(seg.end)}\n{text}\n\n")
        f_md.write(text + " ")
        for fh in (f_txt, f_srt, f_md):
            fh.flush()
        processed = seg.end
        if time.time() - last_log > 15:
            elapsed = time.time() - t0
            spd = processed / elapsed if elapsed else 0
            pct = (processed / total * 100) if total else 0
            eta = (total - processed) / spd if spd else 0
            print(f"[progress] {pct:5.1f}%  audio={td(processed)}/{td(total)}  "
                  f"speed={spd:.1f}x  eta={td(eta)}", flush=True)
            last_log = time.time()

    f_txt.close()
    f_srt.close()
    f_md.close()

    elapsed = time.time() - t0
    spd = processed / elapsed if elapsed else 0
    print(f"\n[done] {idx} segments in {td(elapsed)} (speed {spd:.1f}x realtime)", flush=True)
    print(f"[out] {txt_path}", flush=True)
    print(f"[out] {srt_path}", flush=True)
    print(f"[out] {md_path}", flush=True)


if __name__ == "__main__":
    main()
