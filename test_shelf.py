"""python test_shelf.py  (no network, no third-party packages)"""
import json
import tempfile
from pathlib import Path

from build import describe, local_skills
from search import HERE, how_to_get, rank, words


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
shelf = skill("x", "", status="downloaded-not-enabled", source="this machine",
              path="~/.claude/plugins/marketplaces/official/plugins/kit/skills/x/SKILL.md")
assert how_to_get(shelf, {}) == "claude plugin install kit@official"

assert describe("---\nname: demo\ndescription: >\n  Two\n  lines\n---\n", "x") == ("demo", "Two lines")
assert describe("# Just a heading\n", "folder") == ("folder", "Just a heading")
assert len(describe("---\ndescription: " + "word " * 200 + "\n---\n", "x")[1]) <= 183

with tempfile.TemporaryDirectory() as empty:
    assert local_skills(Path(empty)) == []  # a machine with no skills is fine
    folder = Path(empty) / ".claude" / "skills" / "demo"
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text("---\nname: demo\ndescription: A demo\n---\n", encoding="utf-8")
    assert [s["name"] for s in local_skills(Path(empty))] == ["demo"]

for repo, source in json.loads((HERE / "sources.json").read_text(encoding="utf-8")).items():
    assert repo.count("/") == 1 and source["skills"], repo

print("ok")
