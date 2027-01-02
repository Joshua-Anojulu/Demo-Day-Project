"""Checks on the page itself.

The three files only hold together by name: script.js looks for ids and
classes that live in index.html, and style.css styles classes that
script.js switches on. Nothing warns you when one of them drifts, so
these tests read the files and check the parts that would break the
page for a visitor.

Standard library only, no packages:

    python3 -m unittest discover -s tests
"""

import math
import pathlib
import re
import unittest
from html.parser import HTMLParser
from urllib.parse import urlsplit

ROOT = pathlib.Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"
STYLE = ROOT / "style.css"
SCRIPT = ROOT / "script.js"

MONTHS = (
    "January|February|March|April|May|June|July|"
    "August|September|October|November|December"
)
FONT_HOSTS = {"fonts.googleapis.com", "fonts.gstatic.com"}



def soccer_ball(radius):
    """A truncated icosahedron, seen straight onto one of its pentagons.

    Its 60 corners are the points a third of the way along each edge of an
    icosahedron, counted from both ends. Around each of its corners they make
    a pentagon, and on each of its sides a hexagon. Gives the panels that face
    us, each with its corners one after the other.
    """
    down = math.atan(0.5)            # how far the ring of five lies from the equator
    def spot(a, z):
        a = math.radians(a)
        return (math.cos(down) * math.sin(a), -math.cos(down) * math.cos(a), z * math.sin(down))
    points = ([(0, 0, 1)] + [spot(72 * k, 1) for k in range(5)]
              + [spot(72 * k + 36, -1) for k in range(5)] + [(0, 0, -1)])
    beside = {i: [j for j in range(12) if j != i and math.dist(points[i], points[j]) < 1.1]
              for i in range(12)}

    def corner(i, j):
        """On the edge from i to j, a third of the way."""
        at = [(2 * a + b) / 3 for a, b in zip(points[i], points[j])]
        return tuple(radius * x / math.hypot(*at) for x in at)

    def round_trip(i):
        """The five beside i, each of them beside the next."""
        way = [beside[i][0]]
        while len(way) < 5:
            way.append(next(j for j in beside[i] if j in beside[way[-1]] and j not in way))
        return way
    panels = [[corner(i, j) for j in round_trip(i)] for i in beside]
    panels += [[corner(i, j), corner(j, i), corner(j, k), corner(k, j), corner(k, i), corner(i, k)]
               for i in beside for j in beside[i] for k in beside[i] if i < j < k and k in beside[j]]
    return [panel for panel in panels if sum(z for _, _, z in panel) > 0]


VOID_TAGS = {
    "area", "base", "br", "col", "embed", "hr", "img", "input",
    "link", "meta", "param", "source", "track", "wbr",
}


class Node:
    """One element, with its attributes and the text under it."""

    def __init__(self, tag, attrs, parent):
        self.tag = tag
        self.attrs = attrs
        self.parent = parent
        self.parts = []          # strings and child nodes, in page order

    @property
    def children(self):
        return [p for p in self.parts if isinstance(p, Node)]

    @property
    def classes(self):
        return self.attrs.get("class", "").split()

    def text(self):
        out = []
        for part in self.parts:
            out.append(part if isinstance(part, str) else part.text())
        return " ".join(" ".join(out).split())

    def walk(self):
        for child in self.children:
            yield child
            yield from child.walk()


class Page(HTMLParser):
    """Just enough HTML parsing for these checks."""

    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.root = Node("#document", {}, None)
        self.stack = [self.root]
        self.feed(source)

    def _open(self, tag, attrs):
        node = Node(tag, {k: (v or "") for k, v in attrs}, self.stack[-1])
        self.stack[-1].parts.append(node)
        return node

    def handle_starttag(self, tag, attrs):
        node = self._open(tag, attrs)
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self._open(tag, attrs)

    def handle_endtag(self, tag):
        for i in range(len(self.stack) - 1, 0, -1):
            if self.stack[i].tag == tag:
                del self.stack[i:]
                return

    def handle_data(self, data):
        self.stack[-1].parts.append(data)

    def all(self, tag=None):
        return [n for n in self.root.walk() if tag is None or n.tag == tag]

    def with_class(self, name):
        return [n for n in self.root.walk() if name in n.classes]

    def ids(self):
        return [n.attrs["id"] for n in self.root.walk() if "id" in n.attrs]


class PageTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = INDEX.read_text(encoding="utf-8")
        cls.css = STYLE.read_text(encoding="utf-8")
        cls.js = SCRIPT.read_text(encoding="utf-8")
        cls.page = Page(cls.html)

    # ----- links and ids -----

    def test_every_in_page_link_has_a_target(self):
        ids = set(self.page.ids())
        for link in self.page.all("a"):
            href = link.attrs.get("href", "")
            if href.startswith("#"):
                self.assertIn(href[1:], ids, f"{href} leads nowhere")

    def test_ids_are_unique(self):
        ids = self.page.ids()
        self.assertEqual(sorted(ids), sorted(set(ids)), "an id is used twice")

    def test_only_the_expected_files_are_loaded(self):
        # Whatever a browser fetches by itself, in the page and in the style.
        loads = []
        for node in self.page.all():
            for attr in ("src", "srcset", "data", "poster", "href"):
                value = node.attrs.get(attr, "")
                if value and (attr != "href" or node.tag in ("link", "image", "use")):
                    parts = value.split(",") if attr == "srcset" else [value]
                    loads += [(node.tag, part.split()[0]) for part in parts]
        styles = self.css + " ".join(
            [node.attrs.get("style", "") for node in self.page.all()]
            + [node.text() for node in self.page.all("style")]
        )
        loads += [("the style", url) for url in
                  re.findall(r"""(?:url\(\s*|@import\s+)["']?([^"')\s]+)""", styles)]
        self.assertGreater(len(loads), 3, "this found next to nothing to look at")
        for what, url in loads:
            if url.startswith(("http", "//")):
                self.assertIn(urlsplit(url).hostname, FONT_HOSTS,
                              f"{what} loads something from elsewhere: {url}")
            elif not url.startswith(("#", "data:", "%23")):
                self.assertTrue((ROOT / url).exists(), f"{what} loads {url}, which is missing")
        # The script could do it too, and minutes later, when no test is looking.
        self.assertNotRegex(self.js, r"//[\w.-]+\.\w|fetch|XMLHttp|sendBeacon|Socket|EventSource|import|Image|\bsrc\b")

    def test_the_readme_links_to_files_that_exist(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        files = re.findall(r"\]\((?!https?://|#)([^)#]+)\)", readme)
        self.assertTrue(files, "the README shows no picture")
        for name in files:
            self.assertTrue((ROOT / name).is_file(), f"README.md links to {name}")

    # ----- the numbers on the page -----

    def test_counters_end_on_the_number_that_is_printed(self):
        # script.js counts up to data-count and writes data-suffix after it.
        # The HTML already holds the final text, so the two must agree.
        counters = [n for n in self.page.with_class("stat-number") if "data-count" in n.attrs]
        self.assertTrue(counters, "no stat counters found")
        for node in counters:
            target = int(node.attrs["data-count"])
            suffix = node.attrs.get("data-suffix", "")
            self.assertEqual(node.text(), f"{target}{suffix}")

    def test_every_player_number_says_when_it_was_checked(self):
        # Both players are alive and still playing, so a bare number on the
        # page turns into a wrong number without anyone touching the file.
        stats = [
            n for n in self.page.with_class("stat")
            if any("data-count" in c.attrs for c in n.walk())
        ]
        self.assertTrue(stats, "no stat blocks found")
        for stat in stats:
            note = [n for n in stat.walk() if "stat-note" in n.classes]
            self.assertTrue(note, "a player number has no date next to it")
            self.assertRegex(note[0].text(), rf"(?:{MONTHS})\s+\d{{4}}")
        facts = [n.text() for n in self.page.all("li") if "had scored" in n.text()]
        self.assertEqual(len(facts), 1, "the goal count is missing from the facts")
        self.assertRegex(facts[0], rf"by (?:{MONTHS})\s+\d{{4}}\.$")

    def test_the_goal_count_is_the_same_in_every_place(self):
        # It appears in the card, in the ticker twice and in the facts list.
        card = next(
            c for c in self.page.with_class("player-card")
            if "Cristiano Ronaldo" in c.text()
        )
        counter = next(n for n in card.walk() if "data-count" in n.attrs)
        found = re.findall(r"([\d,]+)\s+(?:\w+\s+){0,2}goals", self.page.root.text())
        self.assertEqual(found, [counter.attrs["data-count"]] * 4,
                         "the goal count differs between places")

    def test_the_ballon_dor_count_is_the_same_in_every_place(self):
        # Messi's number: in his card and in the ticker twice.
        card = next(
            c for c in self.page.with_class("player-card") if "Lionel Messi" in c.text()
        )
        counter = next(n for n in card.walk() if "data-count" in n.attrs)
        found = re.findall(r"(\d+)\u00d7\s+Ballon d'Or", self.page.root.text())
        self.assertEqual(found, [counter.attrs["data-count"]] * 3)

    def test_the_other_facts_stand_here_a_second_time(self):
        # A wrong year on a page looks just like a right one. So a slip has to be made twice.
        (facts,) = self.page.with_class("fact-list")
        for fact in (
            "written down in England in 1863, by the new Football Association",
            "The classic 32-panel ball is a truncated icosahedron",
            "The 2026 World Cup ball had only 4 panels",
            "had scored 973 goals in 1,320 professional games by May 2026",
            "Brazil holds the most World Cup titles, with five tournament wins",
        ):
            self.assertIn(fact, facts.text())
        (caption,) = self.page.with_class("ball-caption")
        self.assertEqual(re.findall(r"(\d+) (\w+)", caption.text()), [("32", "panels"), ("12", "pentagons"), ("20", "hexagons")])
        for ticker in self.page.with_class("ticker-list"):
            for fact in ("Codified 1863", "5 World Cups for Brazil", "90 minutes", "32 panels, 1 classic ball"):
                self.assertIn(fact, ticker.text())

    def test_every_line_of_the_ball_is_in_its_place(self):
        # The drawing against a ball that is computed here. The first one I drew
        # had pentagons around the middle pentagon, and that is another solid.
        panels = soccer_ball(98)
        pentagons = [panel for panel in panels if len(panel) == 5]
        self.assertEqual((len(pentagons), len(panels)), (6, 16))
        drawn = next(n for n in self.page.all("path") if "ball-edges" in n.classes)
        patches = next(n for n in self.page.all("path") if "ball-patch" in n.classes)
        middle = next(n for n in self.page.all("polygon") if "ball-pentagon" in n.classes)

        def corners(stroke):
            return [tuple(map(float, point.split(","))) for point in stroke.split()]

        def sides(panel):
            """Its lines as the drawing has them, rounded to a tenth."""
            flat = [(round(x, 1) + 0.0, round(y, 1) + 0.0) for x, y, _ in panel]
            return {frozenset(pair) for pair in zip(flat, flat[1:] + flat[:1])}
        strokes = [corners(stroke) for stroke in drawn.attrs["d"].split("M")[1:]]
        lines = [frozenset(pair) for stroke in strokes for pair in zip(stroke, stroke[1:])]
        self.assertEqual(len(lines), len(set(lines)), "a line is drawn twice")
        self.assertEqual(set(lines), set().union(*map(sides, panels)))
        filled = [corners(patch) for patch in patches.attrs["d"].replace("Z", "").split("M")[1:]]
        filled.append(corners(middle.attrs["points"]))
        self.assertEqual({frozenset(sides([(x, y, 0) for x, y in patch])) for patch in filled},
                         {frozenset(sides(panel)) for panel in pentagons})

    # ----- what script.js reaches for -----

    def test_the_hooks_script_js_uses_are_in_the_page(self):
        ids = set(re.findall(r'getElementById\("([^"]+)"\)', self.js))
        selectors = re.findall(r'querySelector(?:All)?\("([^"]+)"\)', self.js)
        classes = set(re.findall(r"\.([\w-]+)", " ".join(selectors)))
        self.assertLessEqual({"backToTop", "year"}, ids, "script.js lost a hook")
        self.assertLessEqual({"reveal", "stat-number", "nav-links"}, classes,
                             "script.js lost a hook")
        for element_id in ids:
            self.assertIn(element_id, self.page.ids(), f"#{element_id} is gone")
        for css_class in classes:
            self.assertTrue(self.page.with_class(css_class), f".{css_class} is gone")

    def test_the_classes_script_js_switches_on_are_styled(self):
        for css_class, rule in (("visible", ".reveal.visible"), ("show", "#backToTop.show")):
            self.assertRegex(self.css, re.escape(rule) + r"\s*[,{]", f"{rule} has no style")
            self.assertIn(f'"{css_class}"', self.js)

    # ----- what has to work without JavaScript -----

    def test_nothing_is_hidden_until_the_script_can_show_it_again(self):
        # Whatever starts out transparent waits for a class that only script.js
        # sets, and only on a screen whose visitor hasn't asked for less motion.
        css = re.sub(r"/\*.*?\*/", "", self.css, flags=re.S)
        rules = [(re.sub(r"\s+", " ", which).strip(), what)
                 for which, what in re.findall(r"([^{}]+)\{([^{}]*)\}", css)]
        hidden = [which for which, what in rules if re.search(r"opacity:\s*0\s*(?:;|$)", what)]
        self.assertEqual(sorted(hidden), ["#backToTop", ".reveals .reveal", ".reveals .reveal .player-card"])
        screen = re.search(r"@media screen and \(prefers-reduced-motion: no-preference\)\s*\{(.*?)\n\}", css, re.S)
        self.assertIsNotNone(screen, "the sections are hidden on paper too")
        self.assertEqual(screen.group(1).count(".reveals "), css.count(".reveals "))
        self.assertNotIn("reveals", self.html)
        self.assertIn('classList.add("reveals")', self.js)

    def test_the_page_prints(self):
        # Black on white: every colour the page uses is replaced for paper.
        block = re.search(r"@media print\s*\{(.*)\n\}", self.css, re.S)
        self.assertIsNotNone(block, "no print styles")
        paper = dict(re.findall(r"(--[\w-]+):\s*([^;]+);", block.group(1)))
        self.assertEqual((paper["--bg"], paper["--chalk"]), ("#ffffff", "#000000"))

    def test_the_year_in_the_footer_is_in_the_html_too(self):
        year = next(n for n in self.page.all("span") if n.attrs.get("id") == "year")
        self.assertRegex(year.text(), r"^\d{4}$", "footer year is empty without JS")

    # ----- the accessibility the page claims -----

    def test_every_svg_is_hidden_or_named(self):
        self.assertTrue(self.page.all("svg"), "no drawing on the page")
        for svg in self.page.all("svg"):
            if svg.attrs.get("aria-hidden") == "true":
                continue
            self.assertEqual(svg.attrs.get("role"), "img", "svg without a role")
            self.assertTrue(svg.attrs.get("aria-label", "").strip(), "svg without a name")

    def test_every_image_has_alt_text(self):
        for img in self.page.all("img"):
            self.assertTrue(img.attrs.get("alt", "").strip(), "img without alt text")

    def test_the_page_says_what_it_is(self):
        root = self.page.all("html")[0]
        self.assertEqual(root.attrs.get("lang"), "en")
        self.assertTrue(self.page.all("title")[0].text())
        metas = {m.attrs.get("name"): m.attrs.get("content", "") for m in self.page.all("meta")}
        self.assertIn("width=device-width", metas.get("viewport", ""))
        self.assertTrue(metas.get("description", "").strip())

    def test_motion_can_be_turned_off(self):
        self.assertIn("@media (prefers-reduced-motion: reduce)", self.css)
        self.assertIn("prefers-reduced-motion", self.js)


if __name__ == "__main__":
    unittest.main()
