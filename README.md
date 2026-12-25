# shelf-first

Ask which Claude skill fits a task. It checks what you already have before suggesting anything new.

There are more skills than anyone can keep track of, and installing all of them is a bad idea: every enabled skill's name and description is loaded into each session. shelf-first keeps an index on your disk and adds one small skill that searches it.

## Quick start

You need Python 3.9 or newer, git, and Claude Code. The same commands work in PowerShell, bash and zsh (use `python3` if `python` is missing).

```
git clone https://github.com/DeveloperDaksh/shelf-first "$HOME/.claude/skills/shelf-first"
python "$HOME/.claude/skills/shelf-first/build.py"
```

Then ask Claude: "Which skill should I use to write a YouTube title?"

## What you get back

```
$ python search.py "youtube title and thumbnail" 1
- yt-package  [installable, jakeschincariol/youtube-agent-skill]
    Write and lint the title and thumbnail for a YouTube video as one pairing, checking truncation, duplication and vagueness before publish. Use for "title ideas", "what should I...
    get: claude plugin marketplace add Jakeschincariol/youtube-agent-skill; claude plugin install youtube-agent
```

Claude offers up to three matches, says which you already have, and installs nothing until you pick one and it has read the skill's files.

## See what you have

```
python "$HOME/.claude/skills/shelf-first/search.py" --mine
```

Or ask Claude: "What skills do I have?" It lists what is installed and what is downloaded but not enabled, reading your machine directly, so it works before the first build.

It reads `~/.claude/skills`, plugins enabled for your user account and downloaded plugin marketplaces. It does not see skills built into Claude, skills inside a single project, or skills uploaded to claude.ai.

## What is indexed

| Source | How you get it |
| --- | --- |
| Skills in `~/.claude/skills` | You have them |
| Plugins and marketplaces already on your machine | Already enabled, or one `claude plugin` command |
| The public GitHub repos in [sources.json](sources.json) | One command, shown with each result |
| [skillsclau.de](https://skillsclau.de/) public lists (off unless you ask) | Manual download from the site |

To include skillsclau.de, run `build.py --skillsclau`. It reads the site's sitemap, `llms-full.txt` and a few thousand skill pages, three at a time, so the first run is slow. It stays out of `/api/` and `/dl/`, as the site's `robots.txt` asks. Check that the site is happy with your use before sharing what you collect.

## What it reads and sends

- Reads the name and description of each skill on your machine and in the listed repos, and which plugins are switched on (`enabledPlugins` in `~/.claude/settings.json`).
- Contacts `api.github.com` and `raw.githubusercontent.com`, plus skillsclau.de if you pass the flag.
- Uploads nothing. The result, `catalog.json`, stays on your disk and git ignores it, because it lists your own skills.

If GitHub reports a rate limit, set `GITHUB_TOKEN`.

## Limits

- **It is not a safety check.** Nothing listed has been reviewed. Skills can run scripts on your computer, so read one before installing it. Descriptions are each author's own claims.
- **It matches words, not meaning.** A good skill described in other words, or in another language, can be missed.
- **Licences differ.** Check the source repo's licence before you build on a skill.

## Marking what works

Add a skill's name to `worked.txt` (one per line, in this folder) and it is suggested first next time.

## Add a source

Know a good skill repo? See [CONTRIBUTING.md](CONTRIBUTING.md).

## Credits

The skills belong to their authors. shelf-first copies none of them into this repo; [sources.json](sources.json) only points to where they live.

MIT licence. Not affiliated with Anthropic.
