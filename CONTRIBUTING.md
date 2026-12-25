# Contributing

## Add a skill repo

Add one entry to `sources.json`:

```json
"owner/repo": {
  "skills": ["^skills/[^/]+/SKILL\\.md$"]
}
```

`skills` holds regular expressions for the paths of the skill files people can install. Leave out copies made for other editors, test fixtures and files that only work inside an app.

Add `"install"` only if `npx skills add owner/repo --skill name` does not work for that repo.

Then run:

```
python test_shelf.py
python build.py
```

In the pull request, say what the skills are for and whether they need a paid key.

## What gets reviewed closely

`install` commands are shown to users, who may run them. A pull request that adds one must use the commands from the repo's own README, and nothing that pipes a download into a shell.

## Code changes

Standard library only. Add a test to `test_shelf.py` for any change in behaviour.
