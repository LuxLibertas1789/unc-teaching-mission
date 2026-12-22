"""Check the project URL and saved HTML in Chrome with network access disabled."""

import re
from pathlib import Path

from playwright.sync_api import sync_playwright
from pypdf import PdfReader


def main() -> None:
    out = Path(".scratch/browser")
    out.mkdir(exist_ok=True, parents=True)
    with sync_playwright() as driver:
        browser = driver.chromium.launch(channel="chrome", headless=True)
        page = browser.new_page(viewport={"width": 1340, "height": 930})
        errors: list[str] = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.context.set_offline(True)
        homepage = Path("docs/index.html").resolve()
        new_page = Path("docs/report.html").resolve()
        page.goto(homepage.as_uri())
        assert (
            page.locator("main h1").first.inner_text()
            == "Is UNC falling behind on its teaching mission?"
        )
        assert page.locator(".old-well .well").is_visible()
        assert page.locator(".old-well [lang=la]").inner_text().lower() == "lux libertas"
        conclusion = page.locator(".conclusion h1, .conclusion h2").all_inner_texts()
        page.locator(".report").click()
        page.wait_for_url("**/report.html")
        assert page.locator("figure[data-chart]").count() == 8
        assert page.locator("header .identity").inner_text() == "2026 UNC Enrollment Growth Data"
        mark = page.locator('header .identity .well-mark[aria-hidden="true"]')
        assert mark.is_visible()
        favicon = page.locator('link[rel="icon"][type="image/svg+xml"]')
        assert favicon.evaluate("""async link => {
            const image = new Image(16, 16);
            image.src = link.href;
            await image.decode();
            return link.href.startsWith("data:image/svg+xml,") && image.naturalWidth > 0;
        }""")
        assert mark.evaluate("svg => getComputedStyle(svg).stroke") == "rgb(255, 255, 255)"
        assert (page.locator("#growth .kicker").text_content() or "").endswith("December 2026")
        canonical = page.locator('link[rel="canonical"]')
        origin = (canonical.get_attribute("href") if canonical.count() else None) or (
            "https://example.org/report/"
        )
        origin = origin.removesuffix("report.html")
        assert "Independent analysis" in page.locator("footer").inner_text()
        assert "No attribution is required" in page.locator("#license").inner_text()
        assert page.locator(".credit a").get_attribute("href") == "#license"
        assert page.locator('#license [rel="license"]').get_attribute("href") == (
            "https://creativecommons.org/publicdomain/zero/1.0/"
        )
        assert "CC BY-NC-SA 4.0" in page.locator("#license").inner_text()
        assert "Old Well" not in page.locator("#license").inner_text()
        assert page.evaluate("""async () => {
            await document.fonts.ready;
            return document.fonts.check('32px "Source Serif 4"') &&
                document.fonts.check('italic 32px "Source Serif 4"');
        }""")
        download_style = page.locator(".main-download").evaluate("""link => {
            const style = getComputedStyle(link);
            return [style.color, style.backgroundColor];
        }""")
        assert download_style == ["rgb(255, 255, 255)", "rgb(19, 41, 75)"]
        page.screenshot(path=out / "benchmark.png")
        for target in (
            "history",
            "population",
            "pace",
            "graduates",
            "readiness",
            "scenarios",
            "seats",
            "aligned",
            "same-fall",
            "conclusion",
            "sources",
        ):
            page.locator("#" + target).screenshot(path=out / (target + "-new.png"))
        assert "4.93%" in page.locator(".g-share .reading").inner_text()
        assert page.locator("#growth h1").text_content() == (
            "Has Carolina fallen behind? Was enrolling 5% of high school graduates the “historic norm”? Or is there more to the story?"
        )
        assert page.locator("#history h2").text_content() == (
            "Was 5% ever a historical norm? Not in the last 57 years."
        )
        assert page.locator("#history > h3:last-child").text_content() == (
            "What explains the rapid percentage increase in the 90s? A falling denominator."
        )
        assert page.locator(".rounding-result a").inner_text() == "6 of 57 years"
        assert page.locator(".rounding-result").text_content() == (
            "No year reached 5%. Only 6 of 57 years round up to 5%."
        )
        assert "1994, 1996, 1997, 1998, 2000 and 2001" in page.locator("#rounding").inner_text()
        assert "one possible explanation" in page.locator("#board-figure").inner_text()
        assert "High school graduates fell by 12.1%" in page.locator("#population h2").inner_text()
        assert (
            "fewer North Carolinians than in the ’80s."
            in page.locator("#population h3").inner_text()
        )
        assert "82,648 fewer" in page.locator("#population .story").inner_text()
        awards = page.locator(".g-awards")
        counts = awards.locator(".reading strong")
        assert counts.all_inner_texts() == ["57,014", "2,661", "4.67%"]
        # At 1985 the markers overlap. Both represent the same year under the pointer.
        point = awards.locator('[data-track="graduates"] [data-year="1985"]')
        point.scroll_into_view_if_needed()
        box = point.bounding_box()
        assert box
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2)
        assert counts.all_inner_texts() == ["67,245", "2,709", "4.03%"]
        awards.locator('[data-track="graduates"] [data-year="1994"]').hover()
        assert counts.all_inner_texts() == ["57,738", "2,761", "4.78%"]
        awards.locator('[data-track="residents"] [data-year="1997"]').hover()
        assert awards.locator(".yr").inner_text() == "1997"
        assert counts.all_inner_texts() == ["57,886", "2,853", "4.93%"]
        assert awards.locator('.point.active[data-year="1997"]').count() == 2
        awards.screenshot(path=out / "awards.png")
        counts.last.click()
        assert "2,853 in-state first-years ÷ 57,886" in page.locator("#evidence").inner_text()
        page.keyboard.press("Escape")
        awards.locator("input").press("End")
        assert counts.all_inner_texts() == ["75,010", "3,109", "4.14%"]
        awards.locator("input").press("Home")
        assert counts.all_inner_texts() == ["70,862", "2,735", "3.86%"]
        assert page.locator("#pace h2").inner_text() == (
            "Since 1997, Carolina’s in-state class has grown by nearly half."
        )
        assert (
            page.locator(".ratio-pair dt").last.inner_text()
            == "Graduates shown meeting NC College Readiness standards."
        )
        assert page.locator("#pace h3 b").inner_text() == "Yet, public HS diplomas nearly doubled."
        assert "How did the number of" in page.locator("#pace > h3:last-child").inner_text()
        assert page.locator("#sources #who-counts").count() == 1
        history = page.locator("#graduation-history")
        assert history.locator("input[type=range]").get_attribute("min") == "1991"
        assert history.locator("[data-track=early_proxy]").count() == 0
        assert history.locator(".reading strong").all_inner_texts() == ["65.5%", "—"]
        growth = page.locator("#seats #same-fall")
        assert (
            growth.locator("blockquote").inner_text()
            == "“We just have not kept pace with the state’s growth.”"
        )
        assert growth.locator(".attribution a").inner_text() == "Jim Blaine"
        assert growth.locator(".g-growth-trend").count() == 1
        assert page.locator("#pace .growth-table tbody td:last-child").all_inner_texts() == [
            "+46.4%",
            "+51.4%",
            "+98.1%",
        ]
        assert page.locator("#claims blockquote").count() == 3
        board = page.locator("#claims > #trustees-claim:last-child")
        board_words = board.locator("blockquote").text_content()
        assert board_words and board_words.startswith("“WHEREAS, in support of this resolution,")
        assert "the following: [...] To return to the University’s historic norm" in board_words
        assert board_words.endswith("North Carolina’s high school graduates”")
        quote_url = board.locator("a").first.get_attribute("href")
        assert quote_url and quote_url.endswith("Expanded-University-Enrollment-Growth_Final.pdf")
        # The motto and project links go straight to their destinations. Report citations
        # still work as ordinary links and appear in their respective dialogs.
        assert page.locator(".study-links a").count() == 4
        assert (
            page.locator(".study-links a[data-evidence], .old-well a[data-evidence]").count() == 0
        )
        assert page.evaluate("""
            () => {
              const {notes, references} = JSON.parse(document.querySelector("#source-notes").textContent);
              const links = document.querySelectorAll('main a[href^="https://"]:not(.licence a, .old-well a, .study-links a)');
              return links.length > 250 && [...links].every(a =>
                notes[a.dataset.evidence]?.sources.some(id => references[id].url === a.getAttribute("href")));
            }
        """)
        dialog = page.locator("#evidence")
        changed = page.locator("#graduation-standards a")
        assert changed.inner_text() == "changed"
        changed.press("Enter")
        assert dialog.is_visible()
        assert "85.6% by spring 2015" in dialog.inner_text()
        assert "3.3 percentage points" in dialog.inner_text()
        assert "21 to 22 credits" in dialog.inner_text()
        assert dialog.locator(".policy-change a").count() == 8
        assert "Competency tests" not in page.locator("main").inner_text()
        page.keyboard.press("Escape")
        assert changed.evaluate("el => el === document.activeElement")
        page.locator(".denominator-note a").click()
        assert dialog.is_visible() and "Exit exams" in dialog.inner_text()
        page.keyboard.press("Escape")
        motto = page.locator(".old-well")
        drawing = motto.get_by_role(
            "img",
            name="The Old Well at Chapel Hill viewed from the entrance ramp",
        )
        assert drawing.is_visible()
        for feature in ("#copper-dome", "#colonnade", "#well-ramp", "#fountain"):
            assert drawing.locator(f"{feature} path").count() > 0
        assert drawing.locator("#dogwoods, #embracing-oak").count() == 0
        assert drawing.locator("g").first.get_attribute("stroke") == "#4B9CD3"
        assert drawing.evaluate("""svg => {
            const bounds = svg.getBBox(), frame = svg.viewBox.baseVal;
            return bounds.x > frame.x && bounds.x + bounds.width < frame.x + frame.width &&
                   bounds.y > frame.y && bounds.y + bounds.height < frame.y + frame.height;
        }""")
        assert motto.locator("[lang=la]").inner_text().lower() == "lux libertas"
        assert motto.locator("a").get_attribute("href") == "https://www.unc.edu/about/mission/"
        closing = page.locator("#conclusion")
        assert closing.locator("table").count() == 0
        assert closing.locator("h2, h3").all_inner_texts() == conclusion
        assert not closing.locator("p").count()
        page.locator('#growth [data-evidence="RES2"]').first.click()
        assert "additional in-state first-years" in dialog.inner_text()
        page.keyboard.press("Escape")
        page.locator('#pace-math [data-evidence="plans"]').click()
        assert "4,444 ÷ 134,005" in dialog.inner_text()
        page.keyboard.press("Escape")
        speaker = page.locator('#claims a[data-evidence="JANBOT"]')
        speaker.press("Enter")
        assert dialog.is_visible() and "Lee Roberts" in dialog.inner_text()
        assert dialog.locator(".references a").first.get_attribute("href") == speaker.get_attribute(
            "href"
        )
        assert dialog.locator("iframe").count() == 0
        assert "Watch on YouTube at 1:19:02" in dialog.inner_text()
        page.keyboard.press("Escape")
        assert not dialog.is_visible() and speaker.evaluate("el => el === document.activeElement")
        readiness = page.locator("#readiness")
        assert readiness.locator("tbody td").all_inner_texts() == ["53,000", "58%", "39,000", "42%"]
        readiness.locator("tbody td button").first.click()
        assert "69,000" in dialog.inner_text() and "ACT total" in dialog.inner_text()
        assert dialog.locator(".references a").count() == 2
        page.keyboard.press("Escape")
        comparison = page.locator("#denominators")
        assert comparison.locator("dd strong").all_inner_texts() == ["3.56%", "≈ 6.92%"]
        comparison.locator("dd strong button").last.click()
        assert "102,946" in dialog.inner_text() and "53,000" in dialog.inner_text()
        assert "103,927" in dialog.inner_text() and "3.53%" in dialog.inner_text()
        page.keyboard.press("Escape")
        page.locator('#history td [data-evidence="pct_graduates:1997"]').click()
        assert "2,853 in-state first-years ÷ 57,886" in dialog.inner_text()
        dialog.locator("summary").click()
        files = dialog.locator(".files")
        for path in ("data/raw/wiche-2008.txt", "data/records/entrants.csv", "analysis.py"):
            assert path in files.inner_text()
        if canonical.count():
            assert files.locator('a[href*="data/raw/wiche-2008.txt"]').is_visible()
            assert files.locator('a[href*="data/records/entrants.csv"]').is_visible()
            assert files.locator('a[href*="analysis.py#L"]').is_visible()
        else:
            assert not files.locator("a").count()
        dialog.locator("button").click()
        assert page.locator(".seat-counts, #seat-comparison, #seat-math").count() == 0
        pace_result = page.locator("#aligned + .pace-result")
        assert pace_result.locator("h3").inner_text() == "In 2026, UNC passed its 1997 pace."
        assert "3.02" in pace_result.inner_text() and "3.08" in pace_result.inner_text()
        at_2017 = ["3.56%", "4.72%", "3.34%", "3.25%", "6.92%"]
        assert page.locator(".g-fixed .reading strong").all_inner_texts() == [
            "—",
            "5.02%",
            "3.56%",
            "3.46%",
            "7.36%",
        ]
        assert page.locator("#history thead th").all_inner_texts() == [
            "North Carolina",
            "1997",
            "2023",
            "2025",
        ]
        assert page.locator("#history tbody tr:last-child > *").all_inner_texts() == [
            "UNC per 100 graduates",
            "4.93%",
            "3.47%",
            "3.64%",
        ]
        assert page.locator(".g-share line.rule").count() == 4
        assert page.locator(".g-share text.rule-label").all_text_contents() == [
            "Trustees’ 5% “historical norm”",
            "1970s avg. 3.66%",
            "1980s avg. 3.98%",
            "1990s avg. 4.50%",
        ]
        bars = page.locator(".g-diploma-history")
        assert bars.locator(".diploma-bar").count() == 57
        stack_values = bars.locator(".reading strong")
        assert stack_values.all_inner_texts() == ["57,886", "30,490", "88,376", "65.5%"]
        assert "NCES estimate" in bars.locator(".reading").inner_text()
        bars.locator("input").press("Home")
        assert stack_values.all_inner_texts() == ["67,264", "30,906", "98,170", "68.5%"]
        assert "HS diplomas per earlier ninth grader" in bars.locator(".reading").inner_text()
        bars.locator("input").press("End")
        assert stack_values.all_inner_texts() == ["114,694", "15,937", "130,631", "87.8%"]
        assert "DPI four-year rate" in bars.locator(".reading").inner_text()
        assert bars.locator(".active").get_attribute("data-year") == "2025"
        bars.locator('[data-year="1997"] .awarded').click()
        assert bars.locator(".yr").inner_text() == "1997"
        scenario = page.locator(".scenario-table")
        assert scenario.locator("tbody tr").count() == 4
        assert scenario.locator(".scenario-label > :first-child").all_inner_texts() == [
            "1997 rate",
            "2017 rate",
            "2026 rate",
            "2017 college ready rate",
        ]
        assert scenario.locator(".scenario-rate").all_inner_texts() == [
            "61.3%",
            "86.5%",
            "89.0%",
            "41.8%",
        ]
        assert scenario.locator("td.scenario-highlight").all_inner_texts() == ["5.02%"]
        assert scenario.locator("td.scenario-exhibit").all_inner_texts() == ["7.36%"]
        assert page.locator(".scenario-table + .scenario-insight").is_visible()
        assert page.locator(".scenario-insight h3").inner_text() == (
            "In terms of NC College-ready graduates, UNC was already above 5% in 2026."
        )
        assert "about 7.36% of that group’s size" in page.locator(".scenario-insight").inner_text()
        assert scenario.locator("thead small").all_inner_texts() == [
            "2,853 at UNC",
            "4,299 at UNC",
        ]
        assert scenario.locator("tbody td").all_inner_texts() == [
            "57,886",
            "4.93%",
            "85,679",
            "5.02%",
            "81,629",
            "3.50%",
            "120,821",
            "3.56%",
            "83,988",
            "3.40%",
            "124,313",
            "3.46%",
            "39,464",
            "7.23%",
            "58,412",
            "7.36%",
        ]
        scenario.locator(".scenario-exhibit button").click()
        assert "58,412" in dialog.inner_text() and "7.36%" in dialog.inner_text()
        page.keyboard.press("Escape")
        # Read both rendered charts at every shared year, including the years outside the table.
        discrepancies = page.evaluate("""() => {
            const slider = document.querySelector('.g-share input[type=range]');
            const errors = [];
            for(let y = 1969; y <= 2025; y++) {
                slider.value = String(y);
                slider.dispatchEvent(new Event('input'));
                const read = name => {
                    const chart = document.querySelector('.g-' + name);
                    const observed = chart.querySelector('[data-field=pct_graduates]');
                    return [chart.querySelector('.yr').textContent,
                            observed.querySelector('strong').textContent,
                            observed.querySelector('.formula').textContent].join(' ');
                };
                if(read('share') !== read('fixed')) errors.push(y);
            }
            return errors;
        }""")
        assert not discrepancies, discrepancies
        page.locator(".g-share input").press("End")
        assert "3.64%" in page.locator(".g-share .reading").inner_text()
        assert page.locator(".g-share .peak-label").text_content() == "1997 · 4.93%"
        fixed = page.locator(".g-fixed")
        patterns = fixed.locator(".track").evaluate_all(
            "tracks => tracks.map(p => getComputedStyle(p).strokeDasharray)"
        )
        assert patterns[0] != "none"
        assert patterns[1] not in ("none", patterns[0])
        assert patterns[2:] == ["none"] * 3
        year = fixed.locator("input[type=range]")
        values = fixed.locator(".reading strong:visible")
        assert values.all_inner_texts() == ["3.64%", "4.77%", "3.38%", "3.29%", "6.99%"]
        fixed.locator('[data-pick-year="1997"]').click()
        assert values.all_inner_texts() == ["4.93%", "4.93%", "3.50%", "3.40%", "7.23%"]
        assert page.locator(".g-share .yr").inner_text() == "Fall 1997"
        observed = fixed.locator("[data-toggle=pct_graduates]")
        observed.uncheck()
        assert values.all_inner_texts() == ["4.93%", "3.50%", "3.40%", "7.23%"]
        assert not fixed.locator("[data-track=pct_graduates]").is_visible()
        observed.check()
        fixed.locator('[data-pick-year="2017"]').click()
        assert values.all_inner_texts() == at_2017
        assert page.locator(".g-share .yr").inner_text() == "Fall 2017"
        fixed.locator("[data-field=pct_modeled_grads_2017] button").click()
        assert "86.5%" in dialog.inner_text() and "109,628" in dialog.inner_text()
        page.keyboard.press("Escape")
        fixed.locator('[data-pick-year="2026"]').click()
        assert year.input_value() == "2026"
        assert "No annual diploma count" in fixed.locator(".reading").inner_text()
        assert values.all_inner_texts() == ["—", "5.02%", "3.56%", "3.46%", "7.36%"]
        fixed.locator("[data-field=pct_modeled_gpa_act_2017] button").click()
        assert "126,737" in dialog.inner_text() and "fall 2013" in dialog.inner_text()
        assert "139,678" in dialog.inner_text() and "58,412" in dialog.inner_text()
        assert "124,313" not in dialog.inner_text() and "7.36%" in dialog.inner_text()
        page.keyboard.press("Escape")
        fixed.locator('[data-pick-year="2025"]').click()
        assert values.all_inner_texts() == ["3.64%", "4.77%", "3.38%", "3.29%", "6.99%"]
        assert page.locator(".g-share .reading strong").inner_text() == "3.64%"
        aligned = page.locator(".g-aligned")
        assert aligned.locator("text.rule-label").all_text_contents() == [
            "2020s avg. 2.95",
            "1990s avg. 2.91",
            "Overall 2.71",
        ]
        assert aligned.locator("line.rule").evaluate_all(
            "lines => lines.length === 3 && lines.every(l => getComputedStyle(l).strokeDasharray !== 'none')"
        )
        assert aligned.locator("strong").inner_text() == "3.08"
        assert "139,678 ninth graders in fall 2022" in aligned.locator(".reading").inner_text()
        aligned.locator("input").press("Home")
        assert aligned.locator("strong").inner_text() == "2.00"
        assert "98,170 ninth graders in fall 1965" in aligned.locator(".reading").inner_text()
        aligned.locator("input").press("End")
        assert "67.3%" in page.locator(".g-growth-trend .reading").inner_text()
        page.locator(".g-growth-trend input").press("Home")
        assert "2,496" in page.locator(".g-growth-trend .reading").inner_text()
        assert "102,688" in page.locator(".g-growth-trend .reading").inner_text()
        page.pdf(path=out / "benchmark.pdf", print_background=True, prefer_css_page_size=True)
        printed = PdfReader(out / "benchmark.pdf").pages
        reference_pages = PdfReader("docs/brief.pdf").pages
        assert len(printed) == len(reference_pages) == page.locator(".print .sheet").count()
        for current, reference in zip(printed, reference_pages, strict=True):
            current_text = current.extract_text()
            for number in set(
                re.findall(r"\b\d{1,3}(?:,\d{3})+(?!\d)|\b\d+\.\d+%", reference.extract_text())
            ):
                assert number in current_text, number
        print("Benchmark PDF pages", len(printed))
        page.locator("#annual summary").click()
        for width in [1440, 1060, 930, 800, 775, 761, 760, 650, 420, 375, 320]:
            page.set_viewport_size({"width": width, "height": 875})
            assert page.evaluate("document.documentElement.scrollWidth") <= width, width
            assert motto.evaluate("""figure => {
                const well = figure.querySelector("svg").getBoundingClientRect();
                const caption = figure.querySelector("figcaption").getBoundingClientRect();
                return caption.top >= well.bottom - 1 &&
                    Math.abs(caption.left + caption.width / 2 - well.left - well.width / 2) < 1;
            }"""), width
            assert readiness.locator("table").evaluate(
                "table => table.clientWidth <= table.parentElement.clientWidth + 1"
            ), width
            assert comparison.evaluate("el => el.scrollWidth <= el.clientWidth + 1"), width
            assert awards.evaluate("""el => {
                const table = el.querySelector("table").getBoundingClientRect();
                const ratio = el.querySelector("[data-field=pct_graduates]").getBoundingClientRect();
                return el.scrollWidth <= el.clientWidth + 1 && ratio.top >= table.bottom - 1;
            }"""), width
            assert page.locator("#claims").evaluate("""group => {
                const [lee, magnus, board] = [...group.children].map(el=>el.getBoundingClientRect());
                const box = group.getBoundingClientRect();
                const full = Math.abs(board.width-box.width)<1 && Math.abs(board.left-box.left)<1;
                const above = Math.max(lee.bottom,magnus.bottom) < board.top;
                const paired = lee.top===magnus.top && lee.right < magnus.left;
                return full && above && (matchMedia("(max-width:920px)").matches
                    ? lee.bottom < magnus.top : paired);
            }"""), width
            assert page.locator("#history .comparison").evaluate(
                "table => table.clientWidth <= table.parentElement.clientWidth + 1"
            ), width
            assert pace_result.evaluate("el => el.scrollWidth <= el.clientWidth + 1"), width
            assert scenario.evaluate(
                "table => table.clientWidth <= table.parentElement.clientWidth + 1"
            ), width
            # Rates stay beside their labels on desktop and stack below them on phones.
            assert scenario.evaluate("""table => {
                const rates = [...table.querySelectorAll(".scenario-rate")];
                const stacked = matchMedia("(max-width: 760px)").matches;
                const edge = rates[0].getBoundingClientRect().right;
                return rates.every(rate => {
                    const label = rate.previousElementSibling.getBoundingClientRect();
                    const value = rate.getBoundingClientRect();
                    if (value.right > rate.closest("th").getBoundingClientRect().right + 1) return false;
                    if (stacked) return value.top >= label.bottom - 1 && Math.abs(value.left - label.left) < 1;
                    return Math.abs(value.top - label.top) < 1 && value.left > label.right
                        && Math.abs(value.right - edge) < 1;
                });
            }"""), width
            assert scenario.locator("tbody tr:first-child td:last-child").evaluate(
                "cell => getComputedStyle(cell).backgroundColor === 'rgb(191, 237, 207)'"
            ), width
            assert closing.evaluate("el => el.scrollWidth <= el.clientWidth + 1"), width
            assert aligned.evaluate("el => el.clientWidth === el.closest('#seats').clientWidth")
            assert page.locator("#pace .growth-table").evaluate(
                "table => table.clientWidth <= table.parentElement.clientWidth + 1"
            ), width
            # The two decade averages differ by just four hundredths. Keep their
            # labels clear of the annual series at both desktop and mobile sizes.
            collisions = aligned.evaluate("""el => {
                const path = el.querySelector("path.track");
                const labels = [...el.querySelectorAll("text.rule-label")];
                const length = path.getTotalLength();
                const points = Array.from({length:Math.ceil(length)}, (_,i) => path.getPointAtLength(i));
                return labels.filter(label => {
                    const {x,y,width,height} = label.getBBox();
                    return points.some(p => p.x >= x && p.x <= x+width && p.y >= y && p.y <= y+height);
                }).map(t => t.textContent);
            }""")
            assert not collisions, (width, collisions)
            assert page.locator(".g-share").evaluate("""chart => {
                const label = chart.querySelector(".peak-label").getBBox();
                const goal = chart.querySelector("line.rule").y1.baseVal.value;
                const limit = Math.min(...[...chart.querySelectorAll(".grid")].map(g=>g.y1.baseVal.value));
                return label.y > limit && label.y + label.height < goal;
            }"""), width
            if width == 775:
                scenario.screenshot(path=out / "scenario-775.png")
            if width == 375:
                awards.locator('[data-track="graduates"] [data-year="1996"]').click()
                assert counts.all_inner_texts() == ["57,014", "2,661", "4.67%"]
                awards.screenshot(path=out / "mobile-awards.png")
                aligned.screenshot(path=out / "mobile-aligned.png")
                scenario.screenshot(path=out / "mobile-table.png")
                for name in [
                    "growth",
                    "history",
                    "population",
                    "pace",
                    "graduates",
                    "readiness",
                    "scenarios",
                    "seats",
                    "same-fall",
                    "conclusion",
                ]:
                    page.locator("#" + name).screenshot(path=out / ("mobile-" + name + ".png"))
            if width == 320:
                # Wide system fonts must only scroll inside the comparison table.
                enlarged = page.add_style_tag(content="#pace .growth-table {font-size: 20px}")
                assert page.evaluate("document.documentElement.scrollWidth") <= width
                enlarged.evaluate("style => style.remove()")
        page.set_viewport_size({"width": 1340, "height": 930})
        page.route(origin, lambda route: route.fulfill(path=homepage))
        page.route(origin + "report.html", lambda route: route.fulfill(path=new_page))
        # Test the hosted player without contacting YouTube from CI.
        player = "https://www.youtube-nocookie.com/embed/"
        page.route(player + "**", lambda route: route.fulfill(body="<p>Recording</p>"))
        api = """
            window.YT = {Player: class {
              constructor(frame, {events}) {
                this.destroy = () => frame.remove();
                frame.addEventListener("blocked", () => events.onError({data: 101, target: this}));
                frame.dataset.ready = "true";
              }
            }};
            window.onYouTubeIframeAPIReady();
        """
        page.route(
            "https://www.youtube.com/iframe_api",
            lambda route: route.fulfill(content_type="text/javascript", body=api),
        )
        page.goto(origin)
        assert page.locator(".main-download").evaluate("a=>a.href") == origin + "summary.pdf"
        assert page.locator('[download="brief.pdf"]').evaluate("a=>a.href") == origin + "brief.pdf"
        page.locator("header a[href='report.html']").click()
        page.wait_for_url(origin + "report.html")
        assert page.locator(".main-download").get_attribute("href") == origin + "brief.pdf"
        frames = dialog.locator(".references iframe")
        assert frames.count() == 0
        speaker.press("Enter")
        assert frames.is_visible()
        assert (frames.get_attribute("src") or "").startswith(player + "ZH3thPzhWe4?start=4742&")
        assert "Lee Roberts" in (frames.get_attribute("title") or "")
        original = speaker.get_attribute("href")
        assert dialog.locator(".references a").get_attribute("href") == original
        dialog.locator('iframe[data-ready="true"]').dispatch_event("blocked")
        assert frames.count() == 0
        assert "Watch on YouTube at 1:19:02" in dialog.inner_text()
        assert dialog.locator(".watch-clip").get_attribute("href") == original
        page.keyboard.press("Escape")
        page.locator('#claims a[data-evidence="FC1026"]').click()
        assert frames.count() == 0
        dialog.locator("button").click()
        page.set_viewport_size({"width": 320, "height": 640})
        for key, starts in {
            "HOMEGRADS": [13481],
            "HOMECOUNT": [13503],
            "HOMESCHOOL": [13503],
            "board": [13481, 13503],
        }.items():
            page.locator(f'#board-figure a[data-evidence="{key}"]').click()
            assert frames.count() == len(starts)
            for index, start in enumerate(starts):
                frame = frames.nth(index)
                expected = player + f"ZH6fJWlZWSI?start={start}&playsinline=1&"
                assert (frame.get_attribute("src") or "").startswith(expected)
                assert frame.evaluate("el => el.clientWidth >= 200 && el.clientHeight >= 200")
            assert dialog.evaluate("el => el.scrollWidth <= el.clientWidth")
            dialog.locator("button").click()
            frames.first.wait_for(state="detached")
        page.set_viewport_size({"width": 1340, "height": 930})
        with page.expect_download() as home_copy:
            page.locator("#offline").click()
        new_copy = out / "unc-enrollment.html"
        home_copy.value.save_as(new_copy)
        page.goto(new_copy.resolve().as_uri() + "#graduation-standards")
        assert dialog.is_visible() and "Temporary pandemic rules" in dialog.inner_text()
        page.keyboard.press("Escape")
        with page.expect_download() as download:
            page.locator(".main-download").click()
        assert download.value.path().read_bytes() == Path("docs/brief.pdf").read_bytes()
        page.set_viewport_size({"width": 320, "height": 640})
        changed.click()
        assert dialog.evaluate("el => el.scrollWidth <= el.clientWidth")
        assert dialog.locator(".policy-change").count() == 8
        page.keyboard.press("Escape")
        page.locator(".g-share input[type=range]").press("End")
        page.locator(".g-share .evidence-value").click()
        assert "4,177 in-state first-years ÷ 114,694" in dialog.inner_text()
        assert dialog.evaluate("el => el.scrollWidth <= el.clientWidth")
        with page.expect_download() as annual:
            dialog.locator('a[download="annual.csv"]').click()
        assert annual.value.path().read_bytes() == Path("docs/annual.csv").read_bytes()
        page.keyboard.press("Escape")
        page.set_viewport_size({"width": 1340, "height": 930})
        page.goto(Path("docs/ninth-grade.html").resolve().as_uri())
        page.evaluate("window.scrollTo(0,0)")
        page.screenshot(path=out / "hero.png")
        page.locator("#growth").screenshot(path=out / "opening.png")
        assert page.locator("#growth + #history").count() == 1
        assert page.locator(".history-columns i").count() == 58
        assert page.locator(".history-mean b").inner_text() == "2.71"
        puzzle = page.locator(".puzzle").inner_text()
        assert "In both 1997 and 2025, UNC enrolled" in puzzle and "58-year average" in puzzle
        assert "4.93 to 3.64" in puzzle
        history_year = page.locator("#history-year")
        history_year.press("Home")
        assert page.locator("#history-rate").inner_text() == "2.00 per 100"
        assert (
            "98,170 public ninth graders in fall 1965"
            in page.locator("#history-counts").inner_text()
        )
        page.locator('.history-columns [data-year="1976"]').click()
        assert (
            "101,032 public ninth graders in fall 1972"
            in page.locator("#history-counts").inner_text()
        )
        assert page.locator("#history-rate").inner_text() == "2.43 per 100"
        page.locator('.history-columns [data-year="1997"]').click()
        assert page.locator("#history-rate").inner_text() == "3.02 per 100"
        assert "94,369" in page.locator("#history-counts").inner_text()
        history_year.press("End")
        assert "139,678" in page.locator("#history-counts").inner_text()
        page.locator('nav a[href="#statements"]').click()
        assert "mid-1990s" in page.locator("#resolution").inner_text()
        assert "rallying cry" in page.locator("#provost").inner_text()
        page.locator("#resolution").screenshot(path=out / "resolution.png")
        page.locator("#allison").screenshot(path=out / "1985.png")
        page.locator("#model").screenshot(path=out / "model.png")
        page.locator("#meeting .meeting-highlights").screenshot(path=out / "meeting.png")
        page.locator("#guide-speaker").select_option(label="Kristin Baker")
        assert page.locator(".passage:visible").count() == 1
        page.locator("#guide-quotes").check()
        assert page.locator("#clip-BAKER").is_visible()
        page.locator("#guide-reset").click()
        page.locator("#guide-query").fill("1985")
        assert page.locator("#clip-ALLISON").is_visible()
        assert not page.locator("#clip-BED27").is_visible()
        page.locator('a[href="#clip-BED27"]').first.click()
        page.locator("#clip-BED27").wait_for(state="visible")
        assert page.locator("#guide-query").input_value() == ""
        page.locator("#guide-reset").click()
        page.locator("#more-statements summary").click()
        assert "Jan. 22, 2025" in page.locator("#more-statements").inner_text()
        page.locator(".screen .g-ratios").screenshot(path=out / "ratios.png")
        for name in ("headcount", "pace", "targets"):
            page.locator(".screen .g-" + name).screenshot(path=out / (name + ".png"))
        stack = page.locator("#class-size")
        slider = stack.locator("input[type=range]")
        stack.screenshot(path=out / "stack.png")
        page.locator('nav a[href="#requirements"]').click()
        assert page.locator("#requirements + #investment").count() == 1
        assert "83.6%" in page.locator("#requirements").inner_text()
        page.locator("#requirements").screenshot(path=out / "requirements.png")
        page.locator("#benchmarks").screenshot(path=out / "benchmarks.png")
        assert stack.locator(".stack-whole .unc").count() == 0
        assert stack.locator(".stack-zoom .unc:visible").count() == 58
        assert stack.locator(".key-complete strong").inner_text() == "80.28%"
        page.locator("#stack-year").select_option("1997")
        assert stack.locator(".key-unc strong").inner_text() == "3.02%"
        slider.press("Home")
        assert page.locator("#stack-year").input_value() == "1969"
        assert stack.locator(".key-complete strong").inner_text() == "68.52%"
        page.locator("#stack-year").select_option("1975")
        slider.press("ArrowRight")
        assert page.locator("#stack-year").input_value() == "1976"
        assert stack.locator("#stack-total").inner_text() == "101,032"
        slider.press("End")
        assert stack.locator("#stack-date").inner_text() == "Fall 2022"
        assert stack.locator(".key-gap strong").inner_text() == "—"
        assert stack.locator(".key-unc strong").inner_text() == "3.08%"
        assert "unavailable" in stack.locator(".stack-sum").inner_text()
        slider.press("ArrowLeft")
        assert stack.locator(".key-gap strong").inner_text() == "19.72%"
        page.locator("#stack-expand").click()
        page.locator("#stack-dialog[open]").wait_for()
        page.screenshot(path=out / "fullscreen.png")
        page.locator("#stack-mode").select_option("cohort")
        slider.press("End")
        assert page.locator("#stack-year").input_value() == "2026"
        assert stack.locator(".key-gap strong").inner_text() == "11.00%"
        assert stack.locator(".key-unc strong").inner_text() == "3.39%"
        assert stack.locator(".key-complete b").inner_text() == "112,781"
        assert "89.0%" in stack.locator(".stack-sum").inner_text()
        page.screenshot(path=out / "tracked.png")
        page.locator("#stack-year").select_option("2009")
        assert "71.8%" in stack.locator(".stack-sum").inner_text()
        assert stack.locator(".key-complete strong").inner_text() == "71.74%"
        slider.press("ArrowRight")
        assert page.locator("#stack-year").input_value() == "2013"
        slider.press("End")
        page.keyboard.press("Escape")
        page.locator(".stack-home .stack").wait_for()
        page.locator("#stack-mode").select_option("grade9")
        assert page.locator("#stack-year").input_value() == "2026"
        page.pdf(path=out / "brief.pdf", print_background=True, prefer_css_page_size=True)
        page.locator(".screen .g-ratios input[type=range]").press("End")
        assert "3.08%" in page.locator(".screen .g-ratios .reading").inner_text()
        page.locator(".screen .g-ratios [data-toggle=pct_grade9]").uncheck()
        assert not page.locator(".screen .g-ratios [data-field=pct_grade9]").is_visible()
        page.locator("#calculator select").first.select_option("1996")
        assert "2,661" in page.locator("#calculator").inner_text()
        page.locator(".screen .g-diplomas input").press("Home")
        assert "1,967" in page.locator(".screen .g-entrants .reading").inner_text()
        chart = page.locator("#graduation-history")
        rate_year = chart.locator("input[type=range]")
        ratio = chart.locator("[data-field=early_proxy]")
        official = chart.locator("[data-field=rate]")
        rate_year.press("Home")
        assert "68.5%" in ratio.inner_text() and "67,264 ÷ 98,170 (fall 1965)" in ratio.inner_text()
        assert "First reported in 2006" in official.inner_text()
        assert "First reported in 2006" in (rate_year.get_attribute("aria-valuetext") or "")
        chart.locator("[data-toggle=rate]").uncheck()
        assert not official.is_visible() and not chart.locator("[data-track=rate]").is_visible()
        chart.locator("[data-toggle=rate]").check()
        rate_year.press("End")
        assert "Through 1990" in ratio.inner_text() and "89.0%" in official.inner_text()
        assert "126,720" in page.locator(".screen .g-classes .reading").inner_text()
        rate_year.press("ArrowLeft")
        assert "87.8%" in official.inner_text()
        rate_year.fill("1997")
        assert "65.5%" in chart.locator("[data-field=afgr]").inner_text()
        rate_year.fill("2025")
        page.locator("#graduates").screenshot(path=out / "graduation.png")
        page.locator(".g-headcount input").press("End")
        assert "132,824" in page.locator(".g-headcount .reading").inner_text()
        page.locator(".g-pace input").press("Home")
        assert "102,688" in page.locator(".g-headcount .reading").inner_text()
        page.locator(".g-pace input").press("End")
        assert "+120.2%" in page.locator(".g-pace .reading").inner_text()
        assert "4.47%" in page.locator(".g-targets .reading").inner_text()
        page.locator(".g-targets input").press("End")
        assert "4.04%" in page.locator(".g-targets .reading").inner_text()
        assert "No board range" in page.locator(".g-targets .reading").inner_text()
        # Simulate the Pages origin without depending on a previous public deployment.
        published = origin + "ninth-grade.html"
        if canonical.count():
            assert canonical.get_attribute("href") == published
        local_pdf = page.locator(".main-download").get_attribute("href")
        assert local_pdf and local_pdf.startswith("data:application/pdf;base64,")
        page.route(published, lambda route: route.fulfill(path="docs/ninth-grade.html"))
        page.goto(published)
        assert page.locator(".main-download").get_attribute("href") == origin + "ninth-grade.pdf"
        assert page.locator("#copy-link").is_visible()
        with page.expect_download() as saved:
            page.locator("#offline").click()
        clone = out / "saved.html"
        saved.value.save_as(clone)
        assert saved.value.suggested_filename == "ninth-grade.html"
        page.goto(clone.resolve().as_uri())
        assert page.locator(".main-download").get_attribute("href") == local_pdf
        assert not page.locator("#copy-link").is_visible()
        assert "4.47%" in page.locator(".g-targets .reading").inner_text()
        assert page.locator("figure[data-chart]").count() == 11
        with page.expect_download() as paper:
            page.locator(".main-download").click()
        exported = out / "download.pdf"
        paper.value.save_as(exported)
        assert exported.read_bytes() == Path("docs/ninth-grade.pdf").read_bytes()
        page.locator("#more-statements summary").click()
        overflows = []
        for width in [1440, 1060, 930, 800, 650, 420, 375, 320]:
            page.set_viewport_size({"width": width, "height": 875})
            if page.evaluate("document.documentElement.scrollWidth") > width:
                overflows.append(width)
            if width == 375:
                page.evaluate("window.scrollTo(0,0)")
                page.screenshot(path=out / "phone.png")
                page.locator("#growth").screenshot(path=out / "phone-opening.png")
                stack.screenshot(path=out / "phone-stack.png")
                page.locator("#requirements .gain").screenshot(path=out / "phone-gain.png")
                page.locator("#benchmarks").screenshot(path=out / "phone-benchmarks.png")
                page.locator("#resolution").screenshot(path=out / "phone-resolution.png")
                page.locator(".screen .g-classes").screenshot(path=out / "phone-chart.png")
                chart.screenshot(path=out / "phone-graduation.png")
                page.locator(".screen .g-pace").screenshot(path=out / "phone-growth.png")
                page.locator(".screen .g-targets").screenshot(path=out / "phone-targets.png")
        page.goto(new_page.as_uri())
        page.get_by_role("link", name="Executive summary").click()
        page.wait_for_url("**/index.html")
        assert page.locator("a.stat").count() >= 18
        assert (
            page.locator(".pair strong")
            .filter(has_text="future enrollment target calculation")
            .count()
            == 1
        )
        comparison = page.locator(".pair").filter(has=page.locator('[data-chart="graduates"]'))
        assert "as first-years in 1984 than in any year of the 1990s" in comparison.inner_text()
        assert "82,648 fewer diplomas" in comparison.inner_text()
        assert "27,001 in-state first-years, 172 fewer than the 27,173" in comparison.inner_text()
        comparison.get_by_role("link", name="4.31%", exact=True).click()
        assert "2,882" in dialog.inner_text() and "2,853" in dialog.inner_text()
        page.keyboard.press("Escape")
        for link in page.locator("a[data-evidence]").all():
            link.press("Enter")
            assert dialog.is_visible() and dialog.locator(".explanation").inner_text()
            assert dialog.locator(".references a").count() > 0
            if link.get_attribute("class") in ("stat", "chart-note"):
                assert dialog.locator(".report-section").get_attribute(
                    "href"
                ) == link.get_attribute("href")
            assert dialog.locator('[download="sources.csv"]').is_visible()
            page.keyboard.press("Escape")
            assert link.evaluate("a=>a===document.activeElement")
        for chart in page.locator("figure[data-chart]").all():
            chart.locator(".chart-note").click()
            assert dialog.is_visible()
            page.keyboard.press("Escape")
        assert page.locator("figure[data-chart]").count() == 5
        assert page.locator("#record .dates a:visible").count() == 6
        page.locator("#record summary").click()
        assert page.locator("#record li a").count() == 6
        for width in (320, 375, 768, 1280):
            page.set_viewport_size({"width": width, "height": 900})
            page.evaluate("document.fonts.ready")
            assert page.evaluate("document.documentElement.scrollWidth <= innerWidth")
        with page.expect_download() as summary:
            page.locator(".main-download").click()
        assert summary.value.path().read_bytes() == Path("docs/summary.pdf").read_bytes()
        page.pdf(path=out / "summary.pdf", prefer_css_page_size=True)
        assert len(PdfReader(out / "summary.pdf").pages) == 4
        page.goto(homepage.as_uri() + "#graduation-standards")
        page.wait_for_url("**/report.html#graduation-standards")
        assert dialog.is_visible()
        print("Browser errors", errors, "overflows", overflows)
        browser.close()
    pdf = PdfReader(out / "brief.pdf")
    print("PDF pages", len(pdf.pages))
    assert not errors and not overflows
    assert len(pdf.pages) == 6
    assert "How can both be true?" in pdf.pages[0].extract_text()
    assert "2.71" in pdf.pages[0].extract_text()
    assert "80.3" in pdf.pages[2].extract_text() and "87.8%" in pdf.pages[2].extract_text()
    assert "4.93%" in pdf.pages[1].extract_text()
    assert "89.0%" in pdf.pages[2].extract_text()
    assert "83.6%" in pdf.pages[2].extract_text()
    assert "funding effort" in pdf.pages[3].extract_text()
    assert "2.92" in pdf.pages[4].extract_text()
    assert "3.08%" in pdf.pages[5].extract_text()
    snapshot = PdfReader("docs/ninth-grade.pdf")
    assert len(snapshot.pages) == 6
    for current, reference in zip(pdf.pages, snapshot.pages, strict=True):
        # PDF word boundaries and reading order may differ between Chrome and ReportLab.
        # Compare the numeric content of both files in addition to the print-source test.
        for number in set(re.findall(r"\b\d{1,3},\d{3}\b", reference.extract_text())):
            assert number in current.extract_text(), number


if __name__ == "__main__":
    main()
