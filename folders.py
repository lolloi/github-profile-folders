#!/usr/bin/env python3
"""Puts your repositories into folders on your GitHub profile README.

Reads folders.toml, asks GitHub for your public repositories, then writes the folder pictures,
one page per folder and a block in README.md. Standard library only (Python 3.11+).
"""
import argparse
import json
import os
import re
import sys
import tomllib
import unicodedata
import urllib.error
import urllib.request
from fnmatch import fnmatchcase
from html import escape
from pathlib import Path
from urllib.parse import quote

import draw

START, END = "<!-- profile-folders:start -->", "<!-- profile-folders:end -->"
OUT = "profile-folders"
MADE = "<!-- made by github-profile-folders -->"


class Problem(Exception):
    """Something the user can fix; shown without a traceback."""


def load_config(path):
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise Problem(f"{path.name} not found. Copy the example from the README.") from None
    except (tomllib.TOMLDecodeError, UnicodeDecodeError) as error:
        raise Problem(f"{path.name} is not valid TOML: {error}") from None
    style = data.get("style", "folders")
    if style not in draw.STYLES:
        raise Problem(f'style "{style}" does not exist. Use one of: {", ".join(draw.STYLES)}.')
    folders = data.get("folder")
    if not isinstance(folders, list) or not folders:
        raise Problem(f"{path.name} has no [[folder]].")
    palette, slugs, result = list(draw.COLORS), set(), []
    for i, item in enumerate(folders):
        name = item.get("name")
        if not isinstance(name, str) or not name.strip():
            raise Problem(f"Folder number {i + 1} has no name.")
        unknown = set(item) - {"name", "color", "repos", "topics", "languages"}
        if unknown:
            raise Problem(f'Folder "{name}" has an unknown setting: {", ".join(sorted(unknown))}.')
        color = item.get("color", palette[i % len(palette)])
        if color not in draw.COLORS:
            raise Problem(f'Folder "{name}": color "{color}" does not exist. Use one of: {", ".join(palette)}.')
        rules = {}
        for key in ("repos", "topics", "languages"):
            value = item.get(key, [])
            if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
                raise Problem(f'Folder "{name}": {key} must be a list, like {key} = ["one", "two"].')
            rules[key] = [v.lower() for v in value]
        if not any(rules.values()):
            raise Problem(f'Folder "{name}" is empty: give it repos, topics or languages.')
        base = slug = slugify(name) or f"folder-{i + 1}"
        n = 2
        while slug in slugs:
            slug, n = f"{base}-{n}", n + 1
        slugs.add(slug)
        result.append({"name": name.strip(), "slug": slug, "color": color, **rules})
    return style, result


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
        except (urllib.error.URLError, TimeoutError) as error:
            raise Problem(f"Could not reach GitHub ({error}). Nothing was changed.") from None
        repos += [{"name": r["name"], "url": r["html_url"], "description": r["description"] or "",
                   "language": r["language"], "stars": r["stargazers_count"], "topics": r.get("topics", []),
                   "fork": r["fork"]} for r in batch if not r.get("private")]
        if len(batch) < 100:
            return repos
        page += 1


def sort_into(folders, repos):
    """A repository can be in several folders. Forks count only when named exactly."""
    warnings, filled = [], []
    names = {r["name"].lower() for r in repos}
    for folder in folders:
        inside = []
        for repo in repos:
            name = repo["name"].lower()
            exact = name in folder["repos"]
            ruled = (any(fnmatchcase(name, p) for p in folder["repos"])
                     or set(folder["topics"]) & {t.lower() for t in repo["topics"]}
                     or (repo["language"] or "").lower() in folder["languages"])
            if exact or (ruled and not repo["fork"]):
                inside.append(repo)
        for wanted in folder["repos"]:
            if not re.search(r"[*?\[]", wanted) and wanted not in names:
                warnings.append(f'"{wanted}" in folder "{folder["name"]}" is not one of your public repositories.')
        order = {n: i for i, n in enumerate(folder["repos"])}
        inside.sort(key=lambda r: (order.get(r["name"].lower(), len(order)), -r["stars"], r["name"].lower()))
        if inside:
            filled.append((folder, inside))
        else:
            warnings.append(f'Folder "{folder["name"]}" has no repositories, so it is not shown.')
    return filled, warnings


