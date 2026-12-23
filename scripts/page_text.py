#!/usr/bin/env python3
"""Prints the readable text of a bank's page, for pages too long for the usual page reader (American Express).

  python3 scripts/page_text.py https://www.americanexpress.com/us/credit-cards/card/hilton-honors/ [max characters, default 30000]
"""
import html, re, subprocess, sys, urllib.parse
from html.parser import HTMLParser

from check_rates import DOMAINS


class Text(HTMLParser):
    HIDDEN = {"script", "style", "noscript", "svg", "head", "template"}
    BLOCKS = {"p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "section", "br", "td", "th"}

    def __init__(self):
        super().__init__()
        self.depth, self.parts = 0, []

    def handle_starttag(self, tag, attrs):
        self.depth += tag in self.HIDDEN
        if tag in self.BLOCKS:
            self.parts.append("\n")

    def handle_endtag(self, tag):
        if tag in self.HIDDEN and self.depth:
            self.depth -= 1

    def handle_data(self, data):
        if not self.depth:
            self.parts.append(data)


def main():
    url = sys.argv[1]
    host = urllib.parse.urlparse(url).netloc.lower()
    if not url.startswith("https://") or not any(host == d or host.endswith("." + d) for d in DOMAINS):
        sys.exit("Only https pages on a bank's own site.")
    raw = subprocess.run(["curl", "-fsSL", "--compressed", "--max-time", "40", url], check=True, capture_output=True).stdout
    parser = Text()
    parser.feed(raw.decode("utf-8", "replace"))
    seen, lines = set(), []
    for line in "".join(parser.parts).split("\n"):
        line = re.sub(r"\s+", " ", html.unescape(line)).strip()
        if line and line not in seen:
            seen.add(line)
            lines.append(line)
    print("\n".join(lines)[:int(sys.argv[2]) if len(sys.argv) > 2 else 30000])


if __name__ == "__main__":
    main()
