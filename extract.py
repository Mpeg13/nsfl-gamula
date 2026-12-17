#!/usr/bin/env python3
"""Extract matches and VK video links from cached tournament/match API JSON."""
import json
import os
import re

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
MATCH_DIR = os.path.join(DATA, "matches")

VK_RE = re.compile(r"vk(?:video)?\.(?:com|ru)/video_ext\.php\?oid=(-?\d+)&(?:amp;)?id=(\d+)")


def vk_video(url):
    if not url:
        return None
    m = VK_RE.search(url)
    if not m:
        return None
    oid, vid = m.group(1), m.group(2)
    return {
        "oid": oid,
        "id": vid,
        "key": f"{oid}_{vid}",
        "url": f"https://vkvideo.ru/video{oid}_{vid}",
        "embed": url,
    }


def walk_components(node, out):
    """Collect Live and NewsDetailFiles component payloads anywhere in the tree."""
    if isinstance(node, dict):
        comp = node.get("component")
        if comp == "Live":
            out.setdefault("live", []).append(node.get("data") or {})
        elif comp == "NewsDetailFiles":
            out.setdefault("reviews", []).append(node.get("data") or {})
        for v in node.values():
            walk_components(v, out)
    elif isinstance(node, list):
        for v in node:
            walk_components(v, out)


def score_of(match):
    try:
        vals = match["score"]["scores"][0]["values"]
        return vals.get("home"), vals.get("away")
    except Exception:
        return None, None


def main():
    schedule = json.load(open(os.path.join(DATA, "schedule87.json"), encoding="utf-8"))
    by_id = {}
    order = []
    for block in schedule:
        for comp in block.get("data", {}).get("components", []):
            if comp.get("component") == "MatchesList":
                for m in comp["data"]["matches"]:
                    by_id[int(m["id"])] = m
                    order.append(int(m["id"]))

    matches = []
    for mid in order:
        raw = by_id[mid]
        api_path = os.path.join(MATCH_DIR, f"{mid}.json")
        api = json.load(open(api_path, encoding="utf-8")) if os.path.exists(api_path) else {}
        comps = {}
        walk_components(api, comps)

        live_items = []
        for block in comps.get("live", []):
            for item in block.get("data", []) if isinstance(block, dict) else []:
                if not isinstance(item, dict):
                    continue
                item_match = item.get("match") or {}
                if item_match.get("id") not in (None, mid):
                    continue
                vid = vk_video(item.get("src"))
                if not vid:
                    continue
                live_items.append({
                    **vid,
                    "description": item.get("description") or "",
                    "title": item.get("title") or "",
                    "vk_date": item.get("liveDate") or item.get("date") or "",
                })

        review_items = []
        for block in comps.get("reviews", []):
            for item in block.get("videos", []) if isinstance(block, dict) else []:
                if not isinstance(item, dict):
                    continue
                vid = vk_video(item.get("video") or item.get("src"))
                if not vid:
                    continue
                review_items.append({
                    **vid,
                    "duration_hint": item.get("duration"),
                })

        home, away = score_of(raw)
        matches.append({
            "id": mid,
            "tournamentId": raw.get("tournamentId"),
            "tourName": raw.get("tourName"),
            "tourId": raw.get("tourId"),
            "publicDate": raw.get("publicDate"),
            "stadium": (raw.get("stadium") or {}).get("name"),
            "stadium_city": (raw.get("stadium") or {}).get("city"),
            "home": {
                "id": raw["teams"]["home"]["id"],
                "shortName": raw["teams"]["home"]["shortName"],
                "name": raw["teams"]["home"]["name"],
                "logo": raw["teams"]["home"].get("logoSrc"),
            },
            "away": {
                "id": raw["teams"]["away"]["id"],
                "shortName": raw["teams"]["away"]["shortName"],
                "name": raw["teams"]["away"]["name"],
                "logo": raw["teams"]["away"].get("logoSrc"),
            },
            "score": {"home": home, "away": away},
            "nsfl_url": f"https://nsfl.ru/tournament87/match/{mid}",
            "broadcast": live_items[0] if live_items else None,
            "broadcasts": live_items,
            "review": review_items[0] if review_items else None,
            "reviews": review_items,
            "content": raw.get("content"),
        })

    out = {
        "source": "nsfl.ru / univerliga.ru API v2",
        "tournament": {
            "id": 87,
            "name": "Высший дивизион. Премьер-группа (Суперлига имени Игоря Гамулы)",
            "season": "2026",
            "url": "https://nsfl.ru/tournament87/calendar",
        },
        "matches": matches,
    }
    out_path = os.path.join(DATA, "matches_extracted.json")
    json.dump(out, open(out_path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    n_b = sum(1 for m in matches if m["broadcast"])
    n_r = sum(1 for m in matches if m["review"])
    n_both = sum(1 for m in matches if m["broadcast"] and m["review"])
    print(f"matches: {len(matches)}, broadcast: {n_b}, review: {n_r}, both: {n_both}")
    # unique video keys
    keys = set()
    for m in matches:
        for b in m["broadcasts"]:
            keys.add(("b", b["key"]))
        for r in m["reviews"]:
            keys.add(("r", r["key"]))
    print("unique video keys:", len(keys))
    print("sample:", json.dumps(matches[0], ensure_ascii=False)[:1200])


if __name__ == "__main__":
    main()
