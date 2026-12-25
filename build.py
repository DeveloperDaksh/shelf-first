"""Build catalog.json: names and descriptions of skills. Installs and runs nothing.

Usage: python build.py               your machine, plus the repos in sources.json
       python build.py --skillsclau  also the public lists of skillsclau.de (slow the first time)

Set GITHUB_TOKEN if GitHub says you have hit its rate limit.
"""
import html
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
SITE = "https://skillsclau.de"
CACHE = HERE / ".cache" / "skillsclau.json"
FAILURES = (urllib.error.URLError, TimeoutError, ConnectionError)


def short(text):
    """Third-party text: one line, capped, so a long 'description' cannot carry much."""
    text = " ".join(text.strip().strip("\"'").split())
    return text if len(text) <= 180 else text[:180].rsplit(" ", 1)[0] + "..."


def describe(text, fallback):
    """Name and short description from SKILL.md frontmatter."""
    front = re.match(r"\ufeff?---\s*\n(.*?)\n---", text, re.S)
    fields, key = {}, None
    for line in (front.group(1).splitlines() if front else []):
        top = re.match(r"([\w-]+):\s*(.*)", line)
        if top:
            key = top.group(1)
            fields[key] = "" if re.fullmatch(r"[>|][+-]?", top.group(2)) else top.group(2)
        elif key and line.startswith((" ", "\t")):
            fields[key] += " " + line.strip()
    desc = fields.get("description", "")
    if not desc:
        heading = re.search(r"^#\s+(.+)$", text, re.M)
        desc = heading.group(1) if heading else ""
    return fields.get("name", "").strip().strip("\"'") or fallback, short(desc)


def get(url, headers=None):
    """One page, three tries. A 4xx answer will not change, so it is not retried."""
    request = urllib.request.Request(url, headers={"User-Agent": "shelf-first", **(headers or {})})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=30) as response:
                return response.read().decode("utf-8", errors="replace")
        except FAILURES as error:
            if attempt == 2 or 400 <= getattr(error, "code", 0) < 500:
                raise
            time.sleep(3 * (attempt + 1))


def shown(path, home):
    return "~/" + path.relative_to(home).as_posix() if path.is_relative_to(home) else path.as_posix()


def local(home, pattern, root, status):
    for f in sorted(root.glob(pattern)):
        name, desc = describe(f.read_text(encoding="utf-8", errors="replace"), f.parent.name)
        yield {"name": name, "description": desc, "status": status,
               "source": "this machine", "path": shown(f, home)}


def settings(path):
    try:
        return json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return {}


def plugin_command(verb, key, path):
    """The key comes from a folder or file name, so it goes into a command only if it is plain."""
    return f"claude plugin {verb} {key}" if re.fullmatch(r"[\w.-]+@[\w.-]+", key) else f"see {path}"


def plugin_skills(home):
    plugins = home / ".claude" / "plugins"
    switches = settings(home / ".claude" / "settings.json").get("enabledPlugins", {})
    seen = set()  # (marketplace, skill) already listed from an installed plugin
    for key, installs in settings(plugins / "installed_plugins.json").get("plugins", {}).items():
        for install in installs:
            folder = install.get("installPath")
            # Project installs only apply inside that project.
            if not folder or install.get("scope") in ("project", "local"):
                continue
            enabled = switches.get(key) is True
            for s in local(home, "**/SKILL.md", Path(folder), "installed" if enabled else "downloaded-not-enabled"):
                if not enabled:
                    s["get"] = plugin_command("enable", key, s["path"])
                seen.add((key.rpartition("@")[2], s["name"]))
                yield s
    markets = plugins / "marketplaces"
    for f in sorted(markets.glob("**/SKILL.md")):
        parts = f.relative_to(markets).parts
        s = next(local(home, "SKILL.md", f.parent, "downloaded-not-enabled"))
        if (parts[0], s["name"]) in seen:
            continue
        in_plugin = len(parts) > 3 and parts[1] in ("plugins", "external_plugins")
        s["get"] = (plugin_command("install", f"{parts[2]}@{parts[0]}", s["path"]) if in_plugin
                    else f"part of the {parts[0]} marketplace, see {s['path']}")
        yield s


