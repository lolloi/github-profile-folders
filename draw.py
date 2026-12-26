"""Draws one folder as an SVG. No dependencies, no external files: GitHub blocks both."""
from html import escape

COLORS = {
    "blue": ("#7cc4ff", "#2f81f7", "#1b5fc4"),
    "orange": ("#ffc46b", "#f0883e", "#c25e17"),
    "purple": ("#d2a8ff", "#a371f7", "#7442cf"),
    "green": ("#7ee2a0", "#3fb950", "#23823a"),
    "red": ("#ffa198", "#f85149", "#b62324"),
    "pink": ("#ffb3dc", "#db61a2", "#a03a72"),
    "yellow": ("#f7dc7a", "#c99a16", "#8f6b06"),
    "gray": ("#b1bac4", "#768390", "#545d68"),
}
STYLES = ("folders", "cards", "pixel")
WIDTHS = {"folders": 190, "cards": 390, "pixel": 190}

LANGUAGES = {
    "Python": "#3572A5", "JavaScript": "#f1e05a", "TypeScript": "#3178c6", "Swift": "#F05138",
    "Go": "#00ADD8", "Rust": "#dea584", "Java": "#b07219", "Kotlin": "#A97BFF", "C": "#555555",
    "C++": "#f34b7d", "C#": "#178600", "Ruby": "#701516", "PHP": "#4F5D95", "HTML": "#e34c26",
    "CSS": "#663399", "Shell": "#89e051", "Dart": "#00B4AB", "Vue": "#41b883", "TeX": "#3D6117",
    "Jupyter Notebook": "#DA5B0B", "R": "#198CE7", "Lua": "#000080", "Scala": "#c22d40",
}
SANS = 'font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Helvetica,Arial,sans-serif"'
MONO = 'font-family="ui-monospace,Menlo,Consolas,monospace"'


def _width(char, mono=False):
    if ord(char) > 0x2E80:
        return 1.05
    if mono:
        return 0.61
    if char in "ilI.,:;'|!jtfr-() ":
        return 0.36
    if char in "mwMW@%":
        return 0.92
    return 0.68 if char.isupper() else 0.6


def fit(text, size, room, mono=False):
    """Shorten text to the room it has. SVG text never wraps."""
    if sum(_width(char, mono) for char in text) * size <= room:
        return text
    out, used = "", (0.61 if mono else 0.8) * size
    for char in text:
        used += _width(char, mono) * size
        if used > room:
            break
        out += char
    return out.rstrip(" -_.") + "…"


def _dot(repo):
    return LANGUAGES.get(repo["language"], "#8c959f")


def count(n):
    return f"{n} repositor{'y' if n == 1 else 'ies'}"


def stars(n):
    for least, size, unit in ((999_950, 1_000_000, "M"), (1000, 1000, "k")):
        if n >= least:
            return f"{n / size:.1f}".removesuffix(".0") + unit
    return str(n)


def _svg(box, label, body, extra=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}" role="img"{extra}>'
            f"<title>{escape(label)}</title>{body}</svg>\n")


def _folders(name, colors, repos, dark):
    light, mid, deep = colors
    s = (f'<defs><linearGradient id="g" x1="0" y1="0" x2="0" y2="1"><stop stop-color="{light}"/>'
         f'<stop offset="1" stop-color="{mid}"/></linearGradient></defs>'
         f'<path d="M14 48q0-12 12-12h52q7 0 11 6l7 10h98q12 0 12 12v98q0 12-12 12H26q-12 0-12-12z" fill="{deep}"/>')
    sheets = [(46, -10, -2), (50, 17, 1.5), (38, 44, -1)][3 - min(3, len(repos)):]
    for (x, y, turn), repo in zip(sheets, reversed(repos[:3])):
        s += (f'<g transform="rotate({turn} 110 80)"><rect x="{x}" y="{y}" width="136" height="96" rx="6" '
              f'fill="#fff" stroke="#d0d7de"/><circle cx="{x + 12}" cy="{y + 12}" r="4" fill="{_dot(repo)}"/>'
              f'<text x="{x + 21}" y="{y + 17}" {SANS} font-size="12.5" font-weight="600" fill="#1f2328">'
              f'{escape(fit(repo["name"], 12.5, 108))}</text></g>')
    s += ('<path d="M8 86q-1-12 11-12h182q12 0 11 12l-8 80q-1 12-13 12H29q-12 0-13-12z" fill="url(#g)"/>'
          '<path d="M19 75.5h182" stroke="#fff" stroke-opacity=".5" stroke-width="1.5"/>'
          f'<text x="30" y="142" {SANS} font-size="21" font-weight="700" fill="#fff">{escape(fit(name, 21, 164))}</text>'
          f'<text x="30" y="161" {SANS} font-size="12.5" font-weight="500" fill="#fff">{count(len(repos))}</text>')
    return _svg("0 -22 220 206", f"{name}: {count(len(repos))}", s)


