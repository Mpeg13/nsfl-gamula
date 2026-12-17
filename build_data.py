#!/usr/bin/env python3
"""Merge match data with VK stats and compute per-tour / per-team aggregates."""
import json
import os
import statistics
from collections import defaultdict
from datetime import datetime, timezone, timedelta

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")


def fmt_duration(sec):
    if sec is None:
        return None
    sec = int(sec)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    if h:
        return f"{h}:{m:02d}:{s:02d}"
    return f"{m}:{s:02d}"


def main():
    extracted = json.load(open(os.path.join(DATA, "matches_extracted.json"), encoding="utf-8"))
    stats = json.load(open(os.path.join(DATA, "vk_stats.json"), encoding="utf-8"))
    matches = extracted["matches"]

    merged = []
    for m in matches:
        b = m.get("broadcast")
        r = m.get("review")
        b_stat = stats.get(b["key"]) if b else None
        r_stat = stats.get(r["key"]) if r else None
        b_out = None
        if b:
            b_out = {
                "url": b["url"],
                "embed": b["embed"],
                "vk_title": b_stat["title"] if b_stat else None,
                "views": b_stat["views"] if b_stat else None,
                "duration": b_stat["duration"] if b_stat else None,
                "duration_str": fmt_duration(b_stat["duration"]) if b_stat else None,
                "likes": b_stat["likes"] if b_stat else None,
                "comments": b_stat["comments"] if b_stat else None,
            }
        r_out = None
        if r:
            r_out = {
                "url": r["url"],
                "embed": r["embed"],
                "vk_title": r_stat["title"] if r_stat else None,
                "views": r_stat["views"] if r_stat else None,
                "duration": r_stat["duration"] if r_stat else None,
                "duration_str": fmt_duration(r_stat["duration"]) if r_stat else None,
                "likes": r_stat["likes"] if r_stat else None,
                "comments": r_stat["comments"] if r_stat else None,
            }
        date = m["publicDate"]
        merged.append({
            "id": m["id"],
            "tour": m["tourName"],
            "tourId": m["tourId"],
            "date": date,
            "dateShort": date[8:10] + "." + date[5:7] + "." + date[0:4],
            "time": date[11:16],
            "stadium": m["stadium"],
            "city": m["stadium_city"],
            "home": m["home"],
            "away": m["away"],
            "score": m["score"],
            "nsfl_url": m["nsfl_url"],
            "broadcast": b_out,
            "review": r_out,
            "totalViews": (b_out["views"] or 0 if b_out else 0) + (r_out["views"] or 0 if r_out else 0),
        })

    broadcasts = [m["broadcast"] for m in merged if m["broadcast"]]
    reviews = [m["review"] for m in merged if m["review"]]
    b_views = [x["views"] for x in broadcasts if x["views"] is not None]
    r_views = [x["views"] for x in reviews if x["views"] is not None]
    b_dur = [x["duration"] for x in broadcasts if x["duration"]]
    r_dur = [x["duration"] for x in reviews if x["duration"]]

    summary = {
        "matches": len(merged),
        "withBroadcast": len(broadcasts),
        "withReview": len(reviews),
        "withBoth": sum(1 for m in merged if m["broadcast"] and m["review"]),
        "withoutBroadcast": len(merged) - len(broadcasts),
        "withoutReview": len(merged) - len(reviews),
        "broadcastViews": sum(b_views),
        "reviewViews": sum(r_views),
        "totalViews": sum(b_views) + sum(r_views),
        "broadcastAvg": round(sum(b_views) / len(b_views)) if b_views else 0,
        "reviewAvg": round(sum(r_views) / len(r_views)) if r_views else 0,
        "broadcastMedian": int(statistics.median(b_views)) if b_views else 0,
        "broadcastMin": min(b_views) if b_views else 0,
        "broadcastMax": max(b_views) if b_views else 0,
        "broadcastHours": round(sum(b_dur) / 3600, 1) if b_dur else 0,
        "broadcastTotalSec": sum(b_dur),
        "reviewTotalSec": sum(r_dur),
        "broadcastAvgDurStr": fmt_duration(round(sum(b_dur) / len(b_dur))) if b_dur else None,
        "reviewAvgDurStr": fmt_duration(round(sum(r_dur) / len(r_dur))) if r_dur else None,
    }

    # per tour (keep tourId for correct numeric ordering)
    tours = {}
    for m in merged:
        key = (m["tourId"], m["tour"])
        if key not in tours:
            tours[key] = {"tour": m["tour"], "tourId": m["tourId"], "matches": 0,
                          "broadcasts": 0, "reviews": 0,
                          "broadcastViews": 0, "reviewViews": 0}
        t = tours[key]
        t["matches"] += 1
        if m["broadcast"]:
            t["broadcasts"] += 1
            t["broadcastViews"] += m["broadcast"]["views"] or 0
        if m["review"]:
            t["reviews"] += 1
            t["reviewViews"] += m["review"]["views"] or 0
    tours_list = sorted(tours.values(), key=lambda x: (x["tourId"], x["tour"]))

    # per month (usable chronological grouping independent of site tour tags)
    MONTHS = ["Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
              "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь"]
    months = {}
    for m in merged:
        ym = m["date"][:7]
        if ym not in months:
            y, mo = ym.split("-")
            months[ym] = {"month": ym, "label": MONTHS[int(mo) - 1] + " " + y,
                          "matches": 0, "broadcasts": 0, "reviews": 0,
                          "broadcastViews": 0, "reviewViews": 0}
        mm = months[ym]
        mm["matches"] += 1
        if m["broadcast"]:
            mm["broadcasts"] += 1
            mm["broadcastViews"] += m["broadcast"]["views"] or 0
        if m["review"]:
            mm["reviews"] += 1
            mm["reviewViews"] += m["review"]["views"] or 0
    months_list = [months[k] for k in sorted(months)]
    for m in merged:
        m["month"] = m["date"][:7]
        m["monthLabel"] = months[m["date"][:7]]["label"]

    # per team
    teams = {}
    for m in merged:
        for key, side in (("home", "home"), ("away", "away")):
            team = m[side]
            tid = team["id"]
            if tid not in teams:
                teams[tid] = {
                    "id": tid,
                    "shortName": team["shortName"],
                    "name": team["name"],
                    "matches": 0,
                    "broadcasts": 0,
                    "reviews": 0,
                    "broadcastViews": 0,
                    "reviewViews": 0,
                }
            t = teams[tid]
            t["matches"] += 1
            if m["broadcast"]:
                t["broadcasts"] += 1
                t["broadcastViews"] += m["broadcast"]["views"] or 0
            if m["review"]:
                t["reviews"] += 1
                t["reviewViews"] += m["review"]["views"] or 0
    teams_list = sorted(teams.values(), key=lambda x: (-(x["broadcastViews"] + x["reviewViews"]), x["shortName"]))

    # ratings
    top_broadcasts = sorted(
        [{"match": m, "video": m["broadcast"]} for m in merged if m["broadcast"]],
        key=lambda x: x["video"]["views"] or 0, reverse=True
    )[:10]
    top_reviews = sorted(
        [{"match": m, "video": m["review"]} for m in merged if m["review"]],
        key=lambda x: x["video"]["views"] or 0, reverse=True
    )
    top_matches = sorted(merged, key=lambda m: m["totalViews"], reverse=True)[:10]

    def slim(m):
        return {
            "id": m["id"], "tour": m["tour"], "dateShort": m["dateShort"],
            "home": m["home"]["shortName"], "away": m["away"]["shortName"],
            "homeFull": m["home"]["name"], "awayFull": m["away"]["name"],
            "score": m["score"], "views": m["totalViews"],
            "broadcastViews": m["broadcast"]["views"] if m["broadcast"] else None,
            "reviewViews": m["review"]["views"] if m["review"] else None,
            "nsfl_url": m["nsfl_url"],
            "broadcast_url": m["broadcast"]["url"] if m["broadcast"] else None,
            "review_url": m["review"]["url"] if m["review"] else None,
        }

    out = {
        "meta": {
            "generatedAt": datetime.now(timezone(timedelta(hours=3))).isoformat(timespec="seconds"),
            "source": "nsfl.ru + univerliga.ru API + VK video.get (анонимный токен)",
            "viewsNote": "Просмотры ВК — на момент сбора 17.12.2026.",
            "league": "Высший дивизион. Премьер-группа (Суперлига имени Игоря Гамулы), сезон 2026",
            "leagueShort": "Суперлига имени Игоря Гамулы · 2026",
            "leagueUrl": "https://nsfl.ru/tournament87/calendar",
        },
        "summary": summary,
        "tours": tours_list,
        "months": months_list,
        "teams": teams_list,
        "topBroadcasts": [{"match": slim(x["match"]), **x["video"]} for x in top_broadcasts],
        "topReviews": [{"match": slim(x["match"]), **x["video"]} for x in top_reviews],
        "topMatches": [slim(m) for m in top_matches],
        "matches": merged,
    }
    json.dump(out, open(os.path.join(DATA, "league.json"), "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print("teams:", len(teams_list), "tours:", len(tours_list))


if __name__ == "__main__":
    main()
