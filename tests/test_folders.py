import io
import json
import sys
import tempfile
import unittest
import urllib.error
import xml.etree.ElementTree as ET
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import draw  # noqa: E402
import folders as f  # noqa: E402


def repo(name, language="Python", stars=0, topics=(), fork=False, description=""):
    return {"name": name, "url": f"https://github.com/me/{name}", "description": description,
            "language": language, "stars": stars, "topics": list(topics), "fork": fork}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def config(self, text):
        (self.root / "folders.toml").write_text(text, encoding="utf-8")

    def build(self, repos):
        return f.build(self.root, "me", "me", "main", repos)

    def readme(self):
        return (self.root / "README.md").read_text(encoding="utf-8")


class Sorting(Base):
    def names(self, rule, repos):
        self.config(f'[[folder]]\nname = "A"\n{rule}\n')
        filled, warnings = f.sort_into(f.load_config(self.root / "folders.toml")[1], repos)
        return [r["name"] for _, inside in filled for r in inside], warnings

    def test_exact_names_keep_your_order_whatever_the_case(self):
        got, _ = self.names('repos = ["b", "A"]', [repo("a", stars=9), repo("B")])
        self.assertEqual(got, ["B", "a"])

    def test_pattern_topic_and_language(self):
        repos = [repo("menu-x"), repo("t", topics=["School"]), repo("r", "Rust"), repo("no")]
        got, _ = self.names('repos = ["menu-*"]\ntopics = ["school"]\nlanguages = ["rust"]', repos)
        self.assertEqual(sorted(got), ["menu-x", "r", "t"])

    def test_forks_only_when_named(self):
        repos = [repo("mine"), repo("fork-a", fork=True), repo("fork-b", fork=True)]
        got, _ = self.names('repos = ["fork-a"]\nlanguages = ["Python"]', repos)
        self.assertEqual(sorted(got), ["fork-a", "mine"])

    def test_unknown_name_is_reported(self):
        _, warnings = self.names('repos = ["a", "secret"]', [repo("a")])
        self.assertEqual(len(warnings), 1)
        self.assertIn("secret", warnings[0])


class Config(Base):
    def test_mistakes_are_explained(self):
        for text, word in [("x = [", "TOML"), ("", "no [[folder]]"), ('folder = "x"', "no [[folder]]"),
                           ('style="neon"\n[[folder]]\nname="A"\nrepos=["a"]', "neon"),
                           ('[[folder]]\nrepos=["a"]', "no name"), ('[[folder]]\nname="A"', "empty"),
                           ('[[folder]]\nname="A"\nrepos="a"', "list"),
                           ('[[folder]]\nname="A"\ncolour="blue"\nrepos=["a"]', "colour"),
                           ('[[folder]]\nname="A"\ncolor="mud"\nrepos=["a"]', "mud")]:
            self.config(text)
            with self.subTest(text), self.assertRaises(f.Problem) as caught:
                f.load_config(self.root / "folders.toml")
            self.assertIn(word, str(caught.exception))

    def test_file_names_never_clash_or_escape(self):
        self.config("".join(f'[[folder]]\nname="{n}"\nrepos=["a"]\n' for n in ("A b", "a-b", "../x", "日本", "Però")))
        slugs = [x["slug"] for x in f.load_config(self.root / "folders.toml")[1]]
        self.assertEqual(slugs, ["a-b", "a-b-2", "x", "folder-4", "pero"])


