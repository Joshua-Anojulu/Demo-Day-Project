"""The things only a browser can tell you.

test_page.py reads the three files. These tests open the page and use it:
they scroll it, read what the nav says, and load it once with JavaScript
turned off. That is where the bugs on this page have actually been.

They need Playwright and its Chromium:

    pip install playwright && playwright install chromium
    python3 -m unittest discover -s tests

On a computer without them they skip themselves. On GitHub they may not: a
skipped test looks like a passed one there, so a missing browser fails the run.

Nothing here reaches the network: every request that is not the local file
is cancelled, so the page falls back to the system fonts. Whether it looks good
is not what these tests can tell.
"""

import datetime
import os
import pathlib
import re
import shutil
import tempfile
import unittest
from urllib.parse import urlsplit

MUST_RUN = os.environ.get("CI") == "true"

try:
    from playwright.sync_api import sync_playwright
except ImportError:
    if MUST_RUN:
        raise
    sync_playwright = None

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGE = (ROOT / "index.html").as_uri()

WIDE = {"width": 1280, "height": 800}

# Everything that starts out transparent. The two cards fade in on their own.
PARTS = (
    "#about",
    "#players",
    ".player-card:nth-of-type(1)",
    ".player-card:nth-of-type(2)",
    "#facts",
)


