from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Iterable


class AssemblyError(RuntimeError):
    pass


def find_ffmpeg() -> str | None:
    return shutil.which("ffmpeg")


def find_ffprobe() -> str | None:
    return shutil.which("ffprobe")


def run(cmd: list[str]) -> None:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise AssemblyError((proc.stderr or proc.stdout or "FFmpeg failed")[-5000:])


def has_audio(path: Path) -> bool:
    ffprobe = find_ffprobe()
    if not ffprobe:
        return True  # Let FFmpeg attempt normal audio mapping if ffprobe is unavailable.
    proc = subprocess.run([ffprobe, "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=index", "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    return bool(proc.stdout.strip())


def assemble_film(shot_paths: Iterable[str | Path], output_path: str | Path,
                  width: int = 1920, height: int = 1080, fps: int = 24,
                  durations: Iterable[float] | None = None,
                  video_codec: str = "libx264", crf: int = 16, audio_bitrate: str = "320k") -> Path:
    """Normalize and automatically join approved H3 shot files into one MP4.

    Each shot may be trimmed/padded to the user-approved timeline duration.
    This is deterministic technical assembly; it does not add story content.
    """
    ffmpeg = find_ffmpeg()
    if not ffmpeg:
        raise AssemblyError("FFmpeg was not found. Install FFmpeg and add it to PATH.")
    paths = [Path(p).expanduser().resolve() for p in shot_paths]
    if not paths:
        raise AssemblyError("No shot videos were supplied")
    missing = [str(p) for p in paths if not p.is_file()]
    if missing:
        raise AssemblyError("Missing shot files:\n" + "\n".join(missing))
    duration_list = list(durations) if durations is not None else [None] * len(paths)
    if len(duration_list) != len(paths):
        raise AssemblyError("Durations list must have one value per shot")
    out = Path(output_path).expanduser().resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    work = out.parent / f".{out.stem}_assembly_work"
    work.mkdir(parents=True, exist_ok=True)
    normalized: list[Path] = []
    for idx, (src, target_seconds) in enumerate(zip(paths, duration_list), start=1):
        target = work / f"shot_{idx:05d}.mp4"
        vf_parts = [f"fps={fps}", f"scale={width}:{height}:force_original_aspect_ratio=decrease:flags=lanczos",
                    f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2", "setsar=1", "format=yuv420p"]
        cmd = [ffmpeg, "-y", "-i", str(src)]
        audio_exists = has_audio(src)
        if not audio_exists:
            cmd += ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=48000"]
            cmd += ["-map", "0:v:0", "-map", "1:a:0"]
        if target_seconds is not None:
            target_seconds = max(0.1, float(target_seconds))
            # Clone-pad a shot if a render is fractionally short after H3 frame-grid rounding;
            # trim both audio and video to the exact editor duration.
            vf_parts.extend([f"tpad=stop_mode=clone:stop_duration={target_seconds}", f"trim=duration={target_seconds}", "setpts=PTS-STARTPTS"])
            cmd += ["-vf", ",".join(vf_parts)]
            if audio_exists:
                cmd += ["-af", f"apad,atrim=duration={target_seconds},aresample=48000:async=1:first_pts=0"]
            else:
                cmd += ["-af", f"atrim=duration={target_seconds}"]
            cmd += ["-t", str(target_seconds)]
        else:
            cmd += ["-vf", ",".join(vf_parts)]
            if audio_exists:
                cmd += ["-af", "aresample=async=1:first_pts=0"]
        cmd += ["-r", str(fps), "-c:v", video_codec, "-preset", "medium", "-crf", str(crf),
                "-c:a", "aac", "-b:a", audio_bitrate, "-ar", "48000", "-movflags", "+faststart", str(target)]
        run(cmd)
        normalized.append(target)
    concat_file = work / "concat.txt"
    def quote(p: Path) -> str:
        return p.as_posix().replace("'", "'\\''")
    concat_file.write_text("\n".join("file '" + quote(p) + "'" for p in normalized) + "\n", encoding="utf-8")
    temp_out = work / "assembled.mp4"
    run([ffmpeg, "-y", "-f", "concat", "-safe", "0", "-i", str(concat_file),
         "-c", "copy", "-movflags", "+faststart", str(temp_out)])
    shutil.copy2(temp_out, out)
    return out
