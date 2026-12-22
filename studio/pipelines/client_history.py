#!/usr/bin/env python3
"""Per-client usage history, so no two videos of a client share B-roll, effects, captions or music.

  client_history.py used <client_dir> [--last 10] [--json]   what recent videos used: pick none of it
  client_history.py show <client_dir> <job>                  one earlier video's entry (for "reuse X from job Y")
  client_history.py log  <client_dir> <work_folder> --job NAME [--manifest PATH]
                                                             append the finished video (run after the final export)

During the edit keep <work_folder>/work/edit_manifest.json up to date (every key optional):
  {
    "broll":    [{"source": "pixabay|magnific|coverr|ai|local", "id": "123", "file": "work/broll/a.mp4", "query": "..."}],
    "effects":  {"transitions": ["6f cross-dissolve", "light leak"], "zoom": "zoom-out reveal", "grade": "rich gold",
                 "ae_scripts": ["build_text_v7.jsx"], "other": ["B&W gold-pop"]},
    "captions": {"style": "STS.MoonReel", "fonts": "Montserrat Black / Castoro", "animation": "blur-in rows", "box": "dark 62%"},
    "music":    {"track": "bgm_raga_02.mp3", "sfx": ["whoosh_03"]},
    "reused_from": {"job": "...", "parts": ["captions"]}
  }
`log` also hashes every B-roll file it can find and picks up stock sidecars (*.json with id + pageURL), so the same
clip is caught under a new name.
"""
import argparse
import datetime
import hashlib
import json
import os
import sys

HISTORY = "history.jsonl"


def read_history(client_dir):
    path = os.path.join(client_dir, HISTORY)
    out = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    try:
                        out.append(json.loads(line))
                    except ValueError:
                        pass
    return out


def file_hash(path):
    """sha1 of size + first and last MB: fast on big clips, and catches renamed copies."""
    try:
        size = os.path.getsize(path)
        h = hashlib.sha1(str(size).encode())
        with open(path, "rb") as f:
            h.update(f.read(1 << 20))
            if size > 2 << 20:
                f.seek(-(1 << 20), os.SEEK_END)
                h.update(f.read(1 << 20))
        return h.hexdigest()[:16]
    except OSError:
        return None


def stock_sidecars(work_folder):
    """Stock clip ids from the download sidecars the pipeline writes (pixabay.py and friends)."""
    found = []
    for root, dirs, files in os.walk(work_folder):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in ("exports", "node_modules")]
        for name in files:
            if not name.endswith(".json") or name == "edit_manifest.json":
                continue
            p = os.path.join(root, name)
            try:
                if os.path.getsize(p) > 200000:
                    continue
                with open(p, encoding="utf-8") as f:
                    d = json.load(f)
            except (OSError, ValueError):
                continue
            if isinstance(d, dict) and d.get("id") is not None and (d.get("pageURL") or d.get("url")):
                page = str(d.get("pageURL") or d.get("url"))
                src = "pixabay" if "pixabay" in page else "magnific" if ("magnific" in page or "freepik" in page) else "stock"
                found.append({"source": src, "id": str(d["id"]), "page": page})
    return found


def cmd_log(a):
    work = os.path.abspath(a.work_folder)
    manifest_path = a.manifest or os.path.join(work, "work", "edit_manifest.json")
    m = {}
    if os.path.exists(manifest_path):
        with open(manifest_path, encoding="utf-8") as f:
            m = json.load(f)
    else:
        print("warning: no %s; logging only what the sidecars show" % manifest_path, file=sys.stderr)

    broll = list(m.get("broll") or [])
    for b in broll:
        f = b.get("file")
        if f:
            p = f if os.path.isabs(f) else os.path.join(work, f)
            h = file_hash(p)
            if h:
                b["hash"] = h
    have = {(b.get("source"), str(b.get("id"))) for b in broll if b.get("id") is not None}
    for s in stock_sidecars(work):
        if (s["source"], s["id"]) not in have and ("stock", s["id"]) not in have:
            broll.append(s)

    entry = {
        "job": a.job,
        "date": datetime.date.today().isoformat(),
        "workdir": work,
        "broll": broll,
        "effects": m.get("effects") or {},
        "captions": m.get("captions") or {},
        "music": m.get("music") or {},
    }
    if m.get("reused_from"):
        entry["reused_from"] = m["reused_from"]
    with open(os.path.join(a.client_dir, HISTORY), "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print("logged %s: %d B-roll, effects %s, captions %s" % (
        a.job, len(broll), "yes" if entry["effects"] else "none", entry["captions"].get("style", "none")))


