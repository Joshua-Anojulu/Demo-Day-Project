# Soccer

A one page website about soccer: why the game matters to me, two of its most famous players, and a few facts about it. It opens in any browser and there is nothing to install.

![The top of the page: a dark green pitch with faint chalk markings, the word SOCCER in tall condensed capitals, and a strip of stats along the bottom reading 992 career goals, 8 times Ballon d'Or, codified 1863, 5 World Cups for Brazil.](docs/screenshot.png)

Try it at **[joshua-anojulu.github.io/Demo-Day-Project](https://joshua-anojulu.github.io/Demo-Day-Project/)**, or clone this repo and open `index.html`.

This is the oldest thing I have built. I wrote the first version in August 2024 at the All Star Code Summer Intensive, a few weeks after my first line of code, and rebuilt it from scratch in May 2026. Both versions are in the history here, and the 2024 one is at the bottom of this page.

The whole site is three files and 27 KB: `index.html`, `style.css`, `script.js`. No framework, no build step, no dependencies. The only things it loads from elsewhere are three fonts from Google.

**One thing I had got wrong.** This README used to say that everything renders with JavaScript turned off. In December 2026 I opened the page in a headless browser with JavaScript disabled and that was not true: three of the four sections stayed invisible, because they start at `opacity: 0` and only the script ever made them visible. The fix is a `<noscript>` block in the head, and a test now fails if it goes missing.

## How it works

![The players section: two cards side by side, Cristiano Ronaldo with 992 career goals and Lionel Messi with 8 times Ballon d'Or, each card with a faint kit number behind the text.](docs/players.png)

`index.html` holds the content, including the final value of every number on the page. `style.css` holds the design: the colours, type and spacing as custom properties at the top, Grid for the two sections that need columns, and `clamp()` so the type follows the window instead of jumping at breakpoints. `script.js` is 110 lines and adds five things, all of them optional: the sections fading in, the two numbers counting up, the nav marking the section you are in, the back-to-top button, and the year in the footer.

The decisions that mattered:

- **The numbers live in the HTML.** The counter animates toward `data-count`, it never produces the value. If the script does not run, the right number is already on the screen.
- **`IntersectionObserver`, not scroll maths.** The reveals, the counters and the nav highlight all come from observers, so nothing recalculates positions while you scroll. The back-to-top button is the one scroll listener, and it is passive.
- **The pitch markings and the ball are inline SVG**, drawn by hand in the markup. They stay sharp at any size and cost no extra request.
- **Motion is optional.** Under `prefers-reduced-motion` the CSS turns the animations off, the ticker wraps instead of scrolling, and the script skips the counters and the smooth scroll.

On a phone it becomes one column: the two cards stack and the facts list moves under the ball. I checked that at 390 px wide.

## Tests

`tests/test_page.py` reads the three files and checks the parts that could break without anyone noticing. Standard library only, nothing to install:

```bash
python3 -m unittest discover -s tests
```

13 tests, well under a second. They check that every in-page link has a target it can reach, that each counter's `data-count` matches the number printed beside it, that Ronaldo's goal count is the same in all four places it appears, that the ids and classes `script.js` reaches for are still in the HTML and still styled in the CSS, that the `<noscript>` fallback and the static footer year are there, and the accessibility this page claims (every SVG hidden or named, every image with alt text, a description and a viewport). They run on every push and pull request through `.github/workflows/check.yml`.

What they do not do: they never open a browser. Nothing in CI checks that the page looks right, that the counters animate, or that the scroll-spy picks the right section. I check that by hand in headless Chromium at 1200 px and 390 px wide, with JavaScript on and off. That is how I found the bug above.

## Running it

```bash
git clone https://github.com/Joshua-Anojulu/Demo-Day-Project.git
cd Demo-Day-Project
python3 -m http.server        # then open http://localhost:8000
```

Opening `index.html` directly works as well.

## What it does not do

- The numbers about players are typed in by hand and go stale. I checked them on 31 December 2026 against [ESPN's goal tracker](https://www.espn.com/soccer/story/_/id/46751020/cristiano-ronaldo-goal-tracker-road-1000-career-goals): 992 goals in 1,351 games. Ronaldo is still playing, so the page says when the number was true.
- With JavaScript off the footer year falls back to 2026, the year of the rebuild.
- The fonts come from Google. Where that is blocked, the page falls back to the system fonts and looks plainer.
- It is dark only. No light theme, no switch.
- The only browser it has been checked in is Chromium, at desktop and phone width. Safari and Firefox are untested.

## Where it came from

This is what I uploaded on 15 August 2024, at the end of the All Star Code Summer Intensive. Two files, 4 KB, and `<title>Document</title>`:

![The 2024 version: a white page with three links across the top, the word Soccer in plain Arial, a narrow column of centred text, and a bright yellow block starting underneath it.](docs/2024.png)

Every element was a `div`, the layout was percentage margins, and the part about Ronaldo and Messi was a single 197 word paragraph. The rebuild in May 2026 kept the subject and the personal part and replaced the rest: semantic landmarks, a set of design tokens, a Grid layout, and the first JavaScript I had written for a page of my own.
