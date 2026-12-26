"""Draws the README pictures. The repositories are made up."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import draw  # noqa: E402

DEMO = [
    ("School", "blue", [("physics-lab", "Python", 12), ("latin-flashcards", "Swift", 8), ("math-notes", "TeX", 3)], 6),
    ("Apps", "orange", [("tiny-timer", "Swift", 41), ("menu-weather", "Swift", 27), ("recipe-box", "TypeScript", 9)], 5),
    ("AI", "purple", [("local-chat", "Python", 64), ("voice-notes", "Python", 18), ("photo-tagger", "Rust", 5)], 4),
    ("Experiments", "green", [("pixel-garden", "JavaScript", 15), ("ascii-clock", "Go", 7), ("mini-lang", "Rust", 2)], 9),
]
for style in draw.STYLES:
    for name, color, repos, total in DEMO:
        items = [{"name": n, "language": lang, "stars": s} for n, lang, s in repos]
        items += [{"name": "more", "language": None, "stars": 0}] * (total - len(items))
        for theme in ("light", "dark"):
            path = ROOT / "docs" / f"{style}-{name.lower()}-{theme}.svg"
            path.write_text(draw.folder(style, name, color, items, theme == "dark"), encoding="utf-8")
