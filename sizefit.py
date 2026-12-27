"""Encode a complete local video under a byte ceiling. Python 3.10+."""
import argparse
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def run(args):
    try:
        proc = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True,
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except FileNotFoundError as exc:
        raise ValueError(f"Install {args[0]} and add it to PATH.") from exc
    if proc.returncode:
        raise ValueError(proc.stderr.decode(errors="replace")[-800:] or "Encoding failed")
    return proc.stdout


def inspect(path):
    info = json.loads(run(["ffprobe", "-v", "error", "-protocol_whitelist", "file",
                           "-show_streams", "-show_format", "-of", "json", str(path)]))
    video = next((s for s in info["streams"] if s["codec_type"] == "video"
                  and not s.get("disposition", {}).get("attached_pic")), None)
    if not video:
        raise ValueError("No video track")
    duration = float(video.get("duration", info["format"].get("duration", 0)))
    if not math.isfinite(duration) or duration <= 0:
        raise ValueError("Unknown duration")
    return duration, any(s["codec_type"] == "audio" for s in info["streams"])


def byte_limit(mb):
    if not math.isfinite(mb) or not 0.05 <= mb <= 100000:
        raise ValueError("Enter 0.05 to 100000 MB")
    return int(mb * 1_000_000)


def plan(limit, seconds, sound):
    # Reserve MP4 headers, sample tables and room for encoder variation.
    total = int((limit - 8192) * 7.65 / seconds)
    audio = min(128000, max(32000, total // 6)) if sound else 0
    video = total - audio
    if video < 64000:
        raise ValueError("Budget too small. Increase MB, shorten the clip or mute audio.")
    return min(video, 20_000_000), audio


def compress(src, dst, mb, mute=False, report=print):
    src, dst = Path(src).absolute(), Path(dst).absolute()
    limit = byte_limit(mb)
    if not src.is_file() or src.suffix.lower() not in {".mp4", ".mov", ".webm", ".mkv"}:
        raise ValueError("Choose an MP4, MOV, WebM or MKV file")
    if dst.suffix.lower() != ".mp4" or os.path.lexists(dst):
        raise ValueError("Choose a new .mp4 output path. Existing files are protected.")
    seconds, sound = inspect(src)
    if src.stat().st_size < limit and not mute:
        raise ValueError("Already under the limit. Use the original file or choose a smaller limit.")
    if mute:
        limit = min(limit, src.stat().st_size)
    rate, audio = plan(limit, seconds, sound and not mute)
    with tempfile.TemporaryDirectory(dir=dst.parent) as scratch:
        tmp = Path(scratch) / "output.mp4"
        for attempt in range(1, 4):
            edge = next(e for threshold, e in [(4000000, 1920), (1800000, 1280),
                        (800000, 960), (350000, 640), (150000, 480), (0, 320)]
                        if rate >= threshold)
            vf = (f"scale=w='min(iw,{edge})':h='min(ih,{edge})':"
                  "force_original_aspect_ratio=decrease:force_divisible_by=2")
            common = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error",
                      "-y", "-protocol_whitelist", "file", "-i", str(src),
                      "-map", "0:V:0", "-map_metadata", "-1", "-map_chapters", "-1",
                      "-vf", vf, "-pix_fmt", "yuv420p", "-c:v", "libx264",
                      "-preset", "fast", "-b:v", str(rate), "-passlogfile",
                      str(Path(scratch) / "stats")]
            report(f"{attempt}/3   ·   {rate // 1000} kb/s   ·   Pass 1/2")
            run(common + ["-pass", "1", "-an", "-f", "null", os.devnull])
            report(f"{attempt}/3   ·   {rate // 1000} kb/s   ·   Pass 2/2")
            track = (["-map", "0:a:0", "-c:a", "aac", "-b:a", str(audio), "-ac", "2"]
                     if audio else ["-an"])
            run(common + ["-pass", "2"] + track + ["-movflags", "+faststart", str(tmp)])
            size = tmp.stat().st_size
            if 0 < size < limit:
                length, has_audio = inspect(tmp)
                if abs(length - seconds) > max(0.25, seconds * 0.002) or has_audio != bool(audio):
                    raise ValueError("Track verification failed. Check input timestamps.")
                # Exclusive creation protects files created while encoding.
                with tmp.open("rb") as source, dst.open("xb") as target:
                    try:
                        shutil.copyfileobj(source, target)
                        target.flush()
                    except BaseException:
                        target.close()
                        dst.unlink(missing_ok=True)
                        raise
                return size
            rate = int(rate * limit / max(1, size) * 0.9)
            if rate < 64000:
                break
    raise ValueError("Could not fit the complete video. Try a larger limit.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--mb", type=float, required=True, help="Decimal MB (1 MB = 1000000 bytes)")
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--mute", action="store_true")
    args = parser.parse_args()
    dst = args.output or args.source.with_name(args.source.stem + "-fit.mp4")
    try:
        size = compress(args.source, dst, args.mb, args.mute)
    except (ValueError, OSError) as exc:
        parser.exit(1, f"Error: {exc}\n")
    print(f"{size:,} bytes  {dst}")


if __name__ == "__main__":
    sys.exit(main())
