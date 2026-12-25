"""python test_shelf.py  (no network, no third-party packages)"""
import json
import tempfile
from pathlib import Path

from build import describe, local_skills
from search import HERE, how_to_get, mine, rank, words


def skill(name, description, status="installable", source="a/b", path="skills/x/SKILL.md"):
    return {"name": name, "description": description, "status": status, "source": source, "path": path}


def names(catalog, query, worked=()):
    return [s["name"] for s in rank(query, catalog, set(worked))]


catalog = [
    skill("video-maker", "Make promo videos from web pages"),
    skill("video-owned", "Make promo videos from web pages", status="installed"),
    skill("video-maker--someone", "Make promo videos from web pages", status="on-skillsclau"),
    skill("invoices", "Track unpaid bills"),
]
# What you have comes first, and copies of the same skill are listed once.
assert names(catalog, "make a promo video") == ["video-owned", "video-maker"]
# A skill that worked before goes to the top.
assert names(catalog, "make a promo video", worked=["video-maker"])[0] == "video-maker"
# No shared words means no suggestion, not a random one.
assert names(catalog, "plumbing repair") == []
assert words("writing emails") == words("write email")

outreach = [
    skill("cold-outreach", "Cold email outreach: outreach emails for cold outreach"),
    skill("cold-email-owned", "Write a cold email", status="installed"),
    skill("calendar-owned", "Plan outreach dates", status="installed"),
]
found = names(outreach, "cold email outreach")
assert found[0] == "cold-email-owned"
assert found.index("calendar-owned") > found.index("cold-outreach")  # barely relevant: no queue jump

# The original beats a directory copy, even if the copy is better worded.
pair = [skill("Hyperframes", "video video html video", status="on-skillsclau"),
        skill("hyperframes", "Render HTML to video")]
assert [s["status"] for s in rank("html video", pair, set())] == ["installable"]

# A hostile skill name must never reach a command the user might run.
hostile = skill("x; rm -rf ~", "")
assert "rm -rf" not in how_to_get(hostile, {})
assert how_to_get(skill("ok-name", ""), {}) == "npx skills add a/b --skill ok-name"
assert how_to_get(skill("x", ""), {"a/b": {"install": "custom"}}) == "custom"
assert how_to_get({**skill("x", "", status="downloaded-not-enabled"), "get": "claude plugin install kit@m"}, {}) \
    == "claude plugin install kit@m"

assert describe("---\nname: demo\ndescription: >\n  Two\n  lines\n---\n", "x") == ("demo", "Two lines")
assert describe("# Just a heading\n", "folder") == ("folder", "Just a heading")
assert len(describe("---\ndescription: " + "word " * 200 + "\n---\n", "x")[1]) <= 183

with tempfile.TemporaryDirectory() as empty:
    assert local_skills(Path(empty)) == []  # a machine with no skills is fine
    folder = Path(empty) / ".claude" / "skills" / "demo"
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text("---\nname: demo\ndescription: A demo\n---\n", encoding="utf-8")
    assert [s["name"] for s in local_skills(Path(empty))] == ["demo"]

# Plugins: enabled ones count as installed, wherever their files are; the rest are labelled by what to do.
with tempfile.TemporaryDirectory() as temp:
    plugins = Path(temp) / ".claude" / "plugins"

    def add(folder, name):
        (plugins / folder / "skills" / name).mkdir(parents=True)
        (plugins / folder / "skills" / name / "SKILL.md").write_text(f"---\nname: {name}\n---\n", encoding="utf-8")

    add("marketplaces/m/plugins/kit", "a")      # enabled, so its marketplace copy is not listed again
    add("marketplaces/m/plugins/other", "b")    # never installed
    add("cache/m/kit/1", "a")
    add("cache/m/external/1", "c")              # enabled, and only in the cache
    add("cache/m/off/1", "d")                   # installed, then switched off
    add("cache/m/elsewhere/1", "e")             # installed for one project only
    (plugins / "installed_plugins.json").write_text(json.dumps({"plugins": {
        f"{n}@m": [{"scope": "project" if n == "elsewhere" else "user",
                    "installPath": str(plugins / "cache" / "m" / n / "1")}]
        for n in ("kit", "external", "off", "elsewhere")}}), encoding="utf-8")
    (plugins.parent / "settings.json").write_text(json.dumps({"enabledPlugins": {
        "kit@m": True, "external@m": True, "off@m": False}}), encoding="utf-8")

    got = {s["name"]: (s["status"], s.get("get")) for s in local_skills(Path(temp))}
    assert got == {"a": ("installed", None), "c": ("installed", None),
                   "b": ("downloaded-not-enabled", "claude plugin install other@m"),
                   "d": ("downloaded-not-enabled", "claude plugin enable off@m")}, got
    listing = mine(local_skills(Path(temp)))
    assert "Installed (2)" in listing and "Downloaded, not enabled (2)" in listing

for repo, source in json.loads((HERE / "sources.json").read_text(encoding="utf-8")).items():
    assert repo.count("/") == 1 and source["skills"], repo

print("ok")
