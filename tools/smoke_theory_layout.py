"""Check theory screens in mobile WebKit against a served publication.

Install Python Playwright and its WebKit browser, build and serve the site
as described in README.md, then run:
    python tools/smoke_theory_layout.py http://localhost:8000/site/
"""
import argparse

from playwright.sync_api import expect, sync_playwright


def check_width(rule, label):
    # A nested scroller or clipped cell can hide the bug from the outer page.
    overflows = rule.evaluate("""async rule => {
        await document.fonts.ready;
        await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
        const nodes = [document.documentElement, rule, ...rule.querySelectorAll(
            '.mx-wrap, .vt-wrap, .r-title, tbody td, tbody th, .theory-column')];
        return nodes.filter(node => node.clientWidth && node.scrollWidth > node.clientWidth)
            .map(node => [node.id || node.className || node.tagName,
                node.clientWidth, node.scrollWidth]);
    }""")
    assert not overflows, f"{label}: horizontal overflow (element, available, required): {overflows}"


def check_theory(browser, phone, url, width):
    context = browser.new_context(**{
        **phone, "viewport": {"width": width, "height": 760}, "reduced_motion": "reduce",
    })
    try:
        page = context.new_page()
        page.goto(url)
        frame = page.frame_locator("#frame.ready")
        rule = frame.locator("#rule")
        for course in ("irreg", "stative", "adjprep", "tenses", "q"):
            page.locator(f'.tile[data-k="{course}"]').click()
            frame.locator("#tabRule").click()
            if course == "irreg":
                frame.locator('.t-head[data-n="6"]').click()
                table = rule.locator(".vt")
                expect(table.locator('th[scope="col"] b')).to_have_text(["1-я", "2-я", "3-я"])
                row = table.locator("tr[data-i]").filter(has_text="понимать")
                expect(row.locator("td")).to_contain_text(["understand", "understood", "understood"])
                expect(row.get_by_role("button", name="Прослушать: understand, understood, understood")).to_be_visible()
                expect(table).to_contain_text("founded")
            elif course == "stative":
                comparison = rule.get_by_text("is having a seizure", exact=True).filter(visible=True)
                expect(comparison).to_be_visible()
                frame.locator(".t-head").nth(1).click()
                expect(rule.locator(".t-body")).to_contain_text("the window can be extended")
            elif course == "adjprep":
                expect(rule.locator(".r-title")).to_contain_text("Прилагательное")
            elif course == "tenses":
                rule.locator('.tc[data-id="fut-pc"]').click()
                expect(rule.locator(".td-name")).to_have_text("Future Perfect Continuous")
                expect(rule.locator(".td-form")).to_contain_text("will have been")
                rule.locator(".t-head").last.click()
                expect(rule.locator(".t-body")).to_be_visible()
            else:
                # At 320px the enlarged Questions heading allowed a one-pixel pan.
                rule.locator(".r-title").evaluate("title => title.style.fontSize = '60px'")
                rule.locator(".t-head").first.click()
            check_width(rule, f"{course} at {width}px")
            page.locator("#back").click()
            expect(page.locator("#course")).to_have_attribute("aria-hidden", "true")
    finally:
        context.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("url", help="URL of the catalog (/site/)")
    args = parser.parse_args()
    with sync_playwright() as playwright:
        browser = playwright.webkit.launch()
        for width in (320, 390, 430):
            check_theory(browser, playwright.devices["iPhone 13"], args.url, width)
            print(f"OK: theory at {width}px")
        browser.close()
