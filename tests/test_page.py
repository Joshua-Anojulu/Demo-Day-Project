"""Checks on the page itself.

The three files only hold together by name: script.js looks for ids and
classes that live in index.html, and style.css styles classes that
script.js switches on. Nothing warns you when one of them drifts, so
these tests read the files and check the parts that would break the
page for a visitor.

Standard library only, no packages:

    python3 -m unittest discover -s tests
"""

import pathlib
import re
import unittest
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parent.parent
INDEX = ROOT / "index.html"
STYLE = ROOT / "style.css"
SCRIPT = ROOT / "script.js"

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
        for tag, attr in (("link", "href"), ("script", "src"), ("img", "src")):
            for node in self.page.all(tag):
                url = node.attrs.get(attr, "")
                if not url or url.startswith(("http", "//", "data:")):
                    continue
                self.assertTrue(
                    (ROOT / url).exists(), f"{tag} {attr}={url} is missing"
                )
        outside = {
            node.attrs["href"]
            for node in self.page.all("link")
            if node.attrs.get("href", "").startswith("http")
        }
        for url in outside:
            self.assertTrue(
                url.startswith("https://fonts.g"),
                f"unexpected outside stylesheet: {url}",
            )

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
        months = (
            "January|February|March|April|May|June|July|"
            "August|September|October|November|December"
        )
        stats = [
            n for n in self.page.with_class("stat")
            if any("data-count" in c.attrs for c in n.walk())
        ]
        self.assertTrue(stats, "no stat blocks found")
        for stat in stats:
            note = [n for n in stat.walk() if "stat-note" in n.classes]
            self.assertTrue(note, "a player number has no date next to it")
            self.assertRegex(note[0].text(), rf"(?:{months})\s+\d{{4}}")

    def test_the_goal_count_is_the_same_in_every_place(self):
        # It appears in the card, in the ticker twice and in the facts list.
        card = next(
            c for c in self.page.with_class("player-card")
            if "Cristiano Ronaldo" in c.text()
        )
        counter = next(n for n in card.walk() if "data-count" in n.attrs)
        goals = int(counter.attrs["data-count"])
        found = {
            int(m.replace(",", ""))
            for m in re.findall(r"([\d,]+)\s+(?:career\s+)?goals", self.page.root.text())
        }
        self.assertEqual(found, {goals}, "the goal count differs between places")

    # ----- what script.js reaches for -----

    def test_the_hooks_script_js_uses_are_in_the_page(self):
        for element_id in ("backToTop", "year", "main"):
            self.assertIn(element_id, self.page.ids(), f"#{element_id} is gone")
        for css_class in ("reveal", "stat-number", "nav-links"):
            self.assertTrue(
                self.page.with_class(css_class), f".{css_class} is gone"
            )
        for element_id in ("backToTop", "year"):
            self.assertIn(element_id, self.js, f"script.js no longer uses #{element_id}")

    def test_the_classes_script_js_switches_on_are_styled(self):
        self.assertIn(".reveal.visible", self.css)
        self.assertIn("#backToTop.show", self.css)
        for css_class in ("visible", "show"):
            self.assertIn(f'"{css_class}"', self.js)

    # ----- what has to work without JavaScript -----

    def test_the_page_still_shows_itself_without_javascript(self):
        # .reveal starts at opacity 0 and script.js reveals it. With
        # JavaScript off, the <noscript> style has to do that instead.
        hidden = re.search(r"^\.reveal\s*\{([^}]*)\}", self.css, re.M)
        self.assertIsNotNone(hidden, ".reveal rule not found")
        self.assertIn("opacity: 0", hidden.group(1))

        fallback = re.search(r"<noscript>(.*?)</noscript>", self.html, re.S)
        self.assertIsNotNone(fallback, "no <noscript> fallback")
        block = fallback.group(1)
        self.assertIn(".reveal", block)
        self.assertIn("opacity: 1", block)

    def test_the_page_prints(self):
        # Same trap as the one above: .reveal is transparent until something
        # turns it on, and a printer never runs the script.
        block = re.search(r"@media print\s*\{(.*)\n\}", self.css, re.S)
        self.assertIsNotNone(block, "no print styles")
        self.assertIn(".reveal", block.group(1))
        self.assertIn("opacity: 1", block.group(1))

    def test_the_year_in_the_footer_is_in_the_html_too(self):
        year = next(n for n in self.page.all("span") if n.attrs.get("id") == "year")
        self.assertRegex(year.text(), r"^\d{4}$", "footer year is empty without JS")

    # ----- the accessibility the page claims -----

    def test_every_svg_is_hidden_or_named(self):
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
