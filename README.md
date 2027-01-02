# Soccer

A one page website about soccer: why the game matters to me, Cristiano Ronaldo and Lionel Messi, and a few facts about it. There is nothing to install.

![The top of the page: a dark green pitch with faint chalk markings, a penalty area along the top edge and the centre circle behind the word SOCCER in tall condensed capitals, with a strip of stats along the bottom that starts with 973 career goals, 8 times Ballon d'Or, codified 1863, 5 World Cups for Brazil, 90 minutes.](docs/screenshot.png)

Try it at **[joshua-anojulu.github.io/Demo-Day-Project](https://joshua-anojulu.github.io/Demo-Day-Project/)**, or clone this repo and open `index.html`.

This is the oldest thing I have built. I wrote the first version in August 2024 at the All Star Code Summer Intensive, a summer program for learning to code, a few weeks after my first line of code. In May and June 2026 I rebuilt it from scratch, and I have changed things since. The picture shows it as it is now. [The 2024 one](#where-it-came-from) is at the bottom of this page, and both are in the commits.

The whole site is three files and 33 KB: `index.html`, `style.css`, `script.js`. No framework, no build step, no dependencies. The only things it loads from elsewhere are three fonts from Google.

## Two things I had got wrong

**The page did not work without JavaScript.** This README used to say that everything renders with JavaScript turned off. I opened the page in a headless browser with JavaScript disabled, and that was not true: three of the four sections stayed invisible, because they started at `opacity: 0` and waited for the script. My first fix was a `<noscript>` block. It helps nobody whose JavaScript is on while the script itself doesn't arrive, or breaks. So now the page hides nothing. `script.js` does, and only once it can show the sections again. The tests open the page with JavaScript off, without the script, and with a broken one, and check each time that everything is solid.

**The nav lied about where you were.** The scroll-spy marked a section when it entered the band across the middle of the screen, and never took the mark off again. Scroll to the bottom and press the back-to-top button: you were at the top again, and the menu still underlined the last section. It now keeps track of what is in the band and clears the mark when nothing is.

Neither of those is easy to see in the code. You find them by opening the page and using it, which is why `tests/test_browser.py` exists.

## The numbers about players

Ronaldo's goal count and Messi's Ballon d'Or count are typed into the HTML by hand, and both men are still playing. A number like that is wrong again a few weeks later, and nothing on the page used to say so.

Now it does. Each card prints "Last checked May 2026" under the number, which is when I last looked them up, and the facts list dates its sentence the same way. The number is old and the page says it is old. Ronaldo's stands in four places in `index.html`, and `tests/test_page.py` fails when one of them has another number.

A date doesn't make a number right. But it says for which day the number should be right, and anybody can look that day up. A number without a date claims to be right today.

## How it works

![The two player cards side by side: Cristiano Ronaldo with 973 career goals and Lionel Messi with 8 times Ballon d'Or, each number followed by the line Last checked May 2026, and a faint kit number behind the text of each card.](docs/players.png)

`index.html` holds the content, including both player numbers as they end up on the screen. `style.css` holds the design: the colours, type and spacing as custom properties at the top, Grid for the two sections that need columns, and `clamp()` so that the headings follow the width of the window. `script.js` is 129 lines and adds five things, all of them optional: the sections fading in, the two numbers counting up, the nav marking the section you are in, the back-to-top button, and the year in the footer.

The decisions that mattered:

- **The numbers live in the HTML.** The counter animates toward `data-count`, it never produces the value. If the script does not run, the number is already on the screen.
- **`IntersectionObserver`, not scroll maths.** The reveals, the counters and the nav highlight all come from observers, so nothing recalculates positions while you scroll. The back-to-top button is the one scroll listener, and it is passive.
- **A missing element breaks nothing else.** One missing id used to throw and take the rest of the file down with it, including the footer year. Now the script goes on without it.
- **The pitch markings and the ball are inline SVG.** They stay sharp at any size and cost no extra request. The markings are drawn by hand. The ball is computed: it is the front half of a real truncated icosahedron, seen straight onto one of its pentagons. The favicon is a third SVG, small enough to sit in the `<link>` tag.
- **Motion is optional.** Under `prefers-reduced-motion` the CSS turns the animations off, the ticker wraps instead of scrolling, and the script skips the counters and the smooth scroll.

The layout is built around the markings. Each section below the title opens with its name sitting on a thin chalk line, so a block of text has an edge to start from instead of floating in the middle of the green, and the facts sit on a slightly lighter band that gives the end of the page a floor. On a phone it becomes one column: the two cards stack and the facts list moves under the ball. I checked that at 390 px wide.

The page also prints. Three of the four sections fade in when you scroll to them, so the printout used to be mostly blank paper. Now they only ever hide on a screen. `@media print` swaps the colour tokens, and the whole page turns over to black on white.

## Tests

`tests/test_page.py` reads the three files and checks the parts that could break without anyone noticing. Standard library only, nothing to install:

```bash
python3 -m unittest discover -s tests
```

19 tests, well under a second. They check that every in-page link has a target it can reach, that each counter's `data-count` matches the number printed beside it, that each player's number is the same in every place it appears and has a date on the card, Ronaldo's in the facts list too, that the other facts haven't changed either, because they stand in the test a second time, that the ids and classes `script.js` reaches for are in the HTML and the ones it switches on are styled in the CSS, that the page loads nothing from elsewhere but the fonts, that nothing is hidden until the script can show it again, that the print rule and the static footer year are there, and the accessibility this page claims: every SVG hidden or named, every image with alt text, a description and a viewport. One test computes the ball again and compares every line with the drawing, because the first ball I drew had pentagons around the middle one instead of hexagons.

`tests/test_browser.py` opens the page in Chromium and uses it: 15 tests, about half a minute. They load it with JavaScript off, without the script, with a broken one, with reduced motion and as a printout, and check each time that every section and both cards are solid. Where the ticker stands still, in the last two, it has to be readable to the end. Without JavaScript everything also has to keep its size. They scroll and check that the nav marks the section you are looking at and clears the mark at the top, watch the counters run and land on the number in the HTML, press the back-to-top button, and check that on a phone everything stacks and nothing scrolls sideways. That is where both bugs above would have been caught. They need Playwright:

```bash
pip install playwright && playwright install chromium
python3 -m unittest discover -s tests
```

On a computer without Playwright those 15 skip themselves. On GitHub they may not: a skipped test looks like a passed one there, so `.github/workflows/check.yml` runs them in the Chrome that GitHub's machines come with, on every push to main and every pull request, and a missing browser fails the run.

What neither file does is say whether the page looks right. I check that by eye, in headless Chromium at 1280 px and 390 px wide, with JavaScript on and off.

## Running it

```bash
git clone https://github.com/Joshua-Anojulu/Demo-Day-Project.git
cd Demo-Day-Project
python3 -m http.server        # then open http://localhost:8000
```

Opening `index.html` directly works as well.

## What it does not do

- The two player numbers are typed by hand and dated May 2026. By now they are probably too low, and they stay that way until I look them up again.
- With JavaScript off the footer year falls back to 2026, the year of the rebuild.
- The fonts come from Google. Where that is blocked, the page falls back to the system fonts and looks plainer.
- It is dark only. No light theme and no switch, only the print styles.
- The stats ticker pauses when the pointer is on it, but there is no way to stop it from the keyboard. WCAG 2.2.2 asks for a control for anything that moves on its own for more than five seconds, so this does not pass. Turning on reduced motion in the operating system does stop it.
- The only browser it has been checked in is Chromium, at desktop and phone width. Safari and Firefox are untested.

## Where it came from

This is what I uploaded on 15 August 2024, at the end of the All Star Code Summer Intensive. Two files, 4 KB, and `<title>Document</title>`:

![The 2024 version: a white page with three links across the top, the word Soccer in a plain sans-serif font, a narrow column of centred text, and a bright yellow block starting underneath it.](docs/2024.png)

Below the nav every block was a `div` around one to three paragraphs, the layout was percentage margins and padding, and the part about Ronaldo and Messi was a single 197 word paragraph. The rebuild in 2026 kept the subject, rewrote the personal part and replaced the rest: semantic landmarks, a set of design tokens, a Grid layout, and the JavaScript the page still runs.