def _values(x):
    if isinstance(x, list):
        return [str(v) for v in x if v]
    return [str(x)] if x else []


def cmd_used(a):
    hist = read_history(a.client_dir)[-a.last:] if a.last > 0 else []
    used = {"broll_ids": [], "broll_hashes": [], "broll_files": [], "queries": [], "transitions": [], "zoom": [],
            "grade": [], "ae_scripts": [], "other_effects": [], "caption_styles_newest_first": [], "caption_details": [],
            "music": [], "sfx": []}

    def add(key, v):
        if v and v not in used[key]:
            used[key].append(v)

    for h in reversed(hist):
        for b in h.get("broll") or []:
            if b.get("id") is not None:
                add("broll_ids", "%s:%s" % (b.get("source", "?"), b["id"]))
            add("broll_hashes", b.get("hash"))
            if b.get("file"):
                add("broll_files", os.path.basename(b["file"]))
            add("queries", b.get("query"))
        e = h.get("effects") or {}
        for v in _values(e.get("transitions")):
            add("transitions", v)
        for k in ("zoom", "grade"):
            for v in _values(e.get(k)):
                add(k, v)
        for v in _values(e.get("ae_scripts")):
            add("ae_scripts", v)
        for v in _values(e.get("other")):
            add("other_effects", v)
        c = h.get("captions") or {}
        add("caption_styles_newest_first", c.get("style"))
        detail = ", ".join("%s=%s" % (k, c[k]) for k in ("fonts", "animation", "box") if c.get(k))
        add("caption_details", detail)
        mu = h.get("music") or {}
        add("music", mu.get("track"))
        for v in _values(mu.get("sfx")):
            add("sfx", v)

    if a.json:
        print(json.dumps({"videos": [h.get("job") for h in reversed(hist)], **used}, indent=2, ensure_ascii=False))
        return
    if not hist:
        print("No earlier videos logged for this client: everything is free to use.")
        return
    print("Last %d video(s), newest first: %s" % (len(hist), ", ".join(str(h.get("job")) for h in reversed(hist))))
    print("Pick NONE of these again unless the editor asks to reuse them.\n")
    for k, v in used.items():
        if v:
            print("%s:\n  %s" % (k, "\n  ".join(v)))
    print("\nCaption style: avoid at least the 3 newest above.")


def cmd_show(a):
    needle = a.job.lower()
    for h in reversed(read_history(a.client_dir)):
        if needle in str(h.get("job", "")).lower() or needle in str(h.get("workdir", "")).lower():
            print(json.dumps(h, indent=2, ensure_ascii=False))
            return
    sys.exit("No logged video matches %r" % a.job)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    u = sub.add_parser("used")
    u.add_argument("client_dir")
    u.add_argument("--last", type=int, default=10)
    u.add_argument("--json", action="store_true")
    s = sub.add_parser("show")
    s.add_argument("client_dir")
    s.add_argument("job")
    lg = sub.add_parser("log")
    lg.add_argument("client_dir")
    lg.add_argument("work_folder")
    lg.add_argument("--job", required=True)
    lg.add_argument("--manifest")
    a = p.parse_args()
    if not os.path.isfile(os.path.join(a.client_dir, "client.md")):
        sys.exit("Not a client profile folder (no client.md): %s" % a.client_dir)
    {"used": cmd_used, "show": cmd_show, "log": cmd_log}[a.cmd](a)


if __name__ == "__main__":
    main()