@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class BrowserTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pw = sync_playwright().start()
        try:
            # BROWSER_CHANNEL=chrome takes the Chrome that is already installed
            cls.browser = cls._pw.chromium.launch(channel=os.environ.get("BROWSER_CHANNEL"))
        except Exception as exc:  # no browser downloaded
            cls._pw.stop()
            if MUST_RUN:
                raise
            raise unittest.SkipTest(f"no chromium: {exc}")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls._pw.stop()

    def open(self, javascript=True, viewport=None, motion="no-preference", day=None, url=PAGE):
        ctx = self.browser.new_context(
            viewport=viewport or WIDE,
            java_script_enabled=javascript,
            reduced_motion=motion,
        )
        # A pattern such as "http*://**" matches nothing, and nobody notices:
        # the requests just go out. test_nothing_reaches_the_network looks.
        self.cancelled, self.answered = [], []
        ctx.route(
            re.compile(r"^https?://"),
            lambda route: (self.cancelled.append(route.request.url), route.abort()),
        )
        page = ctx.new_page()
        if day:
            page.clock.set_fixed_time(day)
        page.on(
            "response",
            lambda r: r.url.startswith("http") and self.answered.append(r.url),
        )
        self.errors = []
        page.on("pageerror", lambda e: self.errors.append(str(e)))
        page.goto(url, wait_until="load")
        page.wait_for_timeout(300)
        if javascript:
            # a stepped scroll would be swallowed by scroll-behavior: smooth
            page.evaluate("document.documentElement.style.scrollBehavior='auto'")
        self.addCleanup(ctx.close)
        return page

    def solid(self, page, selector):
        """How solid a visitor sees it: as solid as it and all around it together."""
        return page.eval_on_selector(
            selector,
            """el => {
                let seen = 1;
                for (let n = el; n; n = n.parentElement) {
                    seen *= parseFloat(getComputedStyle(n).opacity);
                }
                return seen;
            }""",
        )

    def cut_off(self, page):
        """The stats in the ticker that a visitor can't read in full."""
        return page.evaluate(
            """() => {
                const box = document.querySelector('.ticker').getBoundingClientRect();
                return [...document.querySelectorAll('.ticker-list:not([aria-hidden]) li')]
                    .filter(li => {
                        const words = document.createRange();
                        words.selectNodeContents(li);
                        const r = words.getBoundingClientRect();
                        return r.width === 0 || r.left < box.left || r.right > box.right
                            || r.top < box.top || r.bottom > box.bottom;
                    })
                    .map(li => li.textContent);
            }"""
        )

    def marked(self, page):
        return page.evaluate(
            "() => [...document.querySelectorAll('.nav-links a')]"
            ".filter(a => a.getAttribute('aria-current') === 'true')"
            ".map(a => a.textContent)"
        )

    # ----- the page shows itself -----

    def test_every_section_is_visible_without_javascript(self):
        page = self.open(javascript=False)
        for part in PARTS:
            self.assertEqual(self.solid(page, part), 1.0,
                             f"{part} is invisible without JavaScript")

    def test_every_section_is_visible_when_the_script_is_missing_or_broken(self):
        # JavaScript is on here, so nothing in the browser knows that something is wrong.
        for script in (None, "throw new Error('broken');"):
            folder = pathlib.Path(tempfile.mkdtemp())
            self.addCleanup(shutil.rmtree, folder)
            for name in ("index.html", "style.css"):
                shutil.copy(ROOT / name, folder)
            if script:
                (folder / "script.js").write_text(script, encoding="utf-8")
            page = self.open(url=(folder / "index.html").as_uri())
            for part in PARTS:
                self.assertEqual(self.solid(page, part), 1.0, f"{part} is invisible, script: {script}")

    def test_everything_has_the_same_size_without_javascript(self):
        sizes = """() => [...document.body.querySelectorAll('*')]
            .filter(el => el instanceof HTMLElement && el.id !== 'year')
            .map(el => [el.tagName, el.className, el.offsetWidth, el.offsetHeight].join(' '))"""
        self.assertEqual(self.open(javascript=False).evaluate(sizes), self.open().evaluate(sizes))

    def test_every_section_is_visible_once_it_is_scrolled_past(self):
        page = self.open()
        for part in PARTS:
            page.eval_on_selector(part, "el => el.scrollIntoView()")
            page.wait_for_timeout(1200)
            self.assertEqual(self.solid(page, part), 1.0, f"{part} stayed hidden")

    def test_every_section_is_printed(self):
        page = self.open(viewport={"width": 720, "height": 1000})
        page.emulate_media(media="print")
        page.wait_for_timeout(900)
        for part in PARTS:
            self.assertEqual(self.solid(page, part), 1.0, f"{part} prints as blank paper")
        self.assertEqual(self.cut_off(page), [], "the ticker is cut off on paper")

    def test_the_counters_land_on_the_printed_number(self):
        numbers = "[...document.querySelectorAll('.stat-number')].map(n => n.textContent)"
        printed = self.open(javascript=False).locator(".stat-number").all_text_contents()
        self.assertEqual(len(printed), 2)
        page = self.open()
        page.eval_on_selector("#players", "el => el.scrollIntoView()")
        page.wait_for_timeout(300)
        self.assertNotEqual(page.evaluate(numbers), printed, "nothing counts up")
        page.wait_for_timeout(1700)
        self.assertEqual(page.evaluate(numbers), printed)

    def test_nothing_moves_when_the_visitor_asks_for_less_motion(self):
        moving = "document.getAnimations().filter(a => a.playState === 'running').length"
        self.assertGreater(self.open().evaluate(moving), 0, "nothing moves anyway")
        page = self.open(motion="reduce")
        self.assertEqual(page.evaluate(moving), 0)
        for part in PARTS:
            self.assertEqual(self.solid(page, part), 1.0, f"{part} waits for a scroll")

    def test_a_ticker_that_stands_still_shows_every_stat(self):
        self.assertTrue(self.cut_off(self.open()), "the moving ticker should overflow")
        for width in (1280, 768, 390):
            page = self.open(viewport={"width": width, "height": 844}, motion="reduce")
            self.assertEqual(self.cut_off(page), [], f"cut off at {width} px")

    # ----- the nav tells the truth -----

    def test_the_nav_marks_the_section_you_are_looking_at(self):
        page = self.open()
        for anchor in ("#about", "#players", "#facts"):
            page.eval_on_selector(anchor, "el => el.scrollIntoView()")
            page.wait_for_timeout(500)
            marked = self.marked(page)
            self.assertEqual(len(marked), 1, f"{anchor}: {marked}")
            self.assertEqual(
                page.eval_on_selector(
                    f'.nav-links a[href="{anchor}"]', "a => a.textContent"
                ),
                marked[0],
            )

    def test_the_nav_marks_nothing_back_at_the_top(self):
        page = self.open()
        page.eval_on_selector("#facts", "el => el.scrollIntoView()")
        page.wait_for_timeout(500)
        page.evaluate("window.scrollTo(0, 0)")
        page.wait_for_timeout(700)
        self.assertEqual(self.marked(page), [], "the nav still points at a section")

    # ----- the back-to-top button -----

    def test_the_back_to_top_button_hides_until_you_scroll(self):
        page = self.open()
        hidden = "getComputedStyle(document.getElementById('backToTop')).visibility"
        self.assertEqual(page.evaluate(hidden), "hidden")
        page.evaluate("window.scrollTo(0, 1200)")
        page.wait_for_timeout(500)
        self.assertEqual(page.evaluate(hidden), "visible")
        page.click("#backToTop")
        page.wait_for_timeout(900)
        self.assertLess(page.evaluate("window.scrollY"), 50)

    # ----- nothing falls over -----

    def test_nothing_reaches_the_network(self):
        page = self.open()
        # Not when somebody goes through the page either, or a little later.
        height = page.evaluate("document.body.scrollHeight")
        for y in range(0, height, 500):
            page.evaluate("y => window.scrollTo(0, y)", y)
            page.wait_for_timeout(100)
        page.click("#backToTop")
        page.wait_for_timeout(1500)
        # The fonts are all the page asks for elsewhere, and here they don't come.
        self.assertEqual({urlsplit(u).hostname for u in self.cancelled}, {"fonts.googleapis.com"})
        self.assertEqual(self.answered, [])

    def test_the_footer_shows_this_year(self):
        page = self.open(day=datetime.datetime(2031, 6, 1))
        self.assertEqual(page.text_content("#year"), "2031")

    def test_the_page_runs_without_errors(self):
        page = self.open()
        page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
        page.wait_for_timeout(600)
        self.assertEqual(self.errors, [])

    def test_it_is_one_column_on_a_phone(self):
        page = self.open(viewport={"width": 390, "height": 844})
        cards = page.evaluate(
            "() => [...document.querySelectorAll('.player-card')]"
            ".map(c => Math.round(c.getBoundingClientRect().top))"
        )
        self.assertEqual(len(cards), 2)
        self.assertNotEqual(cards[0], cards[1], "the cards sit side by side on a phone")
        ball, facts = page.evaluate(
            "() => ['.ball-figure', '.fact-list'].map(s => document.querySelector(s)"
            ".getBoundingClientRect()).map(r => ({top: r.top, bottom: r.bottom}))"
        )
        self.assertLess(ball["bottom"], facts["top"], "the facts are not under the ball")
        self.assertFalse(
            page.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1"),
            "the page scrolls sideways on a phone",
        )


if __name__ == "__main__":
    unittest.main()