def _cards(name, colors, repos, dark):
    back, line, text, soft = (("#161b22", "#30363d", "#e6edf3", "#9198a1") if dark
                              else ("#ffffff", "#d1d9e0", "#1f2328", "#59636e"))
    s = (f'<path d="M1 13q0-12 12-12h112q8 0 12 7l9 15h241q12 0 12 12v128q0 12-12 12H13q-12 0-12-12z" '
         f'fill="{back}" stroke="{line}"/><path d="M1 40V13q0-12 12-12h112q8 0 12 7l9 15h241q12 0 12 12v5z" '
         f'fill="{colors[1]}"/><text x="16" y="27" {SANS} font-size="16" font-weight="700" fill="#fff">'
         f'{escape(fit(name, 16, 112))}</text>')
    for i, repo in enumerate(repos[:3]):
        y = 68 + i * 29
        s += (f'<circle cx="22" cy="{y - 5}" r="5.5" fill="{_dot(repo)}"/>'
              f'<text x="38" y="{y}" {SANS} font-size="15" font-weight="600" fill="{text}">'
              f'{escape(fit(repo["name"], 15, 172))}</text>'
              f'<text x="318" y="{y}" {SANS} font-size="13" fill="{soft}" text-anchor="end">'
              f'{escape(fit(repo["language"] or "", 13, 100))}</text>'
              f'<text x="382" y="{y}" {SANS} font-size="13" fill="{soft}" text-anchor="end">★ {stars(repo["stars"])}</text>')
    more = f"+ {len(repos) - 3} more" if len(repos) > 3 else count(len(repos))
    s += f'<text x="16" y="160" {SANS} font-size="13" fill="{soft}">{more}</text>'
    return _svg("0 0 400 176", f"{name}: {count(len(repos))}", s)


PIXELS = ("..OOOOOO.......", "..OaaaaaO......", ".OOOOOOOOOOOOO.", ".OwwwwwwwwwwwO.", ".OwggggwwwwwwO.",
          "OOOOOOOOOOOOOOO", "OaaaaaaaaaaaaaO", "OabbbbbbbbbbbcO", "OabbbbbbbbbbbcO", "OabbbbbbbbbbbcO",
          "OabbbbbbbbbbbcO", "OabbbbbbbbbbbcO", "OcccccccccccccO", "OOOOOOOOOOOOOOO")


def _pixel(name, colors, repos, dark):
    ink = {"O": "#8b949e" if dark else "#0b0e14", "a": colors[0], "b": colors[1], "c": colors[2],
           "w": "#ffffff", "g": "#8c959f"}
    text, soft = ("#e6edf3", "#9198a1") if dark else ("#1f2328", "#59636e")
    s = ""
    for y, row in enumerate(PIXELS):
        x = 0
        while x < len(row):
            end = x
            while end < len(row) and row[end] == row[x]:
                end += 1
            if row[x] != ".":
                s += f'<rect x="{42 + x * 9}" y="{8 + y * 9}" width="{(end - x) * 9}" height="9" fill="{ink[row[x]]}"/>'
            x = end
    s += (f'<text x="110" y="160" {MONO} font-size="17" font-weight="700" fill="{text}" text-anchor="middle">'
          f'{escape(fit(name, 17, 205, mono=True))}</text><text x="110" y="179" {MONO} font-size="12.5" fill="{soft}" '
          f'text-anchor="middle">{count(len(repos))}</text>')
    return _svg("0 0 220 190", f"{name}: {count(len(repos))}", s, ' shape-rendering="crispEdges"')


def folder(style, name, color, repos, dark):
    return {"folders": _folders, "cards": _cards, "pixel": _pixel}[style](name, COLORS[color], repos, dark)
