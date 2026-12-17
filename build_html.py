#!/usr/bin/env python3
"""Inject league JSON into the HTML template and write index.html."""
import json
import os

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
OUT = os.path.join(BASE, "index.html")


def main():
    league = json.load(open(os.path.join(DATA, "league.json"), encoding="utf-8"))
    payload = json.dumps(league, ensure_ascii=False, separators=(",", ":"))
    payload = payload.replace("</", "<\\/")
    template = open(os.path.join(BASE, "template.html"), encoding="utf-8").read()
    html = template.replace("/*__DATA__*/", payload)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write(html)
    print("wrote", OUT, "bytes", os.path.getsize(OUT))


if __name__ == "__main__":
    main()
