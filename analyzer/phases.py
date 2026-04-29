"""
phases.py — Segment a swim into: dive, underwater, swimming phases.

Strategy:
  - Dive:        Spine nearly horizontal → steep downward angle, body fully visible, rapid Y descent
  - Underwater:  Body center Y is high in frame (deep), wrists close together (streamline/dolphin)
  - Swimming:    Body near surface, alternating wrist motion detected (stroke cycle)
"""

import numpy as np
from pose import FramePose, get_body_center, get_spine_angle, get_midpoint
from dataclasses import dataclass


@dataclass
class PhaseResult:
    phase: str          # "dive" | "underwater" | "swimming" | "unknown"
    frame_idx: int
    timestamp: float
    confidence: float   # 0–1


def _wrist_spread(pose: FramePose) -> float:
    """Horizontal distance between wrists (normalized). Small = streamlined."""
    if "left_wrist" not in pose.landmarks or "right_wrist" not in pose.landmarks:
        return 0.5
    lx = pose.landmarks["left_wrist"][0]
    rx = pose.landmarks["right_wrist"][0]
    return abs(rx - lx)


def _body_y(pose: FramePose) -> float:
    """Body center Y position (0=top, 1=bottom of frame)."""
    center = get_body_center(pose)
    return center[1] if center else 0.5


def classify_frame(pose: FramePose, prev_y: float, frame_h_hint: float = 1.0) -> PhaseResult:
    """Classify a single frame into a swim phase."""
    if not pose.detected:
        return PhaseResult("unknown", pose.frame_idx, pose.timestamp, 0.0)

    spine = get_spine_angle(pose)
    body_y = _body_y(pose)
    wrist_spread = _wrist_spread(pose)
    y_velocity = body_y - prev_y  # positive = moving down in frame

    # --- Dive detection ---
    # Spine steeply angled, body rapidly moving downward/forward
    if spine is not None and abs(spine) > 25 and y_velocity > 0.01:
        conf = min(1.0, abs(spine) / 60)
        return PhaseResult("dive", pose.frame_idx, pose.timestamp, conf)

    # --- Underwater detection ---
    # Body high in frame (y < 0.45), wrists close together (streamlined)
    if body_y < 0.45 and wrist_spread < 0.18:
        conf = min(1.0, (0.45 - body_y) * 4 + (0.18 - wrist_spread) * 3)
        return PhaseResult("underwater", pose.frame_idx, pose.timestamp, conf)

    # --- Swimming detection ---
    # Body near surface (y > 0.35), wrists spread alternately
    if body_y > 0.35 and wrist_spread > 0.1:
        conf = min(1.0, (body_y - 0.35) * 3)
        return PhaseResult("swimming", pose.frame_idx, pose.timestamp, conf)

    return PhaseResult("unknown", pose.frame_idx, pose.timestamp, 0.3)


def segment_phases(frames: list[FramePose]) -> list[PhaseResult]:
    """
    Run phase classification over all frames and smooth the result
    using a majority-vote rolling window to remove flickering.
    """
    raw = []
    prev_y = 0.5
    for f in frames:
        result = classify_frame(f, prev_y)
        raw.append(result)
        if f.detected:
            c = get_body_center(f)
            if c:
                prev_y = c[1]

    # Smooth with a window of 5 frames
    smoothed = []
    window = 5
    phases_seq = [r.phase for r in raw]
    for i, r in enumerate(raw):
        lo = max(0, i - window // 2)
        hi = min(len(phases_seq), i + window // 2 + 1)
        window_phases = [p for p in phases_seq[lo:hi] if p != "unknown"]
        if window_phases:
            from collections import Counter
            majority = Counter(window_phases).most_common(1)[0][0]
            smoothed.append(PhaseResult(majority, r.frame_idx, r.timestamp, r.confidence))
        else:
            smoothed.append(r)

    return smoothed


def summarize_phases(phase_results: list[PhaseResult], fps: float = 30.0) -> dict:
    """
    Return timing summary of each phase.
    {
      "dive":        {"start": 0.0, "end": 0.8, "duration": 0.8},
      "underwater":  {"start": 0.8, "end": 3.2, "duration": 2.4},
      "swimming":    {"start": 3.2, "end": 45.0, "duration": 41.8},
    }
    """
    summary = {}
    for r in phase_results:
        p = r.phase
        if p == "unknown":
            continue
        if p not in summary:
            summary[p] = {"start": r.timestamp, "end": r.timestamp}
        else:
            summary[p]["end"] = r.timestamp

    for p in summary:
        summary[p]["duration"] = round(summary[p]["end"] - summary[p]["start"], 2)

    return summary
