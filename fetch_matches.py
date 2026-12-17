#!/usr/bin/env python3
"""Fetch match API JSON for every match of tournament 87 (Gamula Superleague)."""
import json
import os
import sys
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
MATCH_DIR = os.path.join(DATA, "matches")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def load_match_ids():
    schedule = json.load(open(os.path.join(DATA, "schedule87.json"), encoding="utf-8"))
    ids = []
    for block in schedule:
        for comp in block.get("data", {}).get("components", []):
            if comp.get("component") == "MatchesList":
                for m in comp["data"]["matches"]:
                    ids.append(int(m["id"]))
    return ids


def fetch(mid):
    path = os.path.join(MATCH_DIR, f"{mid}.json")
    if os.path.exists(path) and os.path.getsize(path) > 1000:
        return mid, "cached"
    url = f"https://univerliga.ru/api/v2/pages/match/{mid}"
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=40) as resp:
        data = resp.read()
    if len(data) < 500:
        raise RuntimeError(f"too small response {len(data)}")
    json.loads(data)
    with open(path, "wb") as f:
        f.write(data)
    return mid, "fetched"


def main():
    ids = load_match_ids()
    print(f"matches: {len(ids)}")
    errors = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(fetch, mid): mid for mid in ids}
        for fut in as_completed(futs):
            mid = futs[fut]
            try:
                _, status = fut.result()
                if status == "fetched":
                    print(mid, status)
            except Exception as e:
                errors.append((mid, str(e)))
                print(mid, "ERROR", e, file=sys.stderr)
    print(f"done, errors: {len(errors)}")
    if errors:
        print(errors)
        sys.exit(1)


if __name__ == "__main__":
    main()
