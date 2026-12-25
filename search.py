"""Suggest skills for a task, or list your own.

python search.py "make a promo video" [how many]
python search.py --mine
"""
import json
import math
import re
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
STOP = set("a an and any are be build can claude create for from get how i in is it make me my need "
           "of on or our skill some that the this to use user want when with you your".split())
# Preference when the words match about equally well: what you already have comes first.
WEIGHT = {"installed": 1.4, "downloaded-not-enabled": 1.1, "installable": 1.0, "on-skillsclau": 0.9}


def words(text):
    """Lowercase words with crude endings removed, so 'emails' and 'email' meet."""
    found = []
    for w in re.findall(r"[a-z0-9]+", text.lower()):
        if w not in STOP:
            w = re.sub(r"(ing|es|s)$", "", w) if len(w) > 4 else w
            found.append(w[:-1] if len(w) > 3 and w.endswith("e") else w)
    return found


def key(s):
    """Two entries with the same key are treated as the same skill."""
    return re.sub(r"[^a-z0-9]", "", s["name"].split("--")[0].lower()) or s["name"]


def rank(query, catalog, worked):
    """BM25 over name (counted three times), repo name and description."""
    # A directory copy is dropped when we know the original: one command beats a manual download.
    originals = {key(s) for s in catalog if s["status"] != "on-skillsclau"}
    skills = [s for s in catalog
              if s["status"] in WEIGHT and not (s["status"] == "on-skillsclau" and key(s) in originals)]
    docs = [Counter(words(s["name"].split("--")[0]) * 3 + words(s["description"])
                    + words(s["source"].split("/")[-1] if "/" in s["source"] else "")) for s in skills]
    if not docs:
        return []
    average = sum(sum(d.values()) for d in docs) / len(docs) or 1
    asked = set(words(query))
    rarity = {w: math.log(1 + (len(docs) - n + 0.5) / (n + 0.5))
              for w in asked for n in [sum(w in d for d in docs)]}
    scored = []
    for s, d in zip(skills, docs):
        length = 1.5 * (0.25 + 0.75 * sum(d.values()) / average)
        score = sum(rarity[w] * d[w] * 2.5 / (d[w] + length) for w in asked if w in d)
        if score:
            # Matching more of the request beats repeating one word of it.
            score *= (sum(w in d for w in asked) / len(asked)) * WEIGHT[s["status"]]
            scored.append((score * (1.6 if s["name"].lower() in worked else 1), s))

    # Skills you have, or have marked as working, go to the top if they score at least half the best.
    best = max((score for score, _ in scored), default=0)

    def order(pair):
        score, s = pair
        mine = s["status"] == "installed" or s["name"].lower() in worked
        return not (mine and score >= best / 2), -score

    scored.sort(key=order)
    seen, result = set(), []
    for _, s in scored:
        if key(s) not in seen:
            seen.add(key(s))
            result.append(s)
    return result


def how_to_get(s, sources):
    if s["status"] == "installed":
        return "already installed"
    if s["status"] == "on-skillsclau":
        return f"download from {s['path']} (email sign-in), then upload under Customize > Skills"
    if s.get("get"):  # worked out by build.py for plugins on this machine
        return s["get"]
    known = sources.get(s["source"], {}).get("install")
    if known:
        return known
    # The name was written by a stranger and ends up in a command: allow nothing a shell would read.
    if re.fullmatch(r"\w[\w.-]*", s["name"]):
        return f"npx skills add {s['source']} --skill {s['name']}"
    return f"npx skills add {s['source']}  (then pick it from the list)"


def mine(skills):
    """A plain list of what is on this machine."""
    lines = []
    for status, title in (("installed", "Installed"), ("downloaded-not-enabled", "Downloaded, not enabled")):
        group = {s["name"]: s["description"] for s in skills if s["status"] == status}
        lines.append(f"\n{title} ({len(group)})")
        lines += [f"- {name}: {group[name][:90]}" for name in sorted(group, key=str.lower)]
    lines.append("\nNot listed: skills built into Claude, skills inside one project, uploads to claude.ai.")
    return "\n".join(lines).strip()


def read_json(path, missing):
    if not path.exists():
        raise SystemExit(missing)
    return json.loads(path.read_text(encoding="utf-8"))


def main(argv):
    if not argv:
        raise SystemExit(__doc__)
    if argv[0] == "--mine":  # read live, so it works before the first build
        from build import local_skills
        print(mine(local_skills(Path.home())))
        return
    catalog = read_json(HERE / "catalog.json", "No catalogue yet: run python build.py")
    sources = read_json(HERE / "sources.json", "sources.json is missing")
    notes = HERE / "worked.txt"
    worked = set()
    if notes.exists():
        worked = {line.strip().lower() for line in notes.read_text(encoding="utf-8").splitlines()
                  if line.strip() and not line.startswith("#")}
    found = rank(argv[0], catalog, worked)
    if not found:
        print("No match. Try other words.")
    for s in found[:int(argv[1]) if len(argv) > 1 else 8]:
        print(f"- {s['name']}  [{s['status']}, {s['source']}]\n"
              f"    {s['description']}\n    get: {how_to_get(s, sources)}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    main(sys.argv[1:])
