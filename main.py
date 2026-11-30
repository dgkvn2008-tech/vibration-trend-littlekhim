"""Vibration trend classification and onset estimation (make.fun bounty).

Reads every <id>.in JSON line in MAKEFUN_INPUT_DIR (default /input) and writes {"label", "onset_time"} to
<id>.out in MAKEFUN_OUTPUT_DIR (default /output). Standard library only.

Pipeline: drop inactive floor readings -> drop isolated glitches -> rules A/B -> robust smoothed log baseline ->
pre-change level from the early series -> find where the baseline departs for good -> classify the shape after it.
"""
import json
import math
import os
import statistics as st

IN = os.environ.get('MAKEFUN_INPUT_DIR', '/input')
OUT = os.environ.get('MAKEFUN_OUTPUT_DIR', '/output')


def med(xs):
    return st.median(xs) if xs else 0.0


def active_split(t, v):
    """Inactive periods log low floor readings: anything far under the typical level is inactive."""
    m = med(v)
    keep = [i for i in range(len(v)) if v[i] > 0.3 * m]
    return keep


def drop_glitches(t, lv):
    """An isolated reading far from both neighbours' level (in log space) is a sensor glitch."""
    n = len(lv)
    out = []
    for i in range(n):
        lo, hi = max(0, i - 3), min(n, i + 4)
        nb = [lv[j] for j in range(lo, hi) if j != i]
        if len(nb) >= 2:
            m = med(nb)
            spread = med([abs(x - m) for x in nb]) + 0.05
            if abs(lv[i] - m) > max(0.35, 6 * spread):
                # isolated if its immediate neighbours do not share the jump
                left = lv[i - 1] if i > 0 else m
                right = lv[i + 1] if i + 1 < n else m
                if abs(left - m) < abs(lv[i] - m) / 2 and abs(right - m) < abs(lv[i] - m) / 2:
                    continue
        out.append(i)
    return out


def smooth(t, lv, days=3.0):
    """Rolling median over a centred time window, widened to at least 5 readings."""
    n = len(t)
    s = []
    for i in range(n):
        idx = [j for j in range(n) if abs(t[j] - t[i]) <= days / 2]
        if len(idx) < 5:
            idx = sorted(range(n), key=lambda j: abs(t[j] - t[i]))[:5]
        s.append(med([lv[j] for j in idx]))
    return s


def classify(t, v):
    act = active_split(t, v)
    ta_full = [t[i] for i in act]
    if len(act) < 15 or (ta_full[-1] - ta_full[0]) < 14:
        return 'insufficient_data', None
    lv_full = [math.log(v[i]) for i in act]
    keep = drop_glitches(ta_full, lv_full)
    # restart transients: readings in the first 1.5 days after a gap of 3+ days (inactive or silent) run high
    resume = [ta_full[i] for i in range(1, len(ta_full)) if ta_full[i] - ta_full[i - 1] >= 3]
    trimmed = [i for i in keep if not any(0 <= ta_full[i] - r < 1.5 for r in resume)]
    if len(trimmed) >= 15:
        keep = trimmed
    ta = [ta_full[i] for i in keep]
    lv = [lv_full[i] for i in keep]
    if len(ta) < 15:
        return 'insufficient_data', None
    s = smooth(ta, lv, 5.0)
    n = len(ta)

    # departure: the first reading (with 6+ before it) above the 90th percentile of everything before it that
    # stays above that level all the way to the highest point after it. Percentile, not max, so a brief early
    # transient or a recurring higher operating level does not hide the real change.
    def first_departure(level_of):
        for k in range(6, n):
            upper = level_of(s[:k])
            if s[k] <= upper:
                continue
            p = max(range(k, n), key=lambda i: s[i])
            if min(s[k:p + 1]) > upper and s[p] - med(s[:k]) > 0.18:
                return k
        return None

    # strict pass first: clear every level seen before by 5%, so a return to an earlier operating level is not
    # taken for the change; then the percentile pass, which tolerates a brief early transient.
    level_of = lambda pre: max(pre) + 0.05
    j = first_departure(level_of)
    if j is None:
        level_of = lambda pre: sorted(pre)[int(0.9 * (len(pre) - 1))] + 0.02
        j = first_departure(level_of)
    if j is None:
        return 'no_change', None
    base = med(s[:j])
    peak_i = max(range(j, n), key=lambda i: s[i])
    peak = s[peak_i]
    end_lvl = med(s[-max(4, n // 8):])
    # still up at the end only if the end keeps most of the rise; otherwise it recovered (a spike)
    risen_at_end = (end_lvl - base) >= 0.45 * (peak - base)
    thr = base + 0.5 * (peak - base)
    # the 5-day median lags a sharp step: move the onset to the first raw reading near j whose next three readings
    # already sit past halfway to the new level
    post_lvl = med(lv[j:j + 7])
    # never walk back into a level the series already held before the change
    half = max(base + 0.5 * (post_lvl - base), level_of(s[:j]))
    k = j
    while k - 1 >= 6 and ta[j] - ta[k - 1] <= 6 and med(lv[k - 1:k + 2]) > half:
        k -= 1
    j = k
    onset = (ta[j - 1] + ta[j]) / 2

    post = [i for i in range(n) if ta[i] >= onset]
    before = [i for i in range(n) if ta[i] < onset]
    post_span = ta[post[-1]] - ta[post[0]] if post else 0

    # rule C: a departure only at the very end, with 2-5 elevated readings, less than 7 days old
    tail = [i for i in range(n) if lv[i] > thr and ta[i] >= onset]
    if risen_at_end and 2 <= len(tail) <= 5 and len(post) <= 6:
        mid = (ta[before[-1]] + ta[post[0]]) / 2 if before else ta[0]
        if ta_full[-1] - mid < 7:
            return 'insufficient_data', None

    if len(before) < 6 or len(post) < 7 or post_span < 14:
        # not a confirmed change
        if not risen_at_end and len(post) < 7:
            return 'no_change', None

    if not risen_at_end:
        return 'spike_recovery', round(onset, 4)

    # rising through the end, or a plateau? compare the last third of the post-change period with the middle
    p = [s[i] for i in post]
    tp = [ta[i] for i in post]
    third = max(3, len(p) // 3)
    last, middle = med(p[-third:]), med(p[len(p) // 3: len(p) - third] or p[:third])
    rise = peak - base
    if last - middle > 0.15 * rise and last >= peak - 0.1 * rise:
        return 'sustained_rise', round(onset, 4)
    return 'step_stable', round(onset, 4)


def main():
    os.makedirs(OUT, exist_ok=True)
    for name in sorted(os.listdir(IN)):
        if not name.endswith('.in'):
            continue
        with open(os.path.join(IN, name), encoding='utf-8') as f:
            d = json.loads(f.readline())
        try:
            label, onset = classify(d['timestamps'], d['values'])
        except Exception:
            label, onset = 'no_change', None
        with open(os.path.join(OUT, name[:-3] + '.out'), 'w', encoding='utf-8') as f:
            f.write(json.dumps({'label': label, 'onset_time': onset}) + '\n')


if __name__ == '__main__':
    main()
