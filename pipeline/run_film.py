#!/usr/bin/env python3
"""Build one film end to end. GitHub Actions runs this; it also runs anywhere with the same tools.

Usage: python3 pipeline/run_film.py films/<id> [--stage assets|draft|master]

Stages (default from film.json "stage"):
  assets  images (Flux via Cloudflare) + voice (Kokoro) + word timings. No video.
  draft   assets, timeline check, full-size render at film.json "draftFps" (default 15), mix, QA -> films/<id>/qa/
  master  assets, timeline check, full render, mix, QA. QA FAIL stops the release unless
          film.json has "qaWaiver": "<reason>".
"""
import argparse
import copy
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
SKILL = REPO / "skills" / "video-director" / "scripts"


def run(cmd, check=True):
    print("+", " ".join(str(c) for c in cmd), flush=True)
    return subprocess.run([str(c) for c in cmd], check=check).returncode


def srt_time(t):
    ms = int(round(t * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def write_srt(voice, out):
    blocks = []
    for i, line in enumerate(voice["vo"], 1):
        blocks.append(f"{i}\n{srt_time(line['from'])} --> {srt_time(line['to'])}\n{line['text']}\n")
    out.write_text("\n".join(blocks))


def mix_audio(film_dir, film, dur, out):
    """Voice + optional music bed + optional cues, normalised to -14 LUFS / -1.5 dBTP."""
    inputs, filters, labels = [], [], []
    n = 0  # ffmpeg input index
    voice = film_dir / "build" / "voice.wav"
    if voice.exists():
        inputs += ["-i", voice]
        labels.append(f"[{n}:a]")
        n += 1
    music = film.get("music")  # {"src": "assets/music.mp3", "gainDb": -20}
    if music:
        inputs += ["-stream_loop", "-1", "-i", film_dir / music["src"]]
        fade = max(0.0, dur - 2.0)
        filters.append(f"[{n}:a]volume={music.get('gainDb', -20)}dB,atrim=0:{dur},afade=t=out:st={fade}:d=2[m]")
        labels.append("[m]")
        n += 1
    for k, cue in enumerate(film.get("cues", [])):  # [{"src": "assets/sfx/pop.wav", "at": 3.2, "gainDb": -6}]
        idx = n
        n += 1
        inputs += ["-i", film_dir / cue["src"]]
        ms = int(round(float(cue["at"]) * 1000))
        filters.append(f"[{idx}:a]volume={cue.get('gainDb', 0)}dB,adelay={ms}|{ms}[c{k}]")
        labels.append(f"[c{k}]")
    if not labels:
        return None
    mix = "".join(labels) + (f"amix=inputs={len(labels)}:normalize=0:duration=longest," if len(labels) > 1 else "")
    filters.append(f"{mix}apad,atrim=0:{dur},aresample=48000[out]")
    raw = out.with_name("mix-raw.wav")
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", *inputs, "-filter_complex", ";".join(filters),
         "-map", "[out]", "-ac", "2", raw])
    # Two-pass loudness: measure, then apply linearly (one pass undershoots on short or sparse audio).
    target = "I=-14:TP=-1.5:LRA=11"
    probe = subprocess.run(["ffmpeg", "-hide_banner", "-i", raw, "-af", f"loudnorm={target}:print_format=json",
                            "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
    m = json.loads(probe[probe.rindex("{"):probe.rindex("}") + 1])
    measured = (f"measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
                f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", raw, "-af",
         f"loudnorm={target}:{measured},aresample=48000", "-c:a", "aac", "-b:a", "192k", out])
    return out


def draft_timeline(tl, fps):
    """A draft renders at a lower frame rate: tell QA the rate it should expect."""
    tl = copy.deepcopy(tl)
    tl["meta"]["fps"] = fps
    return tl


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("film")
    ap.add_argument("--stage", default="")
    a = ap.parse_args()
    film_dir = Path(a.film)
    fid = film_dir.name
    film = json.loads((film_dir / "film.json").read_text())
    stage = a.stage or film.get("stage", "draft")
    if stage not in ("assets", "draft", "master"):
        raise SystemExit(f"unknown stage {stage!r}")
    print(f"== {fid}: stage {stage}", flush=True)
    build = film_dir / "build"
    build.mkdir(exist_ok=True)

    run([sys.executable, HERE / "gen_images.py", film_dir])
    run([sys.executable, HERE / "tts.py", film_dir])
    if stage == "assets":
        print("assets ready: images in assets/img/, word timings in voice.json")
        return

    if stage == "master":
        sys.path.insert(0, str(HERE))
        import prompt_guard
        todo = prompt_guard.unreviewed(film_dir)
        if todo:
            raise SystemExit("copyright review missing for images: " + ", ".join(todo) +
                             ' (add "review": {"ok": true, "notes": "..."} to each after looking at it)')

    tl_file = film_dir / "timeline.json"
    if not tl_file.exists():
        raise SystemExit("timeline.json is required for draft and master (schema: skills/video-director/references/briefs.md §2)")
    run([sys.executable, SKILL / "check_timeline.py", tl_file])

    fps = int(film.get("draftFps", 15)) if stage == "draft" else int(film.get("fps", 30))
    video_only = build / "video-only.mp4"
    run(["node", HERE / "render.mjs", film_dir, video_only, fps, 23 if stage == "draft" else 18])

    dur = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0",
                                video_only], capture_output=True, text=True, check=True).stdout.strip())
    audio = mix_audio(film_dir, film, dur, build / "mix.m4a")
    final = build / f"{fid}-{stage}.mp4"
    if audio:
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", video_only, "-i", audio, "-map", "0:v",
             "-map", "1:a", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart",
             final])
    else:
        run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-i", video_only, "-c", "copy",
             "-movflags", "+faststart", final])

    voice_json = film_dir / "voice.json"
    if voice_json.exists():
        write_srt(json.loads(voice_json.read_text()), build / f"{fid}.srt")

    tl = json.loads(tl_file.read_text())
    qa_tl = build / "timeline-qa.json"
    qa_tl.write_text(json.dumps(draft_timeline(tl, fps) if stage == "draft" else tl))
    qa_args = ["--loop"] if tl["meta"].get("loop") else []
    code = run([sys.executable, SKILL / "qa_video.py", final, "--out", film_dir / "qa", "--beats", qa_tl, *qa_args],
               check=False)
    print(f"QA {'PASS/WARN' if code == 0 else 'FAIL'}: see films/{fid}/qa/report.md")
    if stage == "master" and code != 0 and not film.get("qaWaiver"):
        raise SystemExit("QA failed on the master: fix it, or add film.json \"qaWaiver\": \"<reason>\"")


if __name__ == "__main__":
    main()
