#!/usr/bin/env python3
"""Copyright guard for image prompts. Every prompt passes here before any image is requested.

  python3 pipeline/prompt_guard.py films/<id>      # check one film's images.json, exit 1 on a block

Three layers:
1. BLOCK  a prompt that asks for protected material: a living or named artist's style, a studio's
          look, a franchise character, a brand or logo, a celebrity, or a trademarked landmark.
          The list below is a floor, not the whole law: anything recognisable and owned is out.
2. CLAUSE every prompt must end with the originality clause (added automatically when missing), so
          the model is told: original, fictional, no text, logos, brands, landmarks or characters.
3. REVIEW a master render is refused until every image in images.json has
          "review": {"ok": true, "notes": "..."} written after LOOKING at the image
          (no stray text or logo, no lookalike character, person or landmark).
"""
import json
import re
import sys
from pathlib import Path

CLAUSE = ("Original composition. No text, letters, numbers, signs, logos, brand names, watermarks, "
          "famous landmarks, celebrities or copyrighted characters anywhere in the image.")

# Phrases that ask for someone else's protected work or identity.
PATTERNS = [
    r"\bin the style of\b", r"\bstyle of\b", r"\binspired by\b", r"\bà la\b", r"\bfan ?art\b",
    r"\blook(s)? like\b", r"\blookalike\b", r"\bresembl(e|es|ing)\b(?! any real person)",
    r"\btrademark", r"\bcopyright(ed)?\b(?! characters anywhere)", r"©|®|™",
    r"\blogo of\b", r"\bbranded\b", r"\bcelebrity\b(?!ies)",
    r"\bscreenshot\b", r"\bmovie still\b", r"\bfrom the (film|movie|show|series|game|anime|comic)\b",
]

# Owned names: studios, franchises, characters, brands, trademarked landmarks, artists.
# Multi-word names match as phrases; single names match as whole words. Ordinary words that are also
# brands (apple, amazon, frozen, coke) are left out on purpose: judge those by the review step.
MULTI = ["star wars", "hello kitty", "peppa pig", "paw patrol", "sesame street", "looney tunes",
         "harry potter", "lord of the rings", "game of thrones", "hot wheels", "chhota bheem",
         "motu patlu", "one piece", "dragon ball", "studio ghibli", "louis vuitton", "red bull",
         "empire state building", "eiffel tower at night", "hollywood sign", "sydney opera house",
         "burj khalifa", "chrysler building", "flatiron building", "van gogh", "greg rutkowski",
         "wes anderson", "tim burton", "dc comics", "apple logo", "google logo", "amazon logo"]
SINGLE = ["disney", "pixar", "dreamworks", "ghibli", "miyazaki", "marvel", "batman", "superman",
          "spider-man", "spiderman", "avengers", "jedi", "pokemon", "pikachu", "nintendo", "mario",
          "zelda", "minecraft", "fortnite", "roblox", "lego", "barbie", "sanrio", "bluey", "cocomelon",
          "muppet", "muppets", "mickey", "hogwarts", "tolkien", "simpsons", "shrek", "minions",
          "transformers", "teletubbies", "doraemon", "shin-chan", "naruto", "coca-cola", "pepsi", "nike",
          "adidas", "iphone", "samsung", "youtube", "instagram", "facebook", "tiktok", "starbucks",
          "mcdonald's", "mcdonalds", "tesla", "ferrari", "lamborghini", "rolex", "gucci", "chanel",
          "netflix", "picasso", "monet", "dali", "warhol", "banksy", "hokusai", "rembrandt", "vermeer",
          "kinkade", "artgerm", "mucha"]


def body(prompt):
    """The prompt without the originality clause (the clause itself names what it forbids)."""
    return prompt.replace(CLAUSE, "")


def problems(prompt):
    text = body(prompt).lower()
    found = [f"asks for protected style/identity: '{m.group(0)}'" for p in PATTERNS
             for m in [re.search(p, text)] if m]
    found += [f"names owned work/brand/landmark/artist: '{n}'" for n in MULTI if n in text]
    found += [f"names owned work/brand/artist: '{w}'" for w in SINGLE
              if re.search(r"(?<![\w-])" + re.escape(w) + r"(?![\w-])", text)]
    return found


def with_clause(prompt):
    p = prompt.strip()
    return p if CLAUSE.lower() in p.lower() else f"{p.rstrip('.')}. {CLAUSE}"


def check_film(film):
    spec = json.loads((Path(film) / "images.json").read_text())
    bad = {i["id"]: problems(i["prompt"]) for i in spec}
    bad = {k: v for k, v in bad.items() if v}
    for k, v in bad.items():
        print(f"BLOCKED {k}: " + "; ".join(v))
    return not bad


def unreviewed(film):
    f = Path(film) / "images.json"
    if not f.exists():
        return []
    return [i["id"] for i in json.loads(f.read_text())
            if not (isinstance(i.get("review"), dict) and i["review"].get("ok") is True and i["review"].get("notes"))]


if __name__ == "__main__":
    ok = check_film(sys.argv[1])
    print("prompt guard: OK" if ok else "prompt guard: BLOCKED")
    sys.exit(0 if ok else 1)
