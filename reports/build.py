"""Print the report and the memo to PDF with an installed Chrome, Edge or Chromium.

    python reports/build.py
"""
import re
from pathlib import Path

from playwright.sync_api import sync_playwright
from pypdf import PdfWriter

import memo
import report
import submission
from common import ROOT, page

FOOT = '<div style="font:8px Segoe UI,sans-serif;color:#5A6876;width:100%;padding:0 17mm;display:flex;justify-content:space-between"><span>{}</span><span class="pageNumber"></span></div>'


def browser(pw):
    for channel in ("chrome", "msedge", None):
        try:
            return pw.chromium.launch(channel=channel)
        except Exception as e:
            err = e
    raise SystemExit(f"No Chrome, Edge or Chromium found. Run: playwright install chromium\n{err}")


def pages(path):
    return len(re.findall(rb"/Type\s*/Page[^s]", Path(path).read_bytes()))


def main():
    with sync_playwright() as pw:
        b = browser(pw)
        for name, title, html, cls, foot in [
            ("Night-Owl.pdf", "Zippto Night Owl: what the night launch data says", report.body(), "", "Zippto Night Owl · Sahil Kumar"),
            ("CFO-Memo.pdf", "Memo: Night Owl decision", memo.body(), "memo", ""),
            ("Night-Owl-Submission.pdf", "Zippto Night Owl: CFO memo and the twelve business questions", submission.body(), "", "Zippto Night Owl · Sahil Kumar")]:
            pg = b.new_page()
            pg.set_content(page(title, html, cls), wait_until="load")
            pg.evaluate("document.fonts.ready")
            wide = pg.evaluate("[...document.querySelectorAll('table,pre,svg,p')].filter(e => e.scrollWidth > e.clientWidth + 2 && e.tagName !== 'svg').length")
            pg.pdf(path=str(ROOT / name), prefer_css_page_size=True, print_background=True, display_header_footer=bool(foot), header_template="<span></span>", footer_template=FOOT.format(foot), tagged=True, outline=True)
            print(f"{name}: {pages(ROOT / name)} pages, {wide} overflowing elements")
        b.close()
    if pages(ROOT / "CFO-Memo.pdf") != 1:
        raise SystemExit("The memo must fit on one page")
    full = PdfWriter()                                       # the report opens with the memo, so one link holds both
    full.append(ROOT / "CFO-Memo.pdf", "CFO memo")
    full.append(ROOT / "Night-Owl.pdf")
    full.add_metadata({"/Title": "Zippto Night Owl: CFO memo and full report", "/Author": "Sahil Kumar"})
    full.write(ROOT / "Night-Owl.pdf")
    print(f"Night-Owl.pdf with the memo in front: {len(full.pages)} pages")


if __name__ == "__main__":
    main()
