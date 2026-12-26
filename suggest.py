"""Proposes folders from your repositories: shared topics and name patterns first, then languages."""
import json
import re

from draw import COLORS

HEADER = """\
# Made by github-profile-folders from your public repositories. Change anything you like.
# Settings: https://github.com/lolloi/github-profile-folders#settings

style = "folders"   # or "cards", or "pixel"
"""
NICE = {"cli": "CLI", "ai": "AI", "api": "API", "ios": "iOS", "macos": "macOS", "css": "CSS", "html": "HTML",
        "ml": "ML", "ui": "UI", "ux": "UX", "npm": "npm", "js": "JS", "ts": "TS", "sdk": "SDK", "llm": "LLM",
        "pwa": "PWA", "sql": "SQL", "cpp": "C++", "csharp": "C#", "nodejs": "Node.js", "iot": "IoT", "3d": "3D",
        "sqlite": "SQLite", "asgi": "ASGI", "json": "JSON", "yaml": "YAML", "http": "HTTP", "svg": "SVG",
        "pdf": "PDF", "gui": "GUI", "aws": "AWS", "mcp": "MCP", "rss": "RSS", "vscode": "VS Code"}


def _title(word):
    words = [w for w in re.split(r"[-_.]+", word) if w]
    return " ".join(NICE.get(w, w.capitalize() if i == 0 else w) for i, w in enumerate(words))


def _candidates(repos, languages):
    """Every way to group: {(kind, key): {repository names}}; patterns remember how they are written."""
    groups, written = {}, {}
    for repo in repos:
        name = repo["name"].lower()
        for topic in repo["topics"]:
            if topic.lower() not in languages:
                groups.setdefault(("topics", topic.lower()), set()).add(repo["name"])
        start = re.match(r"([a-z0-9]{3,})([-_.])[a-z0-9]", name)   # "p-" or "is-" make poor folder names
        if start:
            groups.setdefault(("start", start[1]), set()).add(repo["name"])
            written.setdefault(("start", start[1]), set()).add(f"{start[1]}{start[2]}*")
        end = re.search(r"[a-z0-9]([-_.])([a-z0-9]{3,})$", name)
        if end and not end[2].isdigit():
            groups.setdefault(("end", end[2]), set()).add(repo["name"])
            written.setdefault(("end", end[2]), set()).add(f"*{end[1]}{end[2]}")
    return groups, written


def propose(repos, skip=(), limit=8):
    """The text of a folders.toml, or None when there is nothing to put in folders."""
    skip = {s.lower() for s in skip} | {".github"}
    mine = [r for r in repos if not r["fork"] and not r.get("archived") and r["name"].lower() not in skip]
    if not mine:
        return None
    least = 2 if len(mine) < 20 else 3
    most = max(least, len(mine) * 6 // 10)   # a group with nearly everything says nothing
    languages = {(r["language"] or "").lower() for r in mine}
    groups, written = _candidates(mine, languages)
    groups = {key: names for key, names in groups.items() if least <= len(names) <= most}

    chosen, covered, titles = [], set(), set()
    while groups and len(chosen) < limit:
        best = max(sorted(groups), key=lambda key: (len(groups[key] - covered), key[0] == "topics"))
        names = groups.pop(best)
        title = _title(best[1])
        if len(names - covered) < least:
            break
        if title.lower() in titles:
            continue
        rule = ("topics", [best[1]]) if best[0] == "topics" else ("repos", sorted(written[best]))
        chosen.append((title, rule, len(names)))
        covered |= names
        titles.add(title.lower())

    by_language = {}
    for repo in mine:
        if repo["name"] not in covered and repo["language"]:
            by_language.setdefault(repo["language"], set()).add(repo["name"])
    for language, names in sorted(by_language.items(), key=lambda item: (-len(item[1]), item[0])):
        if len(chosen) >= limit:
            break
        if (len(names) >= least or not chosen) and language.lower() not in titles:
            everyone = [r["name"] for r in mine if r["language"] == language]
            chosen.append((language, ("languages", [language]), len(everyone)))
            covered |= set(everyone)
            titles.add(language.lower())
    if not chosen:   # nothing in common and no languages: one folder with everything
        chosen.append(("Projects", ("repos", sorted((r["name"] for r in mine), key=str.lower)), len(mine)))
        covered = {r["name"] for r in mine}

    chosen.sort(key=lambda item: (-item[2], item[0].lower()))
    palette = list(COLORS)
    text = HEADER
    for i, (title, (key, values), _) in enumerate(chosen):
        text += (f'\n[[folder]]\nname = {json.dumps(title, ensure_ascii=False)}\n'
                 f'color = "{palette[i % len(palette)]}"\n'
                 f'{key} = [{", ".join(json.dumps(v, ensure_ascii=False) for v in values)}]\n')
    left = sorted((r["name"] for r in mine if r["name"] not in covered), key=str.lower)
    if left:
        more = f" and {len(left) - 20} more" if len(left) > 20 else ""
        text += f"\n# Not in any folder yet: {', '.join(left[:20])}{more}\n"
    return text
