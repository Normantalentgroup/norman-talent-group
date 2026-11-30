#!/usr/bin/env python3
"""Refresh follower counts in creators.json from CreatorsJet.

Reads the agency roster from the CreatorsJet Public API (read-only, scope roster:read)
and updates the Instagram and TikTok follower counts of creators already listed in
creators.json. It never adds or removes a creator and never touches names, photos,
niches or tags: those stay hand-edited.

Usage:
  CREATORSJET_API_KEY=cj_live_... python3 scripts/sync_creatorsjet.py
  python3 scripts/sync_creatorsjet.py --from-file roster.json   # test with a saved response
  add --dry-run to print what would change without writing

API docs: https://docs.creatorsjet.com
"""
import argparse, datetime, json, os, re, sys, urllib.error, urllib.parse, urllib.request

API = "https://api.creatorsjet.com/public/v1"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TARGET = os.path.join(ROOT, "creators.json")
PLATFORMS = ("instagram", "tiktok")
MAX_DROP = 0.30  # a fall bigger than this looks like bad data, so it is skipped and reported


def handle(text):
    """'@Name', 'name' or a profile URL -> 'name'."""
    if not text:
        return ""
    text = text.strip()
    if "://" in text:
        text = urllib.parse.urlparse(text).path.strip("/").split("/")[0]
    return text.lstrip("@").lower()


def fetch_roster(key):
    creators, cursor = [], None
    while True:
        url = API + "/creators?limit=100" + ("&cursor=" + urllib.parse.quote(cursor) if cursor else "")
        req = urllib.request.Request(url, headers={"Authorization": "Bearer " + key, "Accept": "application/json", "User-Agent": "roster-sync"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                body = json.load(r)
        except urllib.error.HTTPError as e:
            sys.exit("CreatorsJet said no (HTTP %s). Check the API key, its roster:read scope and the plan. %s" % (e.code, e.read()[:300].decode("utf-8", "replace")))
        creators += body.get("data") or []
        cursor = (body.get("meta") or {}).get("next_cursor")
        if not cursor:
            return creators


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-file")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    if args.from_file:
        raw = json.load(open(args.from_file))
        roster = raw.get("data", raw) if isinstance(raw, dict) else raw
    else:
        key = os.environ.get("CREATORSJET_API_KEY", "").strip()
        if not key:
            sys.exit("CREATORSJET_API_KEY is not set.")
        roster = fetch_roster(key)

    # (platform, handle) -> social account from CreatorsJet
    feed = {}
    for c in roster:
        for s in c.get("socials") or []:
            p = (s.get("platform") or "").lower()
            h = handle(s.get("username")) or handle(s.get("profile_url"))
            if p and h:
                feed[(p, h)] = s

    doc = json.load(open(TARGET))
    changed, missing, skipped = [], [], []
    for c in doc["creators"]:
        for p in PLATFORMS:
            mine = (c.get("platforms") or {}).get(p)
            if not mine:
                continue
            s = feed.get((p, handle(mine.get("url"))))
            new = s.get("followers") if s else None
            if not isinstance(new, int) or new <= 0:
                missing.append("%s (%s)" % (c["name"], p))
                continue
            old = mine.get("followers") or 0
            if old and new < old * (1 - MAX_DROP):
                skipped.append("%s (%s): %s -> %s" % (c["name"], p, old, new))
                continue
            if new != old:
                changed.append("%s (%s): %s -> %s" % (c["name"], p, old, new))
                mine["followers"] = new

    for line in changed:
        print("updated  " + line)
    for line in missing:
        print("no data  " + line + "  (kept the old number)")
    for line in skipped:
        print("SKIPPED  " + line + "  (drop too large to trust)")
    if not feed:
        sys.exit("CreatorsJet returned no social accounts; nothing changed.")
    if changed and not args.dry_run:
        doc["updated"] = datetime.date.today().isoformat()
        with open(TARGET, "w") as f:
            json.dump(doc, f, indent=2, ensure_ascii=False)
            f.write("\n")
    print("%d number(s) %s, %d without data, %d skipped." % (len(changed), "would change" if args.dry_run else "changed", len(missing), len(skipped)))


if __name__ == "__main__":
    main()
