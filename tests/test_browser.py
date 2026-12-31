"""The things only a browser can tell you.

test_page.py reads the three files. These tests open the page and use it:
they scroll it, read what the nav says, and load it once with JavaScript
turned off. That is where the bugs on this page have actually been.

They need Playwright and its Chromium, which the GitHub workflow does not
install, so they skip themselves when it is missing:

    pip install playwright && playwright install chromium
    python3 -m unittest discover -s tests

Nothing here reaches the network: every request that is not the local
file is cancelled, so the page falls back to the system fonts. Layout is
not what these tests look at.
"""

import pathlib
import unittest

try:
    from playwright.sync_api import sync_playwright
except ImportError:  # pragma: no cover - the usual case in CI
    sync_playwright = None

ROOT = pathlib.Path(__file__).resolve().parent.parent
PAGE = (ROOT / "index.html").as_uri()

WIDE = {"width": 1280, "height": 800}


@unittest.skipIf(sync_playwright is None, "playwright is not installed")
class BrowserTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._pw = sync_playwright().start()
        try:
            cls.browser = cls._pw.chromium.launch()
        except Exception as exc:  # no browser downloaded
            cls._pw.stop()
            raise unittest.SkipTest(f"no chromium: {exc}")

    @classmethod
    def tearDownClass(cls):
        cls.browser.close()
        cls._pw.stop()

    def open(self, javascript=True, viewport=None):
        ctx = self.browser.new_context(
            viewport=viewport or WIDE, java_script_enabled=javascript
        )
        ctx.route("http*://**", lambda route: route.abort())
        page = ctx.new_page()
        self.errors = []
        page.on("pageerror", lambda e: self.errors.append(str(e)))
        page.goto(PAGE, wait_until="load")
        page.wait_for_timeout(300)
        if javascript:
            # a stepped scroll would be swallowed by scroll-behavior: smooth
            page.evaluate("document.documentElement.style.scrollBehavior='auto'")
        self.addCleanup(ctx.close)
        return page

    def visible(self, page, selector):
        return page.eval_on_selector(
            selector, "el => parseFloat(getComputedStyle(el).opacity)"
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
        for section in ("#about", "#players", "#facts"):
            self.assertEqual(self.visible(page, section), 1.0,
                             f"{section} is invisible without JavaScript")

    def test_every_section_is_visible_once_it_is_scrolled_past(self):
        page = self.open()
        for section in ("#about", "#players", "#facts"):
            page.eval_on_selector(section, "el => el.scrollIntoView()")
            page.wait_for_timeout(900)
            self.assertEqual(self.visible(page, section), 1.0, f"{section} stayed hidden")

    def test_the_counters_land_on_the_printed_number(self):
        page = self.open()
        page.eval_on_selector("#players", "el => el.scrollIntoView()")
        page.wait_for_timeout(2000)
        self.assertEqual(
            page.evaluate(
                "[...document.querySelectorAll('.stat-number')].map(n => n.textContent)"
            ),
            ["973", "8\u00d7"],
        )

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
        self.assertFalse(
            page.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1"),
            "the page scrolls sideways on a phone",
        )


if __name__ == "__main__":
    unittest.main()
