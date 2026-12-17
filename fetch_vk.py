#!/usr/bin/env python3
"""Fetch VK video statistics (views/duration) for all unique videos via video.get."""
import json
import os
import re
import urllib.parse
import urllib.request

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"


def load_token():
    token_path = os.path.join(DATA, "vk_token.txt")
    if os.path.exists(token_path):
        token = open(token_path, encoding="utf-8").read().strip()
        if token:
            return token
    # obtain anonymous webToken from any vkvideo page
    req = urllib.request.Request(
        "https://vkvideo.ru/video-112498336_456246136",
        headers={
            "User-Agent": UA,
            "Cookie": "_ignoreAutoLogin=1; remixlang=0",
            "Accept-Language": "ru-RU,ru;q=0.9",
        },
    )
    html = urllib.request.urlopen(req, timeout=40).read().decode("utf-8", "ignore")
    i = html.find("webToken:")
    obj, _ = json.JSONDecoder().raw_decode(html[i + len("webToken:"):].lstrip())
    token = obj["access_token"]
    open(token_path, "w", encoding="utf-8").write(token)
    return token


def vk_call(token, keys):
    params = {
        "videos": ",".join(keys),
        "access_token": token,
        "v": "5.199",
    }
    url = "https://api.vk.com/method/video.get?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=40) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    if "error" in data:
        raise RuntimeError(data["error"])
    return data["response"]["items"]


def main():
    extracted = json.load(open(os.path.join(DATA, "matches_extracted.json"), encoding="utf-8"))
    keys = []
    seen = set()
    for m in extracted["matches"]:
        for item in m["broadcasts"] + m["reviews"]:
            if item["key"] not in seen:
                seen.add(item["key"])
                keys.append(item["key"])
    print("unique videos:", len(keys))
    token = load_token()
    stats = {}
    batch_size = 50
    for start in range(0, len(keys), batch_size):
        batch = keys[start:start + batch_size]
        try:
            items = vk_call(token, batch)
        except Exception as e:
            print("token/api error, refreshing token:", e)
            try:
                os.remove(os.path.join(DATA, "vk_token.txt"))
            except FileNotFoundError:
                pass
            token = load_token()
            items = vk_call(token, batch)
        for it in items:
            key = f"{it['owner_id']}_{it['id']}"
            stats[key] = {
                "key": key,
                "views": it.get("views"),
                "duration": it.get("duration"),
                "title": it.get("title"),
                "date": it.get("date"),
                "likes": (it.get("likes") or {}).get("count"),
                "comments": it.get("comments"),
            }
        print(f"batch {start // batch_size + 1}: requested {len(batch)}, got {len(items)}")
    json.dump(stats, open(os.path.join(DATA, "vk_stats.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    missing = [k for k in keys if k not in stats]
    print("stats:", len(stats), "missing:", len(missing), missing[:10])


if __name__ == "__main__":
    main()
