#!/usr/bin/env python3
"""Check each Flow clip against its start keyframe: a Flow clip begins on its first_frame, so a clip whose opening
frame matches another job's keyframe (or none) is the wrong video. Compares 24x42 grey thumbnails (correlation).

    python3 verify_clips.py flow_jobs.json [more jobs files]
"""
import json, os, sys
from flow_ext import frame_print, MATCH_OK

def main():
    jobs = []
    for path in sys.argv[1:]:
        with open(path, encoding="utf-8") as f:
            jobs.extend(json.load(f))
    keys = {j["out"]: frame_print(j["first_frame"], False) for j in jobs if j.get("first_frame")}
    bad = 0
    for j in jobs:
        name = j["out"]
        if not os.path.exists(j["out"]):
            print(f"{name:22s} MISSING")
            bad += 1
            continue
        c = frame_print(name, True)
        if not c or (j.get("first_frame") and not keys[name]):
            print(f"{name:22s} UNREADABLE")
            bad += 1
            continue
        if not j.get("first_frame"):
            print(f"{name:22s} DECODED (no start frame)")
            continue
        scores = {n: sum(a * b for a, b in zip(c, k)) for n, k in keys.items() if k}
        best = max(scores, key=scores.get)
        own, best_s = scores[name], scores[best]
        ok = best_s == own and own >= MATCH_OK
        bad += not ok
        print(f"{name:22s} {'OK   ' if ok else 'WRONG'} match {own:.2f}" + ("" if ok else f" (closest: {best} {best_s:.2f})"))
    return 1 if bad else 0


if __name__ == "__main__":
    raise SystemExit(main())