class Readme(Base):
    CONFIG = '[[folder]]\nname="A"\nrepos=["a"]\n[[folder]]\nname="B"\nrepos=["b"]\n'

    def test_rest_of_readme_is_untouched_and_second_run_changes_nothing(self):
        self.config(self.CONFIG)
        before, after = "# Hi\r\n\r\n", "\r\n\r\nBye\r\n"
        (self.root / "README.md").write_bytes((before + f.START + "old" + f.END + after).encode())
        self.build([repo("a"), repo("b")])
        first = (self.root / "README.md").read_bytes()
        self.assertTrue(first.startswith(before.encode()) and first.endswith(after.encode()))
        self.build([repo("a"), repo("b")])
        self.assertEqual(first, (self.root / "README.md").read_bytes())

    def test_without_markers_the_block_goes_at_the_end(self):
        self.config(self.CONFIG)
        (self.root / "README.md").write_text("# Hi\n", encoding="utf-8")
        self.build([repo("a")])
        self.assertTrue(self.readme().startswith("# Hi\n\n" + f.START))

    def test_broken_markers_change_nothing(self):
        self.config(self.CONFIG)
        for text in (f.START, f.END + f.START, f.START * 2 + f.END):
            (self.root / "README.md").write_text(text, encoding="utf-8")
            with self.subTest(text), self.assertRaises(f.Problem):
                self.build([repo("a")])
            self.assertEqual(self.readme(), text)
            self.assertFalse((self.root / f.OUT).exists())

    def test_nothing_matches_changes_nothing(self):
        self.config(self.CONFIG)
        with self.assertRaises(f.Problem):
            self.build([])
        self.assertFalse((self.root / "README.md").exists())

    def test_removed_folder_goes_away_but_your_files_stay(self):
        self.config(self.CONFIG)
        self.build([repo("a"), repo("b")])
        out = self.root / f.OUT
        (out / "mine.md").write_text("my notes", encoding="utf-8")
        (out / "photo.svg").write_text("x", encoding="utf-8")
        self.config('[[folder]]\nname="A"\nrepos=["a"]\n')
        self.build([repo("a"), repo("b")])
        self.assertEqual(sorted(p.name for p in out.iterdir()),
                         ["a-dark.svg", "a-light.svg", "a.md", "mine.md", "photo.svg"])

    def test_description_cannot_break_the_page(self):
        page = f.folder_page("me", {"name": "A"}, [repo("a", description="x | <img src=y>\n[z](http://e)")])
        row = page.splitlines()[-1]
        self.assertIn(r"x \| &lt;img src=y&gt; \[z\](http://e)", row)


class Drawing(unittest.TestCase):
    def test_every_style_is_valid_svg(self):
        for style in draw.STYLES:
            for n in (1, 2, 3, 12):
                for dark in (True, False):
                    repos = [repo(f"a<&\"{i}" + "w" * 60, stars=12345) for i in range(n)]
                    svg = draw.folder(style, 'R&D <"x">' * 5, "blue", repos, dark)
                    with self.subTest(style=style, n=n, dark=dark):
                        ET.fromstring(svg)
                        self.assertNotIn("http", svg.replace("http://www.w3.org/2000/svg", ""))

    def test_text_and_numbers(self):
        self.assertEqual(draw.fit("short", 12, 100), "short")
        self.assertTrue(draw.fit("w" * 50, 12, 100).endswith("…"))
        self.assertEqual([draw.stars(n) for n in (7, 999, 1000, 12345)], ["7", "999", "1k", "12.3k"])


class Fetching(unittest.TestCase):
    @staticmethod
    def raw(i, private=False):
        return {"name": f"r{i}", "html_url": "u", "description": None, "language": None,
                "stargazers_count": 0, "fork": False, "private": private}

    def test_pages_and_private_repositories(self):
        pages = [[self.raw(i) for i in range(100)], [self.raw(100), self.raw(101, private=True)]]
        got = f.fetch_repos("me", opener=lambda *a, **k: io.BytesIO(json.dumps(pages.pop(0)).encode()))
        self.assertEqual(len(got), 101)

    def test_errors_are_explained(self):
        def fail(code):
            def opener(*a, **k):
                raise urllib.error.HTTPError("u", code, "x", {}, None)
            return opener
        for code, word in ((404, "not found"), (403, "403")):
            with self.assertRaises(f.Problem) as caught:
                f.fetch_repos("me", opener=fail(code))
            self.assertIn(word, str(caught.exception))


if __name__ == "__main__":
    unittest.main()
