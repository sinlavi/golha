#!/usr/bin/env python3
"""Polite, resumable metadata crawler for golha.co.uk (no audio, lyrics, bios or images)."""
import argparse, json, re, sys, time, unicodedata
from pathlib import Path
from urllib.robotparser import RobotFileParser
import requests
from bs4 import BeautifulSoup

BASE = "https://golha.co.uk"
UA = "golha-metadata-indexer/1.0 (research; set CONTACT in workflow)"
DATA = Path("data")
SERIES = r"(Barg-i Sabz|Golha-yi Javidan|Golha-yi Rangarang|Golha-yi Sahra.i|Golha-yi [Tt]a[zZ]a(?:h)?|Yik Shakh-i G[ou]l)\s+(\d+(?:\s?(?:bis|[A-Za-z]\b))?)"
SEG = re.compile(r"Play\s*(?:\(([^()]*(?:\([^()]*\))?[^()]*)\)\s*)?\((\d+:\d\d)\s*-\s*(\d+:\d\d)\)")
LABEL = re.compile(r"(Musicians|Announcers|Composers?|Song ?writers?|Orchestra[^:]{0,20}|Singers?[^:]{0,30}|Poets?\b[^:]{0,45}|First hemstitch[^:]{0,30}|Name of [^:]{0,30}):")
FORMS = ("ghazal", "qasida", "ruba", "du-bayti", "masnavi", "qit", "unknown", "tarji", "tarkib", "mukhammas", "new ", "fard")

def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s.replace("'", "")).strip("-") or "unknown"

def role_of(label):
    l = label.lower()
    if l.startswith("poet"): return "poet"
    for key in ("musician", "announcer", "composer", "writer", "singer"):
        if key in l: return "songwriter" if key == "writer" else key
    return slug(label)

def person(raw, role):
    m = re.match(r"^(.*\S)\s*\(([^()]*)\)$", raw)
    if m and (role == "musician" or (role == "poet" and m[2].lower().startswith(FORMS))):
        return {"name": m[1], "role": role, "instrument" if role == "musician" else "form": m[2]}
    return {"name": raw, "role": role}

def parse(html, pid):
    soup = BeautifulSoup(html, "html.parser")
    for t in soup(["script", "style", "select", "nav"]): t.decompose()
    text = " ".join(soup.get_text(" ").split())
    text = re.split(r"لطف|We ask you, humbly|Golha\.co\.uk \|", text)[0]
    title = re.search(SERIES, text)
    parts = SEG.split(text)
    if not title or len(parts) < 4: return None
    segments = []
    for mode, start, end, body in zip(*[iter(parts[1:])] * 4):
        bits, people = LABEL.split(body), []
        for label, value in zip(bits[1::2], bits[2::2]):
            if label.startswith(("First hemstitch", "Name of")): continue  # no poem/song text
            role = role_of(label)
            people += [person(v.strip(), role) for v in value.split(";") if v.strip()]
        segments.append({"mode": mode or None, "start": start, "end": end, "people": people})
    return {"id": pid, "series": title[1], "number": title[2], "source": f"{BASE}/en/programme/{pid}", "segments": segments}

def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

def build_indexes():
    index, people = [], {}
    for f in sorted((DATA / "programmes").rglob("*.json")):
        p = json.loads(f.read_text(encoding="utf-8"))
        names = {(x["name"], x["role"]) for s in p["segments"] for x in s["people"]}
        rel = f.relative_to(DATA).as_posix()
        index.append({"series": p["series"], "number": p["number"], "path": rel,
                      "modes": sorted({s["mode"] for s in p["segments"] if s["mode"]}),
                      "people": sorted({n for n, _ in names})})
        for n, r in names:
            e = people.setdefault(slug(n), {"name": n, "roles": set(), "programmes": set()})
            e["roles"].add(r); e["programmes"].add(rel)
    dump(DATA / "index.json", index)
    for key, e in people.items():
        dump(DATA / "people" / f"{key}.json", {"name": e["name"], "roles": sorted(e["roles"]), "programmes": sorted(e["programmes"])})

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=300)
    ap.add_argument("--max-id", type=int, default=2000)
    ap.add_argument("--delay", type=float, default=3.0)
    a = ap.parse_args()
    state_file = DATA / "state.json"
    state = json.loads(state_file.read_text()) if state_file.exists() else {"next": 1, "failed": []}
    s = requests.Session(); s.headers["User-Agent"] = UA
    robots = RobotFileParser()
    r = s.get(f"{BASE}/robots.txt", timeout=30)
    if r.status_code >= 500 or r.status_code in (401, 403): sys.exit(f"robots.txt: {r.status_code}, stopping")
    robots.parse(r.text.splitlines() if r.ok else [])
    delay = max(a.delay, robots.crawl_delay(UA) or 0)
    queue, state["failed"] = state["failed"][:a.limit], state["failed"][a.limit:]
    while len(queue) < a.limit:
        if state["next"] > a.max_id: state["next"] = 1; break  # next run starts a refresh
        queue.append(state["next"]); state["next"] += 1
    errors = saved = 0
    for i, pid in enumerate(queue):
        url = f"{BASE}/en/programme/{pid}"
        if not robots.can_fetch(UA, url): continue
        try:
            r = s.get(url, timeout=30)
            if r.status_code != 404:
                r.raise_for_status()
                p = parse(r.content, pid)
                if p:
                    # id in the name prevents duplicate numbers overwriting each other
                    dump(DATA / "programmes" / slug(p["series"]) / f"{slug(p['number']).zfill(4)}-{pid}.json", p)
                    saved += 1
            errors = 0
        except requests.RequestException as e:
            print(pid, e, file=sys.stderr); state["failed"].append(pid); errors += 1
            if errors >= 5: state["failed"] += queue[i + 1:]; break
        time.sleep(delay)
    dump(state_file, state)
    build_indexes()
    print(f"saved {saved} of {len(queue)}; next id {state['next']}")
    if errors >= 5: sys.exit("too many errors in a row")
    if queue and not saved and queue[0] == 1: sys.exit("nothing parsed: the page layout may differ")

if __name__ == "__main__":
    main()
