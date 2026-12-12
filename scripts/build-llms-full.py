#!/usr/bin/env python3
"""Regenerate llms-full.txt from the current page sources.

Usage (from the repo root):
    python3 scripts/build-llms-full.py
    quarto render        # copies llms-full.txt into docs/

The file starts with the summary part of llms.txt (everything above "## Pages"),
then holds the text of each English and Polish page. Run it after any copy change
so llms-full.txt never disagrees with the pages.
"""
import pathlib
import re
import subprocess
import tempfile
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parent.parent
BASE = "https://www.orlicz32.pl/"

PAGES_EN = [
    ("Homepage", "index.qmd"),
    ("Apartments", "apartments.qmd"),
    ("Booking", "book.qmd"),
    ("Behind the Purple Door", "book-room1.qmd"),
    ("Behind the Red Door", "book-room3.qmd"),
    ("Zamość guide", "zamosc.qmd"),
    ("Contact & FAQ", "contact.qmd"),
]
PAGES_PL = [
    ("Strona główna", "pl/index.qmd"),
    ("Apartamenty", "pl/apartments.qmd"),
    ("Rezerwacja", "pl/book.qmd"),
    ("Za Fioletowymi Drzwiami", "pl/book-room1.qmd"),
    ("Za Czerwonymi Drzwiami", "pl/book-room3.qmd"),
    ("Przewodnik po Zamościu", "pl/zamosc.qmd"),
    ("Kontakt i FAQ", "pl/contact.qmd"),
]


def qmd_to_text(path: pathlib.Path) -> str:
    """Convert one .qmd page to plain markdown text."""
    src = path.read_text(encoding="utf-8")
    src = re.sub(r"\A---\n.*?\n---\n", "", src, flags=re.S)  # YAML header
    src = re.sub(r"<!--.*?-->", "", src, flags=re.S)  # HTML comments
    src = re.sub(r"\{\{<.*?>\}\}", "", src)  # shortcodes (icons)
    src = re.sub(r'<h1 class="hero-title">(.*?)</h1>', r'# \1', src)
    src = src.replace('<details class="reviews-more">','<details>')
    src = re.sub(r"```\{=html\}.*?```", "", src, flags=re.S)  # raw HTML blocks
    with tempfile.TemporaryDirectory() as tmp:
        out_file = pathlib.Path(tmp) / "page.md"
        # quarto pandoc writes to stderr without -o, so always write to a file
        subprocess.run(
            ["quarto", "pandoc", "-f", "markdown", "-t", "commonmark-raw_html",
             "--wrap=none", "-o", str(out_file)],
            input=src, capture_output=True, text=True, check=True,
        )
        out = out_file.read_text(encoding="utf-8")
    out = re.sub(r"!\[[^\]]*\]\([^)]*\)(\{[^}]*\})?", "", out)  # images
    out = re.sub(r"\[\]\{[^}]*\}", "", out)  # empty spans
    return re.sub(r"\n{3,}", "\n\n", out).strip()


def absolute_links(text: str, page_url: str, name: str) -> str:
    """Turn relative .qmd links into absolute .html URLs."""
    def fix(m):
        url = m.group(2)
        if re.match(r"(https?:|mailto:|tel:)", url):
            return m.group(0)
        url = re.sub(r"\.qmd(#|$)", r".html\1", url)
        return f"{m.group(1)}({urllib.parse.urljoin(page_url, url)})"

    text = re.sub(r"(\[[^\]]*\])\(([^)\s]+)\)", fix, text)
    left = re.findall(r"\]\((?!https?:|mailto:|tel:)[^)]*\)", text)
    if left:
        raise SystemExit(f"{name}: relative links left: {left[:3]}")
    return text


def clean_html(text: str) -> str:
    """Remove leftover HTML: iframes, scripts, FAQ <details> wrappers."""
    text = re.sub(r"<iframe.*?</iframe>\n?", "", text, flags=re.S)
    text = re.sub(r"<script[^>]*></script>\n?", "", text)
    text = re.sub(r"<summary>\s*(.*?)\s*</summary>",
                  lambda m: "**" + m.group(1).strip() + "**", text, flags=re.S)
    text = re.sub(r"</?details>\n?", "", text)
    return re.sub(r"\n{3,}", "\n\n", text)


def main():
    head = (ROOT / "llms.txt").read_text(encoding="utf-8").split("## Pages")[0].rstrip()
    out = [
        head.replace("# Apartamenty Orlicz 32", "# Apartamenty Orlicz 32 — Full Site Content", 1),
        "",
        "This file holds the text of the current website pages (English, then Polish). "
        "Prices are not on the website; use the booking links above for live prices and availability.",
        "",
    ]
    for title, pages in (("ENGLISH PAGES", PAGES_EN), ("POLSKIE STRONY", PAGES_PL)):
        out += ["---", "", f"# {title}", ""]
        for name, rel in pages:
            page_url = urllib.parse.urljoin(BASE, rel.replace(".qmd", ".html"))
            text = absolute_links(qmd_to_text(ROOT / rel), page_url, rel)
            text = re.sub(r"^(#+) ", r"#\1 ", text, flags=re.M)  # shift headings down one level
            out += [f"## {name} ({page_url})", "", text, ""]
    result = clean_html("\n".join(out).rstrip() + "\n")
    leftover = re.findall(r"<(?!info@)[a-z/][^>]*>", result)
    if leftover:
        raise SystemExit(f"HTML left in output: {leftover[:5]}")
    (ROOT / "llms-full.txt").write_text(result, encoding="utf-8")
    print(f"llms-full.txt written: {len(result)} characters")


if __name__ == "__main__":
    main()
