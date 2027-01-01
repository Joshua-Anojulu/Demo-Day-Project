// ===== Motion preference =====
const prefersReducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

// ===== Scroll-reveal =====
// The page hides nothing by itself. The sections turn transparent here, once
// something watches them that can show them again. So when JavaScript is off,
// or this file doesn't arrive, or breaks, everything is simply there.
const revealElements = document.querySelectorAll(".reveal");

if (!prefersReducedMotion) {
    const revealObserver = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
            if (entry.isIntersecting) {
                entry.target.classList.add("visible");
                revealObserver.unobserve(entry.target);
            }
        });
    }, {
        threshold: 0.15
    });

    revealElements.forEach((el) => revealObserver.observe(el));
    document.documentElement.classList.add("reveals");
}

// ===== Animated stat counters =====
// HTML ships with the final value, so the numbers are correct even
// without JavaScript. With JS, they count up the first time they scroll
// into view (unless the visitor prefers reduced motion).
const statNumbers = document.querySelectorAll(".stat-number[data-count]");

function animateCount(el) {
    const target = parseInt(el.dataset.count, 10);
    const suffix = el.dataset.suffix || "";
    const duration = 1300;
    const start = performance.now();

    function frame(now) {
        const progress = Math.min((now - start) / duration, 1);
        const eased = 1 - Math.pow(1 - progress, 3); // ease-out cubic
        el.textContent = Math.round(eased * target) + suffix;
        if (progress < 1) {
            requestAnimationFrame(frame);
        }
    }

    requestAnimationFrame(frame);
}

if (!prefersReducedMotion && statNumbers.length > 0) {
    const statObserver = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
            if (entry.isIntersecting) {
                animateCount(entry.target);
                statObserver.unobserve(entry.target);
            }
        });
    }, {
        threshold: 0.6
    });

    statNumbers.forEach((el) => statObserver.observe(el));
}

// ===== Scroll-spy: highlight the section currently in view =====
const navLinks = document.querySelectorAll(".nav-links a");
const sections = [...navLinks]
    .map((link) => document.querySelector(link.getAttribute("href")))
    .filter(Boolean);

if (sections.length > 0) {
    // Keep the set of sections inside the band, so that the mark also comes
    // off again when the band holds none of them. Marking on the way in only
    // left the last section highlighted while you looked at the hero.
    const inBand = new Set();

    function markCurrent() {
        const current = sections.find((section) => inBand.has(section));
        navLinks.forEach((link) => {
            if (current && link.getAttribute("href") === "#" + current.id) {
                link.setAttribute("aria-current", "true");
            } else {
                link.removeAttribute("aria-current");
            }
        });
    }

    const spyObserver = new IntersectionObserver((entries) => {
        entries.forEach((entry) => {
            if (entry.isIntersecting) {
                inBand.add(entry.target);
            } else {
                inBand.delete(entry.target);
            }
        });
        markCurrent();
    }, {
        rootMargin: "-40% 0px -55% 0px"
    });

    sections.forEach((section) => spyObserver.observe(section));
}

// ===== Back-to-top button =====
// A block that reaches for one element checks for it first. One missing id
// used to throw and take the rest of the file down with it, including the year.
const backToTopBtn = document.getElementById("backToTop");

if (backToTopBtn) {
    window.addEventListener("scroll", () => {
        backToTopBtn.classList.toggle("show", window.scrollY > 400);
    }, { passive: true });

    backToTopBtn.addEventListener("click", () => {
        window.scrollTo({
            top: 0,
            behavior: prefersReducedMotion ? "auto" : "smooth"
        });
    });
}

// ===== Footer year =====
// The HTML carries the year of the last rebuild, so the footer reads
// correctly without JavaScript; this keeps it current when JS runs.
const yearSpan = document.getElementById("year");

if (yearSpan) {
    yearSpan.textContent = new Date().getFullYear();
}
