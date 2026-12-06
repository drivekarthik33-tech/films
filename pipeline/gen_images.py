#!/usr/bin/env python3
"""Generate a film's still images with FLUX.1 [schnell] on Cloudflare Workers AI (free daily allowance).

Usage: python3 pipeline/gen_images.py films/<id>

Reads  films/<id>/images.json   [{"id": "bg-city", "prompt": "...", "seed": 7, "steps": 4}, ...]
"seed" is NOT sent (Cloudflare refuses it): results are random, so change "seed" only to force a new take.
Writes films/<id>/assets/img/<id>.<jpg|png> and assets/img/manifest.json

An image is only requested again when its prompt, seed or steps change, so a fix round costs nothing.
Needs CLOUDFLARE_ACCOUNT_ID and CLOUDFLARE_API_TOKEN (GitHub Actions secrets).
Cost: about 58 Neurons per 1024x1024 image at 4 steps; the free allowance is 10,000 Neurons a day.
"""
import base64
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import prompt_guard  # noqa: E402  copyright guard: blocks owned names/styles, adds the originality clause

MODEL = "@cf/black-forest-labs/flux-1-schnell"


def call(account, token, body):
    url = f"https://api.cloudflare.com/client/v4/accounts/{account}/ai/run/{MODEL}"
    req = urllib.request.Request(url, data=json.dumps(body).encode(), method="POST",
                                 headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=180) as r:
        return json.loads(r.read())


def generate(account, token, prompt, steps):
    # Cloudflare's schema accepts only "prompt" and "steps" (max 8): no seed, no size (checked 2026-12-06).
    last = None
    for attempt in range(3):
        try:
            data = call(account, token, {"prompt": prompt, "steps": steps})
            img = (data.get("result") or {}).get("image")
            if not img:
                raise RuntimeError(f"no image in response: {str(data)[:300]}")
            return base64.b64decode(img)
        except urllib.error.HTTPError as e:
            last = f"HTTP {e.code}: {e.read()[:400].decode(errors='ignore')}"
            if e.code == 400:
                break
            if e.code == 429:
                raise SystemExit(f"Cloudflare daily free allowance or rate limit reached: {last}")
            time.sleep(5 * (attempt + 1))
        except (urllib.error.URLError, TimeoutError, RuntimeError) as e:
            last = str(e)
            time.sleep(5 * (attempt + 1))
    raise SystemExit(f"image request failed: {last}")


def main():
    film = Path(sys.argv[1])
    spec_file = film / "images.json"
    if not spec_file.exists():
        print("no images.json: skipping images")
        return
    spec = json.loads(spec_file.read_text())
    if not prompt_guard.check_film(film):
        raise SystemExit("prompt guard blocked images.json: rewrite the prompts as original, unbranded descriptions")
    out = film / "assets" / "img"
    out.mkdir(parents=True, exist_ok=True)
    man_file = out / "manifest.json"
    manifest = json.loads(man_file.read_text()) if man_file.exists() else {}

    todo = []
    for item in spec:
        iid, prompt = item["id"], prompt_guard.with_clause(item["prompt"])
        seed, steps = item.get("seed", 1), int(item.get("steps", 4))
        h = hashlib.sha256(json.dumps([prompt, seed, steps]).encode()).hexdigest()[:16]
        entry = manifest.get(iid)
        if entry and entry.get("hash") == h and (out / entry["file"]).exists():
            continue
        todo.append((iid, prompt, seed, steps, h))

    print(f"images: {len(spec)} listed, {len(todo)} to generate (about {len(todo) * 58} Neurons)")
    if not todo:
        return
    account, token = os.environ.get("CLOUDFLARE_ACCOUNT_ID"), os.environ.get("CLOUDFLARE_API_TOKEN")
    if not account or not token:
        raise SystemExit("CLOUDFLARE_ACCOUNT_ID / CLOUDFLARE_API_TOKEN are not set (repo Settings > Secrets > Actions)")

    for iid, prompt, seed, steps, h in todo:
        raw = generate(account, token, prompt, min(steps, 8))
        ext = "png" if raw[:4] == b"\x89PNG" else "jpg"
        old = manifest.get(iid, {}).get("file")
        if old and old != f"{iid}.{ext}" and (out / old).exists():
            (out / old).unlink()
        (out / f"{iid}.{ext}").write_bytes(raw)
        manifest[iid] = {"hash": h, "file": f"{iid}.{ext}", "seed": seed, "steps": steps, "model": MODEL,
                         "licence": "FLUX.1 [schnell], Apache-2.0", "prompt_sent": prompt}
        man_file.write_text(json.dumps(manifest, indent=2) + "\n")
        print(f"  {iid}.{ext}  {len(raw) // 1024} KB")

    # forget images no longer listed
    listed = {i["id"] for i in spec}
    for iid in [k for k in manifest if k not in listed]:
        f = out / manifest[iid]["file"]
        if f.exists():
            f.unlink()
        del manifest[iid]
    man_file.write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
