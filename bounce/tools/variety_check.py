"""Camera variety in plan.json (user, 2026-12-08: "too many shots where characters are simply standing in the middle
of the screen. We need more close-ups, dramatic low angles, reaction shots, overhead perspectives and shots that
demonstrate the scale of the consequences").

Measured on the bot's videos before this rule: 55 of 67 shots in promise_gold were medium + chest height.

    problems(plan) -> list of strings (each one counts as a check problem)

Only hand-written shots ("shots" in a beat) are counted; beats left to automatic coverage already rotate
sizes and angles. Sizes: wide | medium | close | xclose. Heights: ground (low, looking up) | chest | high | top
(overhead).
"""
LIMITS = dict(max_eye_medium=0.40, min_close=0.20, min_low=3, min_high=2, min_wide=2)


def _shots(plan):
    out = []
    for i, b in enumerate(plan.get("beats", [])):
        for s in b.get("shots") or []:
            on = s.get("on")
            out.append(dict(beat=i, size=s.get("size", "medium"), height=s.get("height", "chest"),
                            on=repr(on), az=s.get("az", 0)))
    return out


def problems(plan, L=LIMITS):
    sh = _shots(plan)
    if len(sh) < 8:                       # a short or auto-staged plan: nothing to judge
        return []
    n = len(sh)
    eye_med = sum(1 for s in sh if s["size"] == "medium" and s["height"] == "chest")
    close = sum(1 for s in sh if s["size"] in ("close", "xclose"))
    low = sum(1 for s in sh if s["height"] == "ground")
    high = sum(1 for s in sh if s["height"] in ("high", "top"))
    wide = sum(1 for s in sh if s["size"] == "wide")
    p = []
    if eye_med > L["max_eye_medium"] * n:
        p.append("CAMERA: %d of %d shots are medium at chest height (max %d%%): turn some into close-up reactions, "
                 "low angles (height ground) or overhead (top)" % (eye_med, n, L["max_eye_medium"] * 100))
    if close < L["min_close"] * n:
        p.append("CAMERA: only %d close-ups of %d shots (min %d%%): give every reaction and every key object "
                 "a close or xclose shot" % (close, n, L["min_close"] * 100))
    if low < L["min_low"]:
        p.append("CAMERA: %d low-angle shots (min %d): height ground on danger, power and impacts"
                 % (low, L["min_low"]))
    if high < L["min_high"]:
        p.append("CAMERA: %d high/overhead shots (min %d): height high or top to show the scale of the consequences"
                 % (high, L["min_high"]))
    if wide < L["min_wide"]:
        p.append("CAMERA: %d wide shots (min %d): show how big the consequence has become (after the hook)"
                 % (wide, L["min_wide"]))
    for a, b in zip(sh, sh[1:]):
        if (a["size"], a["height"], a["on"]) == (b["size"], b["height"], b["on"]) and abs(a["az"] - b["az"]) < 30:
            p.append("CAMERA: beat %d -> %d repeats the same composition (%s %s on %s): change size, height or "
                     "angle" % (a["beat"], b["beat"], a["size"], a["height"], a["on"]))
    return p


if __name__ == "__main__":
    import json
    import sys
    for f in sys.argv[1:]:
        r = problems(json.load(open(f, encoding="utf8")))
        print(f, len(r))
        for x in r:
            print("   ", x)
