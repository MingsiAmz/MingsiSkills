#!/usr/bin/env python3
"""Read-only audit of a Blockbench rig animation (keyframes, continuity, looping).

Checks numeric channels and handoff invariants. It does not evaluate Molang, pose a
skinned mesh, prove foot contact, or certify any Minecraft runtime's animation support.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
from collections import defaultdict
from pathlib import Path


def _lerp(a, b, f):
    return [x + (y - x) * f for x, y in zip(a, b)]


def _sample(keyframes, t):
    """Piecewise linear sample; keyframes are validated before this is called."""
    if t <= keyframes[0]["time"]:
        return keyframes[0]["data"]
    if t >= keyframes[-1]["time"]:
        return keyframes[-1]["data"]
    for a, b in zip(keyframes, keyframes[1:]):
        if a["time"] <= t <= b["time"]:
            dt = b["time"] - a["time"]
            return list(a["data"]) if dt == 0 else _lerp(a["data"], b["data"], (t - a["time"]) / dt)
    raise AssertionError("unreachable")


def audit(model_path, clip=None, fps=None, samples=None, abrupt=55.0, accel=70.0):
    data = json.loads(Path(model_path).read_text(encoding="utf-8"))
    animations = data.get("animations") or []
    errors, warnings = [], []
    if not animations:
        return {"ok": False, "errors": ["project has no animations"], "warnings": warnings}
    if clip:
        matches = [a for a in animations if a.get("name") == clip]
        if len(matches) != 1:
            return {"ok": False, "errors": [f"expected exactly one animation named {clip!r}, got {len(matches)}"], "warnings": warnings}
        anim = matches[0]
    elif len(animations) == 1:
        anim = animations[0]
    else:
        return {"ok": False, "errors": [f"{len(animations)} animations exist; pass --clip"] , "warnings": warnings}

    name = anim.get("name", "")
    length = anim.get("length")
    loop = anim.get("loop", "once")
    if not isinstance(length, (int, float)) or not math.isfinite(length) or length <= 0:
        errors.append(f"invalid length: {length!r}")
        length = 0.0
    if fps is None:
        fps = anim.get("snapping") if anim.get("snapping") else 24
    if not isinstance(fps, (int, float)) or fps <= 0:
        errors.append(f"invalid fps: {fps!r}")
        fps = 24.0
    try:
        fps = float(fps)
    except (TypeError, ValueError):
        errors.append(f"invalid fps: {fps!r}")
        fps = 24.0
    if not fps.is_integer():
        warnings.append(f"fractional fps: {fps}")
    fps = float(fps)
    if samples is None:
        samples = int(round(length * fps)) + 1 if length > 0 else 0
    if samples < 2 and length > 0:
        errors.append("samples must be at least 2")
    times = [length * i / (samples - 1) for i in range(samples)] if samples >= 2 and length > 0 else []

    groups = [g.get("name") for g in data.get("groups") or []]
    group_by_uuid = {g.get("uuid"): g.get("name") for g in data.get("groups") or [] if g.get("uuid")}
    animators = anim.get("animators") or {}
    channel_rows = []
    all_values = {}
    total_keys = 0
    by_animator = defaultdict(list)
    animated_names = set()
    for auuid, animator in animators.items():
        # Blockbench native files key animators by the target group UUID and also
        # carry the display name; accept plain names too for fixture portability.
        aname = group_by_uuid.get(auuid) or (animator or {}).get("name") or auuid
        animated_names.add(aname)
        if aname not in groups:
            errors.append(f"animator {auuid!r} has no matching group")
        frames = (animator or {}).get("keyframes") or []
        by_channel = defaultdict(list)
        total_keys += len(frames)
        for i, k in enumerate(frames):
            channel = k.get("channel")
            time = k.get("time")
            value = k.get("data")
            if value is None and isinstance(k.get("data_points"), list):
                points = k["data_points"]
                if len(points) != 1 or not isinstance(points[0], dict):
                    errors.append(f"{aname}[{i}] {channel} needs exactly one x/y/z data point")
                    continue
                try:
                    value = [float(points[0][axis]) for axis in ("x", "y", "z")]
                except (KeyError, TypeError, ValueError):
                    errors.append(f"{aname}[{i}] {channel} data_points cannot be parsed as x/y/z numbers")
                    continue
            if channel not in ("rotation", "position", "scale"):
                errors.append(f"{aname}[{i}] has unsupported/unknown channel {channel!r}")
                continue
            if not isinstance(time, (int, float)) or not math.isfinite(time) or time < -1e-9 or time > length + 1e-9:
                errors.append(f"{aname}[{i}] time {time!r} leaves [0,{length}]")
                continue
            if k.get("interpolation", "linear") != "linear":
                warnings.append(f"{aname}[{i}] uses non-linear interpolation {k.get('interpolation')!r}; sampled as linear")
            if not isinstance(value, (list, tuple)) or len(value) != 3 or not all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) for v in value):
                errors.append(f"{aname}[{i}] {channel} data is not three finite numbers")
                continue
            by_channel[channel].append({"time": float(time), "data": [float(v) for v in value], "interpolation": k.get("interpolation", "linear")})
        for channel, keys in by_channel.items():
            by_animator[aname].append(channel)
            keys.sort(key=lambda k: k["time"])
            unique_times = {round(k["time"], 7) for k in keys}
            if len(unique_times) != len(keys):
                errors.append(f"{aname}/{channel}: duplicate time keys")
                # Collapse duplicates to the last value so sampling can proceed.
                dedup = {}
                for k in keys:
                    dedup[round(k["time"], 7)] = k
                keys = [dedup[t] for t in sorted(dedup)]
            if keys[0]["time"] > 1e-6 or keys[-1]["time"] < length - 1e-6:
                errors.append(f"{aname}/{channel}: does not span the whole clip")
            if keys[0]["time"] > 1e-6:
                warnings.append(f"{aname}/{channel}: first key starts at {keys[0]['time']}")
            axis_min = [min(k["data"][i] for k in keys) for i in range(3)]
            axis_max = [max(k["data"][i] for k in keys) for i in range(3)]
            keyed_samples = [_sample(keys, t) for t in times]
            all_values[(aname, channel)] = keyed_samples
            max_step = 0.0
            max_jerk = 0.0
            deltas = []
            if len(times) > 1:
                for a, b in zip(keyed_samples, keyed_samples[1:]):
                    delta = [y - x for x, y in zip(a, b)]
                    deltas.append(delta)
                    max_step = max(max_step, max(abs(n) for n in delta))
                for a, b in zip(deltas, deltas[1:]):
                    max_jerk = max(max_jerk, max(abs(y - x) for x, y in zip(a, b)))
            first_last = max(abs(x - y) for x, y in zip(keyed_samples[0], keyed_samples[-1])) if times else None
            if loop == "loop" and first_last is not None and first_last > 1e-6:
                errors.append(f"{aname}/{channel}: loop endpoints differ by {first_last:.6g}")
            limit = abrupt if channel in ("rotation", "position") else None
            if limit is not None and max_step > limit:
                warnings.append(f"{aname}/{channel}: large step between samples {max_step:.3g} (limit {limit}); check timing/gimbal/pivot")
            if limit is not None and max_jerk > accel:
                warnings.append(f"{aname}/{channel}: abrupt sampled change {max_jerk:.3g} (limit {accel}); inspect keys")
            channel_rows.append({
                "animator": aname, "channel": channel, "keys": len(keys),
                "first_value": keys[0]["data"], "last_value": keys[-1]["data"],
                "min": axis_min, "max": axis_max,
                "max_abs_sample_step": round(max_step, 6), "max_abs_sample_acceleration": round(max_jerk, 6),
                "loop_endpoint_max_abs_diff": None if first_last is None else round(first_last, 9),
            })
    if not animators:
        errors.append("animation has no animators")
    nonanimated = [g for g in groups if g not in animated_names]
    if nonanimated:
        warnings.append(f"groups without animated channels: {nonanimated}")
    for g, chans in by_animator.items():
        dup = sorted({c for c in chans if chans.count(c) > 1})
        if dup:
            warnings.append(f"{g}: multiple keyframe objects for channel(s) {dup}")
    report = {
        "ok": not errors,
        "model": str(Path(model_path).resolve()),
        "clip": {"name": name, "length": length, "loop": loop, "fps_for_audit": fps, "samples": len(times)},
        "counts": {"groups": len(groups), "animators": len(animators), "keyframes": total_keys, "channels": len(channel_rows),
                   "nonanimated_groups": nonanimated},
        "channels": channel_rows,
        "warnings": warnings, "errors": errors,
        "limitations": ["Sampled deltas are heuristic, not a game-engine preview. Foot contact, pivots, overlap and target-runtime support require separate checks."],
    }
    return report


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("model", help="Blockbench .bbmodel")
    ap.add_argument("--clip", help="exact animation name; optional when only one exists")
    ap.add_argument("--fps", type=float, help="audit sampling rate; default is clip.snapping or 24")
    ap.add_argument("--samples", type=int, help="total evenly spaced samples including both endpoints")
    ap.add_argument("--abrupt", type=float, default=55.0, help="warn when consecutive samples move by more than this")
    ap.add_argument("--accel", type=float, default=70.0, help="warn on step-to-step change above this")
    ap.add_argument("--output", help="write JSON report here (UTF-8)")
    a = ap.parse_args(argv)
    report = audit(a.model, a.clip, a.fps, a.samples, a.abrupt, a.accel)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if a.output:
        Path(a.output).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
