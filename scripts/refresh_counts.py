#!/usr/bin/env python3
"""Refresh follower counts in creators.json from free public pages. No key needed.

Where the numbers come from:
  1. The public CreatorsJet roster page (DECK). It lists Instagram and TikTok
     counts for every creator who has a kit there.
  2. A creator's public TikTok profile, when the roster page has no usable
     TikTok count for that creator.

A creator who is not on the roster page keeps the typed Instagram count: Instagram
shows no number to a visitor who is not signed in. This script
never adds or removes a creator or a platform, and never touches names, photos
or descriptions.

Guard rails: a count that reads as zero, falls more than 20% or grows more than
50% since the last refresh is not used. The old number stays and the read is
listed under "held" in creators.json. If the roster page does not load or its
layout changed, nothing is written at all.

Usage:
  python3 scripts/refresh_counts.py             # read, then write creators.json
  python3 scripts/refresh_counts.py --dry-run   # read and report, write nothing
"""
import argparse, datetime, json, os, re, sys, urllib.request, zoneinfo

DECK = "https://www.creatorsjet.com/deck/norman-talent-group"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET = os.path.join(ROOT, "creators.json")
UA = ("Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0 Safari/537.36")
MAX_DROP, MAX_JUMP = 0.20, 0.50
MIN_DECK_CREATORS = 5  # fewer Instagram entries than this means the page changed


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept-Language": "en-US,en;q=0.9"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return r.read().decode("utf-8", "replace")


def read_deck():
    """{(platform, username): followers} from the roster page, or {} on any failure."""
    try:
        page = fetch(DECK).replace('\\"', '"')
    except Exception as e:  # network errors of any kind: change nothing
        print(f"Roster page did not load: {e}")
        return {}
    found = {}
    for m in re.finditer(r'\{"followers":(\d+),"platform":"(\w+)","username":"([^"]*)"\}', page):
        found[(m.group(2), m.group(3).lower())] = int(m.group(1))
    return found


def read_tiktok(username):
    try:
        page = fetch(f"https://www.tiktok.com/@{username}")
    except Exception:
        return None
    uid = re.search(r'"uniqueId":"([^"]+)"', page)
    n = re.search(r'"followerCount":(\d+)', page)
    if not uid or not n or uid.group(1).lower() != username:
        return None
    return int(n.group(1))


def username(url):
    """Profile URL -> lower-case username."""
    path = url.split("://", 1)[-1].split("/", 1)[-1] if "://" in url else url
    return path.strip("/").split("/")[0].split("?")[0].lstrip("@").lower()


def why_not(old, new):
    """None if the new count is usable, else the reason it is held."""
    if new is None:
        return "no number found"
    if new <= 0:
        return "read as zero"
    if old and new < old * (1 - MAX_DROP):
        return "fell more than 20%"
    if old and new > old * (1 + MAX_JUMP):
        return "grew more than 50%"
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    raw = open(TARGET, encoding="utf-8").read()
    data = json.loads(raw)
    today = datetime.datetime.now(zoneinfo.ZoneInfo("America/New_York")).date()
    stamp = today.strftime("%b %-d %Y")

    deck = read_deck()
    on_deck = sum(1 for (p, _u) in deck if p == "instagram")
    if on_deck < MIN_DECK_CREATORS:
        msg = f"Roster page gave {on_deck} Instagram counts (need {MIN_DECK_CREATORS}). Nothing written."
        print(f"::warning::{msg}")
        report([], [], [], msg)
        return 0

    rows, held, kept = [], [], []
    for c in data["creators"]:
        ig = c["platforms"].get("instagram")
        on_page = bool(ig) and ("instagram", username(ig["url"])) in deck
        if not on_page:
            kept.append(c["name"] + " (Instagram)")
        for plat, p in c["platforms"].items():
            if plat not in ("instagram", "tiktok") or (plat == "instagram" and not on_page):
                continue
            user, old = username(p["url"]), p.get("followers") or 0
            new, source = deck.get((plat, user)), "CreatorsJet public roster page"
            reason = why_not(old, new)
            first_reason, first_read = reason, new
            if reason and plat == "tiktok":
                new, source = read_tiktok(user), "TikTok public profile"
                reason = why_not(old, new)
            if reason:
                # Only worth flagging when a page gave a number we refused.
                if first_read is not None or new is not None:
                    held.append({"creator": c["name"], "platform": plat,
                                 "read": new if new is not None else first_read,
                                 "kept": old, "why": reason if new is not None else first_reason})
                rows.append((c["name"], plat, old, old, "kept: " + (reason if new is not None else first_reason)))
                continue
            p["followers"] = new
            c.setdefault("countSource", {})[plat] = f"{source}, read {stamp}"
            rows.append((c["name"], plat, old, new, source))

    data["updated"] = today.isoformat()
    if held:
        data["held"] = held
    else:
        data.pop("held", None)
    report(rows, held, kept, None)

    if args.dry_run:
        print("Dry run: nothing written.")
        return 0
    indent = len(re.search(r'\n( +)"', raw).group(1))
    out = json.dumps(data, indent=indent, ensure_ascii=False) + ("\n" if raw.endswith("\n") else "")
    if out != raw:
        open(TARGET, "w", encoding="utf-8").write(out)
        print("creators.json written.")
    else:
        print("No change.")
    return 0


def report(rows, held, kept, problem):
    lines = ["## Follower count refresh", ""]
    if problem:
        lines.append(problem)
    else:
        lines += ["| Creator | Platform | Before | Now | Change | Source |", "|---|---|---:|---:|---:|---|"]
        for name, plat, old, new, src in rows:
            lines.append(f"| {name} | {plat} | {old:,} | {new:,} | {new - old:+,} | {src} |")
        lines += ["", "Left as typed (not on the roster page): " + (", ".join(kept) or "none") + "."]
        lines.append("Held back by a guard rail: " + ("; ".join(
            f"{h['creator']} {h['platform']} read {h['read']:,}, kept {h['kept']:,} ({h['why']})" for h in held) or "none") + ".")
    text = "\n".join(lines) + "\n"
    print(text)
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(text)


if __name__ == "__main__":
    sys.exit(main())