def local_skills(home):
    """What this machine holds: your skills folder, installed plugins and downloaded marketplaces."""
    root = home / ".claude" / "skills"
    # List the folders first: pathlib's glob does not follow linked ones on every Python version.
    folders = [d for d in sorted(root.iterdir()) if d.is_dir() and d.resolve() != HERE] if root.is_dir() else []
    return [s for d in folders for s in local(home, "SKILL.md", d, "installed")] + list(plugin_skills(home))


def repo_files(repo, patterns):
    """Paths of the skill files in one repo. A repo that has moved or gone is skipped, not fatal."""
    token = os.environ.get("GITHUB_TOKEN")
    try:
        tree = json.loads(get(f"https://api.github.com/repos/{repo}/git/trees/HEAD?recursive=1",
                              {"Authorization": f"Bearer {token}"} if token else None))
    except FAILURES as error:
        print(f"  skipped {repo}: {error}")
        return []
    if tree.get("truncated"):
        print(f"  warning: {repo} is too big to list in full")
    return [(repo, item["path"]) for item in tree["tree"]
            if any(re.search(p, item["path"]) for p in patterns)]


def repo_skill(job):
    repo, path = job
    try:
        text = get(f"https://raw.githubusercontent.com/{repo}/HEAD/{urllib.parse.quote(path)}")
    except FAILURES as error:
        print(f"  skipped {repo}/{path}: {error}")
        return None
    parts = Path(path).parts
    name, desc = describe(text, parts[-2] if len(parts) > 1 else repo.split("/")[1])
    return {"name": name, "description": desc, "status": "installable", "source": repo, "path": path}


def repo_skills(sources):
    jobs = [job for repo, source in sources.items() for job in repo_files(repo, source["skills"])]
    with ThreadPoolExecutor(8) as pool:
        return [skill for skill in pool.map(repo_skill, jobs) if skill]


def site_page(slug):
    try:
        page = get(f"{SITE}/s/{slug}")
    except FAILURES:
        return slug, None  # not cached, so the next build tries again
    finally:
        time.sleep(0.3)  # keep the load on someone else's site low
    title = re.search(r"<title>(.*?) Claude skill \|", page)
    meta = re.search(r'<meta name="description" content="([^"]*)"', page)
    return slug, {"name": html.unescape(title.group(1)) if title else slug,
                  "description": html.unescape(meta.group(1)) if meta else ""}


def site_skills():
    """Only the sitemap, llms-full.txt and skill pages: robots.txt forbids /api/ and /dl/."""
    listed = get(f"{SITE}/sitemap.xml") + get(f"{SITE}/llms-full.txt")
    slugs = sorted(set(re.findall(r"skillsclau\.de/s/([a-z0-9][a-z0-9._-]*)", listed)))
    cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
    todo = [s for s in slugs if s not in cache]
    CACHE.parent.mkdir(exist_ok=True)
    with ThreadPoolExecutor(3) as pool:
        for done, (slug, found) in enumerate(pool.map(site_page, todo), 1):
            if found:
                cache[slug] = found
            if done % 100 == 0 or done == len(todo):
                CACHE.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
                print(f"  skillsclau.de {done}/{len(todo)}", flush=True)
    result = []
    for slug in slugs:
        page = cache.get(slug, {"name": slug, "description": ""})
        # The site appends "Claude skill for <category> (/command), ..." and sometimes cuts it off.
        desc = re.sub(r"\s*Claude skill for [\w &-]*(\(.*)?$", "", page["description"])
        result.append({"name": page["name"], "description": short(desc), "status": "on-skillsclau",
                       "source": "skillsclau.de", "path": f"{SITE}/s/{slug}"})
    return result


def main(argv):
    sources = json.loads((HERE / "sources.json").read_text(encoding="utf-8"))
    skills = local_skills(Path.home()) + repo_skills(sources)
    if "--skillsclau" in argv:
        skills += site_skills()
    (HERE / "catalog.json").write_text(json.dumps(skills, indent=1, ensure_ascii=False), encoding="utf-8")
    counts = {}
    for s in skills:
        counts[s["status"]] = counts.get(s["status"], 0) + 1
    for status, n in counts.items():
        print(f"{n:5}  {status}")
    print(f"{len(skills):5}  total, saved to {HERE / 'catalog.json'}")


if __name__ == "__main__":
    main(sys.argv[1:])
