#!/usr/bin/env python3
"""Voice a film's narration with Kokoro (runs on the CPU, no key) and measure word timings.

Usage: python3 pipeline/tts.py films/<id>

Reads  films/<id>/narration.json
  {"voice": "af_heart", "speed": 0.9, "lang": "a", "lead": 0.5, "gap": 0.35,
   "lines": [{"id": "L1", "text": "...", "pauseAfter": 0.6}, ...]}
Writes films/<id>/build/voice.wav (24 kHz mono) and films/<id>/voice.json:
  {"hash": "...", "dur": 12.3, "vo": [{"id": "L1", "text": "...", "from": 0.5, "to": 3.1,
                                       "words": [{"w": "Hello", "t": 0.52}, ...]}]}
voice.json's "vo" uses the timeline.json vo[] shape: copy it into timeline.json and set
meta.vo.status to RENDERED. Cue times come from these measured words, never from estimates.
"""
import hashlib
import json
import sys
from pathlib import Path

SR = 24000


def main():
    film = Path(sys.argv[1])
    spec_file = film / "narration.json"
    if not spec_file.exists():
        print("no narration.json: skipping voice")
        return
    spec = json.loads(spec_file.read_text())
    h = hashlib.sha256(spec_file.read_bytes()).hexdigest()[:16]
    wav, out = film / "build" / "voice.wav", film / "voice.json"
    if out.exists() and wav.exists() and json.loads(out.read_text()).get("hash") == h:
        print("voice unchanged: reusing build/voice.wav")
        return
    wav.parent.mkdir(parents=True, exist_ok=True)

    import numpy as np
    import soundfile as sf
    from kokoro import KPipeline  # imported late: slow, and not needed when cached
    pipe = KPipeline(lang_code=spec.get("lang", "a"), repo_id="hexgrad/Kokoro-82M")
    voice, speed = spec.get("voice", "af_heart"), float(spec.get("speed", 0.9))
    gap = float(spec.get("gap", 0.35))

    pieces = [np.zeros(int(SR * float(spec.get("lead", 0.5))), dtype=np.float32)]
    t = len(pieces[0]) / SR
    vo = []
    for line in spec["lines"]:
        start, words = t, []
        for res in pipe(line["text"], voice=voice, speed=speed, split_pattern=r"\n+"):
            audio = res.audio.numpy() if hasattr(res.audio, "numpy") else np.asarray(res.audio)
            for tok in (res.tokens or []):
                if getattr(tok, "start_ts", None) is not None and any(c.isalnum() for c in tok.text):
                    words.append({"w": tok.text, "t": round(t + tok.start_ts, 3)})
            pieces.append(audio.astype(np.float32))
            t += len(audio) / SR
        vo.append({"id": line["id"], "text": line["text"], "from": round(start, 3), "to": round(t, 3),
                   "words": words})
        pause = float(line.get("pauseAfter", gap))
        pieces.append(np.zeros(int(SR * pause), dtype=np.float32))
        t += pause

    audio = np.concatenate(pieces)
    sf.write(wav, audio, SR, subtype="PCM_16")
    out.write_text(json.dumps({"hash": h, "voice": voice, "speed": speed, "dur": round(t, 3), "vo": vo},
                              indent=1, ensure_ascii=False) + "\n")
    print(f"voice: {len(vo)} lines, {t:.1f} s -> {wav}")


if __name__ == "__main__":
    main()
