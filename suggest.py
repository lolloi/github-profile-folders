"""Proposes folders from your repositories: shared topics and name patterns first, then languages,
then words that descriptions share. A repository with no topics is read by its description."""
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

# Words a description uses without saying what the repository is about.
PLAIN = set("""
a about after all allow also an and any app application arbitrary are as at based basic be been best better
between both build building built but by can code collection command could create created data do does done each
easy fast few file first for free from full generate get github has have helper how i implementation in inspired
into is it its just language library like lightweight line made make making many me minimal more most my new no
not of official old on one only open or other our out over package personal program project provide pure read repo
repository run running set show simple small so some source stuff support system that the their them these thing
this time tiny to tool toy try under up use used using various version very via was way we what when where which
who why wip with without work write written you your
con del della delle dei per una uno gli che non sono mio mia
les des pour avec une sur dans est mon
der die das und mit von ein eine zum zur ist mein
los las para por una como que mis
""".split())


def _stem(word):
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


def _written(text):
    """The words as they are written, lowercase; web addresses are not words."""
    return re.findall(r"[^\W_]+", re.sub(r"\S+://\S+|www\.\S+", " ", (text or "").lower()))


def words(text):
    """The words of a description, lowercase and without a plural "s": "CLI tools" -> ["cli", "tool"]."""
    return [_stem(w) for w in _written(text)]


def _title(word):
    words = [w for w in re.split(r"[-_.]+", word) if w]
    return " ".join(NICE.get(w, w.capitalize() if i == 0 else w) for i, w in enumerate(words))

ABOUT = 3   # folders from descriptions, at most


def _candidates(repos, languages):
    """Every way to group: {(kind, key): {repository names}}; patterns remember how they are written."""
    groups, written = {}, {}
    plain = {w for p in PLAIN for w in words(p)}
    for repo in repos:
        name = repo["name"].lower()
        if not repo["topics"]:   # the description stands in for the topics that are missing
            for word in set(_written(repo["description"])):
                stem = _stem(word)
                if len(stem) >= 3 and not stem.isdigit() and stem not in plain and word not in languages:
                    groups.setdefault(("about", stem), set()).add(repo["name"])
                    written.setdefault(("about", stem), []).append(word)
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
    groups = {key: names for key, names in groups.items()   # two descriptions can share a word by chance
              if (3 if key[0] == "about" else least) <= len(names) <= most}
    for kind, key in groups:   # repositories without topics that say the same thing come along
        said = set(words(key))
        if kind == "topics" and said:
            groups[kind, key] |= {r["name"] for r in mine if not r["topics"] and said <= set(words(r["description"]))}
    shared = {key: groups.pop(key) for key in sorted(groups) if key[0] == "about"}

    chosen, covered, titles = [], set(), set()
    while groups and len(chosen) < limit:
        best = max(sorted(groups), key=lambda key: (len(groups[key] - covered), key[0] == "topics"))
        names = groups.pop(best)
        title = _title(best[1])
        if len(names - covered) < least:
            break
        if title.lower() in titles:
            continue
        rule = {"topics": [best[1]]} if best[0] == "topics" else {"repos": sorted(written[best])}
        if best[0] == "topics" and any(not r["topics"] for r in mine if r["name"] in names):
            rule["about"] = [" ".join(_written(best[1]))]
        chosen.append((title, rule, len(names)))
        covered |= names
        titles.add(title.lower())

    by_language, grouped = {}, set(covered)
    for repo in mine:
        if repo["name"] not in covered and repo["language"]:
            by_language.setdefault(repo["language"], set()).add(repo["name"])
    for language, names in sorted(by_language.items(), key=lambda item: (-len(item[1]), item[0])):
        if len(chosen) >= limit:
            break
        if (len(names) >= least or not chosen) and language.lower() not in titles:
            everyone = [r["name"] for r in mine if r["language"] == language]
            chosen.append((language, {"languages": [language]}, len(everyone)))
            covered |= set(everyone)
            titles.add(language.lower())

    # In the room that is left: words that descriptions share, for repositories no topic or name grouped.
    room = min(ABOUT, limit - len(chosen))
    while shared and room > 0:
        best = max(shared, key=lambda key: len(shared[key] - grouped))
        names = shared.pop(best)
        word = max(sorted(set(written[best])), key=written[best].count)   # "games", if most write it so
        if len(names - grouped) < 3:
            break
        if _title(word).lower() in titles:
            continue
        names = {r["name"] for r in mine if best[1] in words(r["description"])}   # the rule takes these too
        chosen.append((_title(word), {"about": [word]}, len(names)))
        covered |= names
        grouped |= names
        titles.add(_title(word).lower())
        room -= 1
    if not chosen:   # nothing in common and no languages: one folder with everything
        chosen.append(("Projects", {"repos": sorted((r["name"] for r in mine), key=str.lower)}, len(mine)))
        covered = {r["name"] for r in mine}

    chosen.sort(key=lambda item: (-item[2], item[0].lower()))
    palette = list(COLORS)
    text = HEADER
    for i, (title, rule, _) in enumerate(chosen):
        text += f'\n[[folder]]\nname = {json.dumps(title, ensure_ascii=False)}\ncolor = "{palette[i % len(palette)]}"\n'
        for key, values in rule.items():
            text += f'{key} = [{", ".join(json.dumps(v, ensure_ascii=False) for v in values)}]\n'
    left = sorted((r["name"] for r in mine if r["name"] not in covered), key=str.lower)
    if left:
        more = f" and {len(left) - 20} more" if len(left) > 20 else ""
        text += f"\n# Not in any folder yet: {', '.join(left[:20])}{more}\n"
    return text