def _plain(text):
    return re.sub(r"([\\`*_\[\]|~#])", r"\\\1", escape(" ".join(text.split()), quote=False))


def folder_page(user, folder, repos):
    lines = [MADE, f"# {_plain(folder['name'])}", "", f"[← {user}](https://github.com/{user})", "",
             "| Repository | About | Language | Stars |", "|---|---|---|---:|"]
    lines += [f"| [{_plain(r['name'])}]({r['url']}) | {_plain(r['description'])} | {_plain(r['language'] or '')} "
              f"| {r['stars']} |" for r in repos]
    return "\n".join(lines) + "\n"


def readme_block(user, repo, branch, style, filled):
    ref = quote(branch)
    raw = f"https://raw.githubusercontent.com/{user}/{repo}/{ref}/{OUT}"
    page = f"https://github.com/{user}/{repo}/blob/{ref}/{OUT}"
    lines = [START, "<p>"]
    for folder, repos in filled:
        slug, alt = folder["slug"], escape(f"{folder['name']}: {len(repos)} repositories")
        lines.append(f'<a href="{page}/{slug}.md"><picture><source media="(prefers-color-scheme: dark)" '
                     f'srcset="{raw}/{slug}-dark.svg"><img src="{raw}/{slug}-light.svg" '
                     f'width="{draw.WIDTHS[style]}" alt="{alt}"></picture></a>')
    return "\n".join([*lines, "</p>", END])


def put_block(text, block):
    starts, ends = text.count(START), text.count(END)
    if starts == ends == 0:
        return text.rstrip("\n") + ("\n\n" if text.strip() else "") + block + "\n"
    if starts != 1 or ends != 1 or text.index(START) > text.index(END):
        raise Problem(f"README.md must contain {START} and {END} once each, in this order.")
    return text[:text.index(START)] + block + text[text.index(END) + len(END):]


def build(root, user, repo, branch, repos, config="folders.toml"):
    style, folders = load_config(root / config)
    filled, warnings = sort_into(folders, repos)
    if not filled:
        raise Problem("No folder has any repository. Nothing was changed. " + " ".join(warnings))
    readme = root / "README.md"
    old = readme.read_bytes().decode("utf-8") if readme.exists() else ""
    new = put_block(old, readme_block(user, repo, branch, style, filled))
    files = {}
    for folder, inside in filled:
        for theme in ("light", "dark"):
            files[f"{folder['slug']}-{theme}.svg"] = draw.folder(
                style, folder["name"], folder["color"], inside, theme == "dark")
        files[f"{folder['slug']}.md"] = folder_page(user, folder, inside)
    out = root / OUT
    out.mkdir(exist_ok=True)
    # Folders you removed: delete only pages this program wrote, with their two pictures.
    for page in out.glob("*.md"):
        if page.name not in files and page.read_text(encoding="utf-8").startswith(MADE):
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
    parser.add_argument("--branch", default=os.environ.get("GITHUB_REF_NAME") or "main")
    parser.add_argument("--root", type=Path, default=Path("."))
    parser.add_argument("--config", default="folders.toml")
    args = parser.parse_args(argv)
    note = "::warning::" if os.environ.get("GITHUB_ACTIONS") else "Note: "
    try:
        if not args.user:
            raise Problem("Say whose profile it is with --user.")
        repo = args.repo or os.environ.get("GITHUB_REPOSITORY", "").partition("/")[2] or args.user
        load_config(args.root / args.config)
        repos = fetch_repos(args.user, os.environ.get("GITHUB_TOKEN"))
        filled, warnings = build(args.root, args.user, repo, args.branch, repos, args.config)
    except Problem as problem:
        print(("::error::" if os.environ.get("GITHUB_ACTIONS") else "Error: ") + str(problem), file=sys.stderr)
        return 1
    for warning in warnings:
        print(note + warning)
    for folder, inside in filled:
        print(f"{folder['name']}: {len(inside)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
