#!/usr/bin/env python3
"""Puts your repositories into folders on your GitHub profile README.

Reads folders.toml (or proposes one), asks GitHub for your public repositories, then writes the
folder pictures, one page per folder, folders.json for the browser extension and a block in
README.md. Standard library only (Python 3.11+).
"""
import argparse
import http.client
import json
import os
import re
import sys

if sys.version_info < (3, 11):
    sys.exit(f"github-profile-folders needs Python 3.11 or newer; this is Python {sys.version.split()[0]}.")

import tomllib
import unicodedata
import urllib.error
import urllib.request
from fnmatch import fnmatchcase
from html import escape
from pathlib import Path
from urllib.parse import quote

import draw
import suggest

START, END = "<!-- profile-folders:start -->", "<!-- profile-folders:end -->"
OUT = "profile-folders"
MADE = "<!-- made by github-profile-folders -->"
RULES = ("repos", "topics", "languages", "about")
SETTINGS = {"name", "color", "folder", *RULES}
DEPTH = 4   # a folder page has headings # to ####


class Problem(Exception):
    """Something the user can fix; shown without a traceback."""


def load_config(path):
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise Problem(f"{path.name} not found.") from None
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise Problem(f"{path.name} is not valid TOML: {error}") from None
    unknown = set(data) - {"style", "folder"}
    if unknown:
        raise Problem(f'{path.name} has an unknown setting: {", ".join(sorted(unknown))}.')
    style = data.get("style", "folders")
    if style not in draw.STYLES:
        raise Problem(f'style "{style}" does not exist. Use one of: {", ".join(draw.STYLES)}.')
    if not isinstance(data.get("folder"), list) or not data["folder"]:
        raise Problem(f"{path.name} has no [[folder]].")
    palette, slugs, folders = list(draw.COLORS), set(), []
    for i, item in enumerate(data["folder"]):
        folder = _read_folder(item, [], palette[i % len(palette)], f"Folder number {i + 1}")
        base = slug = slugify(folder["name"])[:60].strip("-") or f"folder-{i + 1}"
        n = 2
        while slug in slugs:
            slug, n = f"{base}-{n}", n + 1
        slugs.add(slug)
        folders.append({**folder, "slug": slug})
    return style, folders


def _read_folder(item, above, color, position):
    if not isinstance(item, dict):
        raise Problem(f"{position} must be written as [[folder]].")
    name = _clean(item.get("name"))
    if not name:
        raise Problem(f"{position} has no name.")
    path = [*above, name]
    label = " / ".join(path)
    unknown = set(item) - SETTINGS
    if unknown:
        raise Problem(f'Folder "{label}" has an unknown setting: {", ".join(sorted(unknown))}.')
    color = item.get("color", color)
    if not isinstance(color, str) or color not in draw.COLORS:
        raise Problem(f'Folder "{label}": color "{color}" does not exist. Use one of: {", ".join(draw.COLORS)}.')
    rules = {}
    for key in RULES:
        value = item.get(key, [])
        if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
            raise Problem(f'Folder "{label}": {key} must be a list, like {key} = ["one", "two"].')
        rules[key] = [v.lower() for v in value]
    inside = item.get("folder", [])
    if not isinstance(inside, list):
        raise Problem(f'Folder "{label}": write folders inside it as [[folder.folder]].')
    if inside and len(path) >= DEPTH:
        raise Problem(f'Folder "{label}" is {DEPTH} levels deep: it cannot have folders inside.')
    if not inside and not any(rules.values()):
        raise Problem(f'Folder "{label}" is empty: give it repos, topics, languages or about.')
    children = [_read_folder(sub, path, color, f'Folder number {i + 1} inside "{label}"')
                for i, sub in enumerate(inside)]
    return {"name": name, "color": color, **rules, "folders": children}


def _clean(name):
    """A name without characters that cannot go in a picture; spaces of any kind become one space."""
    if not isinstance(name, str):
        return ""
    kept = (c for c in name if unicodedata.category(c) not in ("Cc", "Cs", "Zl", "Zp") and c not in "\ufffe\uffff"
            or c.isspace())
    return " ".join("".join(kept).split())


def slugify(text):
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-")


