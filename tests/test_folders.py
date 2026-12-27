import contextlib
import io
import json
import sys
import tempfile
import tomllib
import unittest
import urllib.error
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import draw  # noqa: E402
import folders as f  # noqa: E402
import suggest  # noqa: E402


def repo(name, language="Python", stars=0, topics=(), fork=False, description="", archived=False):
    return {"name": name, "url": f"https://github.com/me/{name}", "description": description,
            "language": language, "stars": stars, "topics": list(topics), "fork": fork, "archived": archived}


class Base(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def config(self, text):
        (self.root / "folders.toml").write_text(text, encoding="utf-8")

    def build(self, repos):
        return f.build(self.root, "me", "me", repos)

    def fill(self, repos):
        return f.sort_into(f.load_config(self.root / "folders.toml")[1], repos)

    def readme(self):
        return (self.root / "README.md").read_text(encoding="utf-8")

    def out(self, name):
        return (self.root / f.OUT / name).read_text(encoding="utf-8")


class Sorting(Base):
    def names(self, rule, repos):
        self.config(f'[[folder]]\nname = "A"\n{rule}\n')
        filled, warnings = self.fill(repos)
        return [r["name"] for node in filled for r in node["all"]], warnings

    def test_exact_names_keep_your_order_whatever_the_case(self):
        got, _ = self.names('repos = ["b", "A"]', [repo("a", stars=9), repo("B")])
        self.assertEqual(got, ["B", "a"])

    def test_pattern_topic_and_language(self):
        repos = [repo("menu-x"), repo("t", topics=["School"]), repo("r", "Rust"), repo("no")]
        got, _ = self.names('repos = ["menu-*"]\ntopics = ["school"]\nlanguages = ["rust"]', repos)
        self.assertEqual(sorted(got), ["menu-x", "r", "t"])

    def test_others_follow_by_stars_then_name(self):
        got, _ = self.names('languages = ["python"]', [repo("b", stars=1), repo("a", stars=1), repo("c", stars=5)])
        self.assertEqual(got, ["c", "a", "b"])

    def test_forks_only_when_named(self):
        repos = [repo("mine"), repo("fork-a", fork=True), repo("fork-b", fork=True)]
        got, _ = self.names('repos = ["fork-a"]\nlanguages = ["Python"]', repos)
        self.assertEqual(sorted(got), ["fork-a", "mine"])

    def test_the_profile_repository_only_when_named(self):
        self.config('[[folder]]\nname="A"\nlanguages=["python"]\n[[folder]]\nname="B"\nrepos=["ME", "x*"]\n')
        filled, _ = f.sort_into(f.load_config(self.root / "folders.toml")[1], [repo("Me"), repo("xy")], quiet=["me"])
        self.assertEqual([[r["name"] for r in node["all"]] for node in filled], [["xy"], ["Me", "xy"]])

    def test_about_reads_the_description(self):
        repos = [repo("a", description="A CLI for things"), repo("b", description="Two little games."),
                 repo("c", description="Not a climate game engine"), repo("d", description="see https://cli.example/games")]
        self.config('[[folder]]\nname = "X"\nabout = ["cli", "Game engines"]')
        filled, _ = self.fill(repos)
        self.assertEqual([r["name"] for r in filled[0]["all"]], ["a", "c"])   # whole words; every word of an entry
        self.config('[[folder]]\nname = "X"\nabout = ["game", "!!"]')
        self.assertEqual([r["name"] for r in self.fill(repos)[0][0]["all"]], ["b", "c"])

    def test_no_language_never_matches(self):
        got, _ = self.names('languages = [""]\nrepos = ["x"]', [repo("x"), repo("none", language=None)])
        self.assertEqual(got, ["x"])

    def test_unknown_name_is_reported(self):
        _, warnings = self.names('repos = ["a", "secret"]', [repo("a")])
        self.assertEqual(len(warnings), 1)
        self.assertIn("secret", warnings[0])


class Inside(Base):
    CONFIG = ('[[folder]]\nname="School"\ntopics=["school"]\n'
              '[[folder.folder]]\nname="Physics"\nrepos=["phys-*"]\n'
              '[[folder.folder.folder]]\nname="Lab"\nrepos=["phys-lab"]\n'
              '[[folder.folder]]\nname="Empty"\nrepos=["nothing"]\n'
              '[[folder]]\nname="Only inside"\n[[folder.folder]]\nname="Deep"\nrepos=["phys-lab"]\n')
    REPOS = [repo("phys-lab", topics=["school"], stars=3), repo("phys-notes", stars=9),
             repo("latin", topics=["school"]), repo("other")]

    def test_a_repository_shows_once_in_the_deepest_folder(self):
        self.config(self.CONFIG)
        filled, warnings = self.fill(self.REPOS)
        school, only = filled
        physics, = school["folders"]
        self.assertEqual([r["name"] for r in school["direct"]], ["latin"])
        self.assertEqual([r["name"] for r in physics["direct"]], ["phys-notes"])
        self.assertEqual([r["name"] for r in physics["folders"][0]["direct"]], ["phys-lab"])
        self.assertEqual([r["name"] for r in school["all"]], ["phys-notes", "phys-lab", "latin"])
        self.assertEqual(([], ["phys-lab"]), ([r["name"] for r in only["direct"]], [r["name"] for r in only["all"]]))
        self.assertEqual(sum("Empty" in w for w in warnings), 2)   # unknown name + not shown
        self.assertTrue(any('School / Empty' in w for w in warnings))

    def test_page_picture_and_json(self):
        self.config(self.CONFIG)
        self.build(self.REPOS)
        page = self.out("school.md")
        self.assertLess(page.index("latin"), page.index("## Physics"))
        self.assertLess(page.index("## Physics"), page.index("phys-notes"))
        self.assertLess(page.index("### Lab"), page.index("phys-lab"))
        self.assertNotIn("Empty", page)
        self.assertNotIn("| Repository", self.out("only-inside.md").split("## Deep")[0])
        self.assertIn("School: 3 repositories", self.out("school-light.svg"))
        data = json.loads(self.out("folders.json"))
        self.assertEqual((data["version"], data["user"]), (1, "me"))
        school = data["folders"][0]
        self.assertEqual([r["name"] for r in school["repos"]], ["latin"])
        self.assertEqual(school["folders"][0]["folders"][0],
                         {"name": "Lab", "color": "blue", "folders": [],
                          "repos": [{"name": "phys-lab", "description": "", "language": "Python", "stars": 3}]})

    def test_side_by_side_the_first_folder_takes_it(self):
        self.config('[[folder]]\nname="Top"\nrepos=["a"]\n[[folder.folder]]\nname="S1"\ntopics=["t"]\n'
                    '[[folder.folder.folder]]\nname="Deep"\nrepos=["c"]\n'
                    '[[folder.folder]]\nname="S2"\nrepos=["a", "b", "c"]\n[[folder]]\nname="Other"\nrepos=["a"]\n')
        filled, _ = self.fill([repo("a", topics=["t"]), repo("b"), repo("c")])
        top, other = filled
        s1, s2 = top["folders"]
        self.assertEqual([[r["name"] for r in n["direct"]] for n in (top, s1, s1["folders"][0], s2, other)],
                         [[], ["a"], ["c"], ["b"], ["a"]])
        self.assertEqual(len(top["all"]), 3)

    def test_inside_folders_take_the_color_above_unless_they_have_one(self):
        self.config('[[folder]]\nname="A"\ncolor="red"\n[[folder.folder]]\nname="B"\nrepos=["x"]\n'
                    '[[folder.folder]]\nname="C"\ncolor="green"\nrepos=["x"]\n')
        folders = f.load_config(self.root / "folders.toml")[1]
        self.assertEqual([sub["color"] for sub in folders[0]["folders"]], ["red", "green"])

    def test_too_deep_is_explained(self):
        self.config('[[folder]]\nname="1"\n[[folder.folder]]\nname="2"\n[[folder.folder.folder]]\nname="3"\n'
                    '[[folder.folder.folder.folder]]\nname="4"\n[[folder.folder.folder.folder.folder]]\n'
                    'name="5"\nrepos=["x"]\n')
        with self.assertRaises(f.Problem) as caught:
            f.load_config(self.root / "folders.toml")
        self.assertIn("1 / 2 / 3 / 4", str(caught.exception))


class Config(Base):
    def test_mistakes_are_explained(self):
        for text, word in [("x = [", "TOML"), ("", "no [[folder]]"), ('folder = "x"', "no [[folder]]"),
                           ('folder = ["x"]', "[[folder]]"),
                           ('style="neon"\n[[folder]]\nname="A"\nrepos=["a"]', "neon"),
                           ('[[folder]]\nrepos=["a"]', "no name"), ('[[folder]]\nname=" "\nrepos=["a"]', "no name"),
                           ('[[folder]]\nname="A"', "empty"), ('[[folder]]\nname="A"\nrepos="a"', "list"),
                           ('[[folder]]\nname="A"\nrepos=[1]', "list"),
                           ('[[folder]]\nname="A"\ncolour="blue"\nrepos=["a"]', "colour"),
                           ('[[folder]]\nname="A"\ncolor="mud"\nrepos=["a"]', "mud"),
                           ('[[folder]]\nname="A"\ncolor=["blue"]\nrepos=["a"]', "does not exist"),
                           ('styel="cards"\n[[folder]]\nname="A"\nrepos=["a"]', "styel"),
                           ('[[folder]]\nname="A"\nfolder="B"', "[[folder.folder]]"),
                           ('[[folder]]\nname="A"\n[[folder.folder]]\nname="B"', '"A / B" is empty')]:
            self.config(text)
            with self.subTest(text), self.assertRaises(f.Problem) as caught:
                f.load_config(self.root / "folders.toml")
            self.assertIn(word, str(caught.exception))

    def test_file_names_never_clash_or_escape(self):
        self.config("".join(f'[[folder]]\nname="{n}"\nrepos=["a"]\n' for n in ("A b", "a-b", "../x", "日本", "Però")))
        slugs = [x["slug"] for x in f.load_config(self.root / "folders.toml")[1]]
        self.assertEqual(slugs, ["a-b", "a-b-2", "x", "folder-4", "pero"])

    def test_invisible_characters_cannot_break_the_picture(self):
        self.config('[[folder]]\nname="A\\u0000\\u001b\\nB"\nrepos=["a"]\n')
        self.build([repo("a")])
        ET.fromstring(self.out("a-b-light.svg"))
        self.assertIn("<title>A B: 1 repository</title>", self.out("a-b-light.svg"))

    def test_names_keep_what_matters(self):
        self.config('[[folder]]\nname="  caf\u00e9\u00a0bar  \U0001F3F3\uFE0F\u200D\U0001F308 "\nrepos=["a"]\n'
                    '[[folder]]\nname="' + "x" * 300 + '"\nrepos=["a"]\n')
        first, long = f.load_config(self.root / "folders.toml")[1]
        self.assertEqual(first["name"], "café bar \U0001F3F3\uFE0F\u200D\U0001F308")
        self.assertEqual(len(long["slug"]), 60)
        self.build([repo("a")])   # a very long name still makes files that can be saved


class Readme(Base):
    CONFIG = '[[folder]]\nname="A"\nrepos=["a"]\n[[folder]]\nname="B"\nrepos=["b"]\n'

    def test_rest_of_readme_is_untouched_and_second_run_changes_nothing(self):
        self.config(self.CONFIG)
        before, after = "\ufeff# Hi\r\n\r\n", "\r\n\r\nBye\r\n"
        (self.root / "README.md").write_bytes((before + f.START + "old" + f.END + after).encode())
        self.build([repo("a"), repo("b")])
        first = {p.name: p.read_bytes() for p in [self.root / "README.md", *(self.root / f.OUT).iterdir()]}
        self.assertTrue(first["README.md"].startswith(before.encode()) and first["README.md"].endswith(after.encode()))
        self.build([repo("b"), repo("a")])
        again = {p.name: p.read_bytes() for p in [self.root / "README.md", *(self.root / f.OUT).iterdir()]}
        self.assertEqual(first, again)

    def test_links_do_not_depend_on_the_branch_name(self):
        self.config(self.CONFIG)
        f.build(self.root, "me", "profile", [repo("a")])
        self.assertIn('href="https://github.com/me/profile/blob/HEAD/profile-folders/a.md"', self.readme())
        self.assertIn('src="https://raw.githubusercontent.com/me/profile/HEAD/profile-folders/a-light.svg"', self.readme())
        self.assertIn('alt="A: 1 repository"', self.readme())

    def test_without_markers_the_block_goes_at_the_end(self):
        self.config(self.CONFIG)
        (self.root / "README.md").write_text("# Hi\n", encoding="utf-8")
        self.build([repo("a")])
        self.assertTrue(self.readme().startswith("# Hi\n\n" + f.START))
        self.assertTrue(self.readme().endswith(f.END + "\n"))

    def test_a_windows_readme_keeps_its_line_endings(self):
        self.config(self.CONFIG)
        (self.root / "README.md").write_bytes(b"# Hi\r\nText\r\n")
        self.build([repo("a")])
        data = (self.root / "README.md").read_bytes()
        self.assertEqual(data.count(b"\n"), data.count(b"\r\n"))
        self.assertTrue(data.startswith(b"# Hi\r\nText\r\n\r\n<!--"))

    def test_a_readme_with_another_spelling_is_the_one_used(self):
        self.config(self.CONFIG)
        (self.root / "Readme.MD").write_text("# Hi\n", encoding="utf-8")
        self.build([repo("a")])
        self.assertEqual([p.name for p in self.root.iterdir() if p.name.lower() == "readme.md"], ["Readme.MD"])
        self.assertIn(f.START, (self.root / "Readme.MD").read_text(encoding="utf-8"))

    def test_no_readme_makes_one(self):
        self.config(self.CONFIG)
        self.build([repo("a")])
        self.assertTrue(self.readme().startswith(f.START))

    def test_broken_markers_or_encoding_change_nothing(self):
        self.config(self.CONFIG)
        for data in (f.START.encode(), (f.END + f.START).encode(), (f.START * 2 + f.END).encode(), b"caf\xe9"):
            (self.root / "README.md").write_bytes(data)
            with self.subTest(data), self.assertRaises(f.Problem):
                self.build([repo("a")])
            self.assertEqual((self.root / "README.md").read_bytes(), data)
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
        (out / "odd.md").write_bytes(b"\xff\xfe")
        (out / "photo.svg").write_text("x", encoding="utf-8")
        self.config('[[folder]]\nname="A"\nrepos=["a"]\n')
        self.build([repo("a"), repo("b")])
        self.assertEqual(sorted(p.name for p in out.iterdir()),
                         ["a-dark.svg", "a-light.svg", "a.md", "folders.json", "mine.md", "odd.md", "photo.svg"])

    def test_description_cannot_break_the_page(self):
        node = {"name": "A #1 _x_", "direct": [repo("a", description="x | <img src=y>\n[z](http://e) $m$ @you")],
                "folders": [{"name": "*Sub*", "direct": [repo("b")], "folders": []}]}
        page = f.folder_page("me", node).splitlines()
        self.assertEqual(page[1], r"# A \#1 \_x\_")
        self.assertIn(r"x \| &lt;img src=y&gt; \[z\](http://e) \$m\$ \@you", page[7])
        self.assertIn(r"## \*Sub\*", page)


class Drawing(unittest.TestCase):
    def test_every_style_is_valid_svg(self):
        for style in draw.STYLES:
            for n in (1, 2, 3, 12):
                for dark in (True, False):
                    repos = [repo(f"a<&\"{i}" + "w" * 60, stars=12345, language="<x>") for i in range(n)]
                    svg = draw.folder(style, 'R&D <"x">' * 5, "blue", repos, dark)
                    with self.subTest(style=style, n=n, dark=dark):
                        ET.fromstring(svg)
                        self.assertNotIn("http", svg.replace("http://www.w3.org/2000/svg", ""))

    def test_text_and_numbers(self):
        self.assertEqual(draw.fit("short", 12, 100), "short")
        self.assertTrue(draw.fit("w" * 50, 12, 100).endswith("…"))
        self.assertEqual(draw.fit("i" * 19, 17, 205, mono=True), "i" * 19)   # in a fixed-width font "i" is as wide as "w"
        self.assertEqual(len(draw.fit("i" * 50, 17, 205, mono=True)), 19)
        self.assertEqual([draw.stars(n) for n in (7, 999, 1000, 12345, 999_949, 999_950, 2_340_000)],
                         ["7", "999", "1k", "12.3k", "999.9k", "1M", "2.3M"])
        self.assertEqual([draw.count(n) for n in (1, 2)], ["1 repository", "2 repositories"])


class Fetching(unittest.TestCase):
    @staticmethod
    def raw(i, private=False):
        return {"name": f"r{i}", "html_url": "u", "description": None, "language": None,
                "stargazers_count": 0, "fork": False, "private": private}

    def test_pages_and_private_repositories(self):
        pages = [[self.raw(i) for i in range(100)], [self.raw(100), self.raw(101, private=True)]]
        got = f.fetch_repos("me", opener=lambda *a, **k: io.BytesIO(json.dumps(pages.pop(0)).encode()))
        self.assertEqual(len(got), 101)
        self.assertEqual((got[0]["topics"], got[0]["archived"], got[0]["description"]), ([], False, ""))

    def test_errors_are_explained(self):
        def fail(code):
            def opener(*a, **k):
                raise urllib.error.HTTPError("u", code, "x", {}, None)
            return opener
        def drop(*a, **k):
            raise ConnectionResetError("reset")
        for opener, word in ((fail(404), "not found"), (fail(403), "403"), (drop, "Could not read"),
                             (lambda *a, **k: io.BytesIO(b"<html>"), "Could not read"),
                             (lambda *a, **k: io.BytesIO(b'{"message": "x"}'), "do not understand")):
            with self.assertRaises(f.Problem) as caught:
                f.fetch_repos("me", opener=opener)
            self.assertIn(word, str(caught.exception))


class Suggesting(Base):
    def folders(self, repos, **options):
        text = suggest.propose(repos, **options)
        self.config(text)
        filled, warnings = self.fill(repos)
        self.assertEqual(warnings, [], text)
        return {node["name"]: sorted(r["name"] for r in node["all"]) for node in filled}, text

    def test_topics_then_name_patterns_then_languages(self):
        repos = [repo("a", topics=["cli"]), repo("b", "Go", topics=["cli"]),
                 repo("menu-x", "Swift"), repo("menu_y", "Swift"),
                 repo("one", "Rust"), repo("two", "Rust"), repo("solo", "C"), repo("none", None)]
        got, text = self.folders(repos)
        self.assertEqual(got, {"CLI": ["a", "b"], "Menu": ["menu-x", "menu_y"], "Rust": ["one", "two"]})
        self.assertIn("# Not in any folder yet: none, solo\n", text)
        self.assertIn('repos = ["menu-*", "menu_*"]', text)

    def test_without_topics_the_description_is_read_before_the_language(self):
        repos = [repo("a", "Go", description="A small game"), repo("b", description="Games for the terminal"),
                 repo("c", "C", description="My GAMES, see https://x.dev/tool"), repo("d", description="A tool"),
                 repo("e", description="Another tool"), repo("f", topics=["x"], description="game with a topic"),
                 repo("g", topics=["y"], description="the tool"), repo("h", topics=["y"], description="the tool")]
        got, text = self.folders(repos)
        self.assertEqual(got["Games"], ["a", "b", "c", "f"])   # found without topics; the rule then takes f too
        self.assertIn('about = ["games"]', text)
        self.assertNotIn("Tool", got)   # says nothing about a repository
        self.assertNotIn("Https", got)
        self.assertEqual(got["Python"], ["b", "d", "e", "f", "g", "h"])

    def test_a_shared_topic_wins_over_a_shared_word_and_words_leave_room(self):
        repos = [repo("a", topics=["web-app"]), repo("b", topics=["web-app"]), repo("c", topics=["web-app"]),
                 repo("d", None, description="web app"), repo("e", None, description="Web apps!"),
                 repo("f", None, description="an app for the web"), repo("g", None, description="web"),
                 *(repo(f"go{i}", "Go") for i in range(5))]
        got, text = self.folders(repos)
        self.assertEqual(got, {"Web app": ["a", "b", "c", "d", "e", "f"],   # one folder, not two with one name
                               "Go": [f"go{i}" for i in range(5)]})
        self.assertIn('topics = ["web-app"]\nabout = ["web app"]\n', text)
        self.assertIn("# Not in any folder yet: g\n", text)
        many = [repo(f"r{w}{i}", None, description=f"word{w}") for w in range(6) for i in range(3)]
        self.assertEqual(len(self.folders(many)[0]), suggest.ABOUT)

    def test_forks_archived_and_the_profile_repository_are_left_out(self):
        repos = [repo("Me"), repo(".github"), repo("f", fork=True), repo("old", archived=True), repo("real")]
        got, text = self.folders(repos, skip=["me"])
        self.assertEqual(got, {"Python": [".github", "Me", "old", "real"]})   # the rule is the language
        self.build(repos)   # on a profile, the profile repository and .github stay out unless named
        self.assertEqual([r["name"] for r in json.loads(self.out("folders.json"))["folders"][0]["repos"]],
                         ["old", "real"])
        self.assertIsNone(suggest.propose([repo("Me"), repo("f", fork=True)], skip=["me"]))
        self.assertIsNone(suggest.propose([]))

    def test_a_topic_on_nearly_everything_is_not_a_folder(self):
        repos = [repo(f"r{i}", topics=["mine", "web" if i < 4 else "x"]) for i in range(10)]
        got, _ = self.folders(repos)
        self.assertIn("Web", got)
        self.assertNotIn("Mine", got)

    def test_tiny_or_plain_profiles_still_get_a_folder(self):
        self.assertEqual(self.folders([repo("only", "Swift")])[0], {"Swift": ["only"]})
        self.assertEqual(self.folders([repo("b", None), repo("A", None)])[0], {"Projects": ["A", "b"]})

    def test_at_most_eight_folders_and_always_the_same(self):
        repos = [repo(f"{t}-{i}", f"L{t}", topics=[f"t{t}"]) for t in range(12) for i in range(3)]
        got, text = self.folders(repos)
        self.assertEqual(len(got), 8)
        self.assertEqual(text, suggest.propose(list(reversed(repos))))

    def test_odd_names_are_written_safely(self):
        repos = [repo("a", 'C"\\x', topics=["tëst"]), repo("b", 'C"\\x', topics=["tëst"]),
                 repo("c", 'C"\\x'), repo("d", 'C"\\x')]
        text = suggest.propose(repos)
        names = [item["name"] for item in tomllib.loads(text)["folder"]]
        self.assertEqual(names, ['C"\\x', "Tëst"])   # biggest first


class Running(Base):
    def run_main(self, *args, repos=(), env=None):
        out, err = io.StringIO(), io.StringIO()
        self.asked = []
        with mock.patch.object(f, "fetch_repos", lambda user, token: self.asked.append((user, token)) or list(repos)), \
                mock.patch.dict("os.environ", env or {}, clear=True), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = f.main(["--root", str(self.root), *args])
        return code, out.getvalue(), err.getvalue()

    def test_no_settings_file_writes_one_and_goes_on(self):
        repos = [repo("a", topics=["cli"]), repo("b", topics=["cli"]), repo("c", "Go")]
        code, out, _ = self.run_main("--user", "me", repos=repos)
        self.assertEqual(code, 0)
        self.assertIn("There was no folders.toml", out)
        self.assertIn("CLI: 2", out)
        self.assertIn('topics = ["cli"]', (self.root / "folders.toml").read_text())
        self.assertIn("cli.md", self.readme())

    def test_on_github_it_reads_who_and_where_from_the_runner(self):
        env = {"GITHUB_ACTIONS": "true", "GITHUB_REPOSITORY_OWNER": "me", "GITHUB_REPOSITORY": "me/dot",
               "GITHUB_TOKEN": "t0ken"}
        code, out, _ = self.run_main(repos=[repo("dot"), repo("a", "Go"), repo("b", "Go")], env=env)
        self.assertEqual(code, 0, out)   # the repository it runs in is not counted, in the proposal or after
        self.assertEqual(self.asked, [("me", "t0ken")])
        self.assertIn("::notice::There was no folders.toml", out)
        self.assertIn("https://github.com/me/dot/blob/HEAD/profile-folders/go.md", self.readme())
        (self.root / "folders.toml").unlink()
        code, _, err = self.run_main(repos=[repo("dot")], env=env)   # nothing but the repository itself
        self.assertEqual((code, (self.root / "folders.toml").exists()), (1, False), err)
        self.assertIn("no public repositories", err)
        self.config("x = [")
        code, _, err = self.run_main(env=env)
        self.assertTrue(err.startswith("::error::folders.toml is not valid TOML"))
        self.config('[[folder]]\nname="A"\nrepos=["a", "zz"]\n')
        code, out, _ = self.run_main(repos=[repo("a")], env=env)
        self.assertIn('::warning::"zz" in folder "A"', out)

    def test_your_settings_file_is_never_rewritten(self):
        self.config('[[folder]]\nname="Mine"\nrepos=["a"]\n')
        before = (self.root / "folders.toml").read_bytes()
        code, out, _ = self.run_main("--user", "me", repos=[repo("a")])
        self.assertEqual((code, out), (0, "Mine: 1\n"))
        self.assertEqual((self.root / "folders.toml").read_bytes(), before)

    def test_suggest_only_prints(self):
        code, out, _ = self.run_main("--user", "me", "--suggest", repos=[repo("a")])
        self.assertEqual(code, 0)
        self.assertIn('languages = ["Python"]', out)
        self.assertEqual(list(self.root.iterdir()), [])

    def test_problems_exit_with_1_and_write_nothing(self):
        for args, repos, word in ((["--user", "me"], [], "no public repositories"), ([], [repo("a")], "--user")):
            code, _, err = self.run_main(*args, repos=repos)
            self.assertEqual(code, 1)
            self.assertIn(word, err)
            self.assertEqual(list(self.root.iterdir()), [])
        self.config("x = [")
        code, _, err = self.run_main("--user", "me", repos=[repo("a")])
        self.assertEqual((code, "TOML" in err), (1, True))


if __name__ == "__main__":
    unittest.main()