def fetch_repos(user, token=None, opener=urllib.request.urlopen):
    """Public repositories only: this address never lists private ones."""
    repos, page = [], 1
    while True:
        url = f"https://api.github.com/users/{quote(user)}/repos?type=owner&per_page=100&page={page}"
        headers = {"Accept": "application/vnd.github+json", "User-Agent": "github-profile-folders"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        try:
            with opener(urllib.request.Request(url, headers=headers), timeout=30) as answer:
                batch = json.load(answer)
        except urllib.error.HTTPError as error:
            if error.code == 404:
                raise Problem(f'GitHub user "{user}" not found.') from None
            raise Problem(f"GitHub answered {error.code}. Nothing was changed; try again later.") from None
        except (OSError, http.client.HTTPException, ValueError) as error:
            raise Problem(f"Could not read from GitHub ({error}). Nothing was changed.") from None
        if not isinstance(batch, list):
            raise Problem("GitHub sent an answer I do not understand. Nothing was changed.")
        repos += [{"name": r["name"], "url": r["html_url"], "description": r.get("description") or "",
                   "language": r.get("language"), "stars": r.get("stargazers_count", 0),
                   "topics": r.get("topics") or [], "fork": bool(r.get("fork")),
                   "archived": bool(r.get("archived"))} for r in batch if not r.get("private")]
        if len(batch) < 100:
            return repos
        page += 1


def sort_into(folders, repos, quiet=()):
    """Fills the folders. Inside one top folder a repository shows once: in the deepest folder that
    takes it, and in the first one when two side by side do. Forks and the quiet ones (the profile
    repository itself) count only when named exactly."""
    warnings = []
    quiet = {name.lower() for name in quiet}
    known = {r["name"].lower() for r in repos}

    def fill(folder, path, taken=frozenset()):
        label = " / ".join(path)
        children, deeper = [], {}
        for sub in folder["folders"]:
            child = fill(sub, [*path, sub["name"]], taken | deeper.keys())
            if child:
                children.append(child)
                deeper.update((r["name"], r) for r in child["all"])
        matched = []
        for repo in repos:
            if repo["name"] in taken:   # a folder beside this one, earlier in the file, has it
                continue
            name = repo["name"].lower()
            said = set(suggest.words(repo["description"]))
            exact = name in folder["repos"]
            ruled = (any(fnmatchcase(name, pattern) for pattern in folder["repos"])
                     or set(folder["topics"]) & {t.lower() for t in repo["topics"]}
                     or (repo["language"] and repo["language"].lower() in folder["languages"])
                     or any(wanted and wanted <= said for wanted in map(set, map(suggest.words, folder["about"]))))
            if exact or (ruled and not repo["fork"] and name not in quiet):
                matched.append(repo)
        for wanted in folder["repos"]:
            if not re.search(r"[*?\[]", wanted) and wanted not in known:
                warnings.append(f'"{wanted}" in folder "{label}" is not one of your public repositories.')
        order = {name: i for i, name in enumerate(folder["repos"])}

        def by(repo):
            return order.get(repo["name"].lower(), len(order)), -repo["stars"], repo["name"].lower()

        direct = sorted((r for r in matched if r["name"] not in deeper), key=by)
        everything = sorted({**deeper, **{r["name"]: r for r in direct}}.values(), key=by)
        if not everything:
            warnings.append(f'Folder "{label}" has no repositories, so it is not shown.')
            return None
        return {"name": folder["name"], "color": folder["color"], "slug": folder.get("slug"),
                "direct": direct, "all": everything, "folders": children}

    filled = [node for node in (fill(folder, [folder["name"]]) for folder in folders) if node]
    return filled, warnings


def _plain(text):
    return re.sub(r"([\\`*_\[\]|~#$@])", r"\\\1", escape(" ".join(text.split()), quote=False))


def _table(repos):
    lines = ["| Repository | About | Language | Stars |", "|---|---|---|---:|"]
    lines += [f"| [{_plain(r['name'])}]({r['url']}) | {_plain(r['description'])} | {_plain(r['language'] or '')} "
              f"| {r['stars']} |" for r in repos]
    return lines


def folder_page(user, node):
    lines = [MADE, f"# {_plain(node['name'])}", "", f"[← {user}](https://github.com/{user})", ""]

    def section(node, level):
        if node["direct"]:
            lines.extend([*_table(node["direct"]), ""])
        for sub in node["folders"]:
            lines.extend([f"{'#' * level} {_plain(sub['name'])}", ""])
            section(sub, level + 1)

    section(node, 2)
    return "\n".join(lines).rstrip("\n") + "\n"


def folders_json(user, filled):
    """What the browser extension reads."""
    def tree(node):
        return {"name": node["name"], "color": node["color"],
                "repos": [{"name": r["name"], "description": " ".join(r["description"].split()),
                           "language": r["language"] or "", "stars": r["stars"]} for r in node["direct"]],
                "folders": [tree(sub) for sub in node["folders"]]}
    data = {"version": 1, "user": user, "folders": [tree(node) for node in filled]}
    return json.dumps(data, ensure_ascii=False, indent=1) + "\n"


def readme_block(user, repo, style, filled):
    # HEAD is the default branch, whatever it is called.
    raw = f"https://raw.githubusercontent.com/{user}/{repo}/HEAD/{OUT}"
    page = f"https://github.com/{user}/{repo}/blob/HEAD/{OUT}"
    lines = [START, "<p>"]
    for node in filled:
        slug, alt = node["slug"], escape(f"{node['name']}: {draw.count(len(node['all']))}")
        lines.append(f'<a href="{page}/{slug}.md"><picture><source media="(prefers-color-scheme: dark)" '
                     f'srcset="{raw}/{slug}-dark.svg"><img src="{raw}/{slug}-light.svg" '
                     f'width="{draw.WIDTHS[style]}" alt="{alt}"></picture></a>')
    return "\n".join([*lines, "</p>", END])


def put_block(text, block):
    line = "\r\n" if "\r\n" in text else "\n"   # keep the file's own line endings
    block = block.replace("\n", line)
    starts, ends = text.count(START), text.count(END)
    if starts == ends == 0:
        return text.rstrip("\r\n") + (line * 2 if text.strip() else "") + block + line
    if starts != 1 or ends != 1 or text.index(START) > text.index(END):
        raise Problem(f"README.md must contain {START} and {END} once each, in this order.")
    return text[:text.index(START)] + block + text[text.index(END) + len(END):]


def build(root, user, repo, repos, config="folders.toml"):
    style, folders = load_config(root / config)
    filled, warnings = sort_into(folders, repos, quiet={user, repo, ".github"})
    if not filled:
        raise Problem("No folder has any repository. Nothing was changed. " + " ".join(warnings))
    readme = next((p for p in sorted(root.iterdir()) if p.is_file() and p.name.lower() == "readme.md"),
                  root / "README.md")
    try:
        old = readme.read_bytes().decode("utf-8") if readme.exists() else ""
    except UnicodeDecodeError:
        raise Problem("README.md is not saved as UTF-8. Nothing was changed.") from None
    new = put_block(old, readme_block(user, repo, style, filled))
    files = {"folders.json": folders_json(user, filled)}
    for node in filled:
        for theme in ("light", "dark"):
            files[f"{node['slug']}-{theme}.svg"] = draw.folder(
                style, node["name"], node["color"], node["all"], theme == "dark")
        files[f"{node['slug']}.md"] = folder_page(user, node)
    out = root / OUT
    out.mkdir(exist_ok=True)
    # Folders you removed: delete only pages this program wrote, with their two pictures.
    for page in out.glob("*.md"):
        if page.name not in files and page.read_text(encoding="utf-8", errors="replace").startswith(MADE):
            for name in (page.name, f"{page.stem}-light.svg", f"{page.stem}-dark.svg"):
                if name not in files:
                    (out / name).unlink(missing_ok=True)
    for name, content in files.items():
        (out / name).write_bytes(content.encode("utf-8"))
    if new != old:
        readme.write_bytes(new.encode("utf-8"))
    return filled, warnings


def main(argv=None):
    parser = argparse.ArgumentParser(description="Folders for your repositories on your GitHub profile.")
    parser.add_argument("--user", default=os.environ.get("GITHUB_REPOSITORY_OWNER"))
    parser.add_argument("--repo", help="profile repository (default: same name as the user)")
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--config", default="folders.toml")
    parser.add_argument("--suggest", action="store_true",
                        help="only print the folders it would propose for this user")
    args = parser.parse_args(argv)
    on_github = bool(os.environ.get("GITHUB_ACTIONS"))
    for stream in (sys.stdout, sys.stderr):   # a console that cannot show a name must not stop the run
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")

    def say(kind, text):
        marks = ({"error": "::error::", "note": "::warning::", "news": "::notice::"} if on_github
                 else {"error": "Error: ", "note": "Note: ", "news": ""})
        print(marks[kind] + text, file=sys.stderr if kind == "error" else sys.stdout)

    try:
        if not args.user:
            raise Problem("Say whose profile it is with --user.")
        repo = args.repo or os.environ.get("GITHUB_REPOSITORY", "").partition("/")[2] or args.user
        token = os.environ.get("GITHUB_TOKEN")
        path = args.root / args.config
        if args.suggest or not path.exists():
            repos = fetch_repos(args.user, token)
            proposal = suggest.propose(repos, skip=[args.user, repo])
            if proposal is None:
                raise Problem(f'"{args.user}" has no public repositories of their own to put in folders.')
            if args.suggest:
                print(proposal, end="")
                return 0
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(proposal, encoding="utf-8")
            say("news", f"There was no {args.config}, so I wrote one from your repositories. "
                        "Edit it to change the folders.")
        else:
            load_config(path)   # a mistake in the file is reported before asking GitHub anything
            repos = fetch_repos(args.user, token)
        filled, warnings = build(args.root, args.user, repo, repos, args.config)
    except Problem as problem:
        say("error", str(problem))
        return 1
    for warning in warnings:
        say("note", warning)
    for node in filled:
        print(f"{node['name']}: {len(node['all'])}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
