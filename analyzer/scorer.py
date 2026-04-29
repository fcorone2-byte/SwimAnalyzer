"""
scorer.py — Personalized optimality scoring engine.

Benchmarks are adjusted per swimmer biometrics and experience level.
All thresholds sourced from competitive swimming biomechanics research.
"""

from dataclasses import dataclass


@dataclass
class MetricScore:
    name: str
    value: float
    unit: str
    score: int          # 0-100
    status: str         # "optimal" | "acceptable" | "suboptimal"
    target_low: float
    target_high: float
    feedback: str
    priority: str       # "high" | "medium" | "low"


def _score(value: float, lo: float, hi: float) -> int:
    """Score a metric 0-100 based on how close it is to the target range."""
    if value == 0:
        return 0
    if lo <= value <= hi:
        return 100
    margin = (hi - lo) * 0.6
    if value < lo:
        deficit = lo - value
    else:
        deficit = value - hi
    return max(0, int(100 - (deficit / max(margin, 0.01)) * 45))


def _status(score: int) -> str:
    if score >= 80:
        return "optimal"
    if score >= 55:
        return "acceptable"
    return "suboptimal"


def build_benchmarks(height_m: float, weight_kg: float, level: str, stroke: str) -> dict:
    """
    Return personalized benchmark ranges for each metric.
    Benchmarks scale with height (longer levers = lower stroke rate, more DPS)
    and level (higher level = tighter, higher targets).
    """
    h_factor = height_m / 1.75   # normalized to 175cm

    level_speed = {
        "beginner":     (0.9,  1.35),
        "intermediate": (1.3,  1.75),
        "competitive":  (1.65, 2.05),
        "elite":        (1.95, 2.40),
    }
    level_spm = {
        "beginner":     (32, 48),
        "intermediate": (40, 56),
        "competitive":  (48, 62),
        "elite":        (52, 68),
    }
    stroke_spm_adj = {
        "freestyle":    1.0,
        "backstroke":   1.0,
        "butterfly":    0.85,
        "breaststroke": 0.7,
    }

    speed_lo, speed_hi = level_speed.get(level, (1.3, 1.75))
    spm_lo, spm_hi = level_spm.get(level, (40, 56))
    spm_adj = stroke_spm_adj.get(stroke, 1.0)
    spm_lo *= spm_adj
    spm_hi *= spm_adj

    return {
        "top_speed_ms": (round(speed_lo, 2), round(speed_hi, 2)),
        "stroke_rate_spm": (round(spm_lo), round(spm_hi)),
        "underwater_distance_m": (7.0 * h_factor, 15.0 * h_factor),
        "propulsive_force_n": (weight_kg * 7, weight_kg * 14),
        "distance_per_stroke_m": (round(1.7 * h_factor, 2), round(2.6 * h_factor, 2)),
        "body_roll_deg": (38, 58) if stroke in ("freestyle", "backstroke") else (10, 30),
        "dive_angle_deg": (35, 50),
    }


def score_metrics(
    metrics: dict,
    phase_summary: dict,
    height_m: float,
    weight_kg: float,
    level: str,
    stroke: str,
) -> dict:
    """
    Score all metrics and return a full report dict.
    """
    bm = build_benchmarks(height_m, weight_kg, level, stroke)
    results: list[MetricScore] = []

    # --- Top speed ---
    v = metrics["top_speed_ms"]
    lo, hi = bm["top_speed_ms"]
    s = _score(v, lo, hi)
    if v < lo:
        fb = f"Top speed of {v} m/s is below your target of {lo}–{hi} m/s. Focus on a stronger underwater kick and pull-through."
    elif v > hi:
        fb = f"Excellent speed of {v} m/s — above the target range. Ensure you can sustain this without early fatigue."
    else:
        fb = f"Top speed of {v} m/s is right in the optimal range. Well done."
    results.append(MetricScore("Top speed", v, "m/s", s, _status(s), lo, hi, fb, "high"))

    # --- Stroke rate ---
    v = metrics["stroke_rate_spm"]
    lo, hi = bm["stroke_rate_spm"]
    s = _score(v, lo, hi)
    if v < lo:
        fb = f"Stroke rate of {v} spm is low. Try to increase cadence toward {int(lo)}–{int(hi)} spm for {stroke}."
    elif v > hi:
        fb = f"Stroke rate of {v} spm is too high — you may be sacrificing distance-per-stroke. Slow down and extend your reach."
    else:
        fb = f"Stroke rate of {v} spm is perfectly calibrated for {stroke}."
    results.append(MetricScore("Stroke rate", v, "spm", s, _status(s), lo, hi, fb, "high"))

    # --- Underwater distance ---
    v = metrics["underwater_distance_m"]
    lo, hi = bm["underwater_distance_m"]
    lo, hi = round(lo, 1), round(hi, 1)
    s = _score(v, lo, hi)
    if v < lo:
        fb = f"Only {v}m underwater. Extend your dolphin kicks to {lo}–{hi}m — subsurface is faster than swimming at the surface."
    elif v > hi:
        fb = f"{v}m underwater may cause oxygen debt. Most swimmers peak at {hi}m before surface swimming becomes more efficient."
    else:
        fb = f"Underwater distance of {v}m is in the optimal window. Your streamline phase is strong."
    results.append(MetricScore("Underwater distance", v, "m", s, _status(s), lo, hi, fb, "high"))

    # --- Dive angle ---
    v = metrics["dive_angle_deg"]
    lo, hi = bm["dive_angle_deg"]
    s = _score(v, lo, hi)
    if v < lo:
        fb = f"Dive angle of {v}° is too shallow — you'll enter near the surface and create drag. Aim for {lo}–{hi}°."
    elif v > hi:
        fb = f"Dive angle of {v}° is too steep. A steep entry kills momentum. Target {lo}–{hi}°."
    else:
        fb = f"Dive angle of {v}° is textbook — clean entry with minimal splash resistance."
    results.append(MetricScore("Dive angle", v, "°", s, _status(s), lo, hi, fb, "medium"))

    # --- Distance per stroke ---
    v = metrics["distance_per_stroke_m"]
    lo, hi = bm["distance_per_stroke_m"]
    s = _score(v, lo, hi)
    if v < lo:
        fb = f"Distance per stroke of {v}m is low. Focus on full arm extension, a high elbow catch, and a strong finish."
    elif v > hi:
        fb = f"Excellent DPS of {v}m — you're getting great propulsion per cycle."
    else:
        fb = f"Distance per stroke of {v}m is solid for your height and level."
    results.append(MetricScore("Distance per stroke", v, "m/stroke", s, _status(s), lo, hi, fb, "medium"))

    # --- Body roll ---
    v = metrics["body_roll_deg"]
    lo, hi = bm["body_roll_deg"]
    s = _score(v, lo, hi)
    if stroke in ("freestyle", "backstroke"):
        if v < lo:
            fb = f"Body roll of {v}° is insufficient. More hip rotation engages your core and reduces shoulder strain."
        elif v > hi:
            fb = f"Over-rotating at {v}° introduces lateral drag. Keep roll between {lo}–{hi}°."
        else:
            fb = f"Body roll of {v}° shows great hip-shoulder coordination."
    else:
        fb = f"Body symmetry looks good for {stroke}."
    results.append(MetricScore("Body roll", v, "°", s, _status(s), lo, hi, fb, "low"))

    # --- Propulsive force ---
    v = metrics["propulsive_force_n"]
    lo, hi = bm["propulsive_force_n"]
    s = _score(v, lo, hi)
    fb = f"Estimated propulsive force of {v}N (approximated from acceleration). " + (
        "Consider strength training to increase pull power." if v < lo else
        "Strong propulsion detected — ensure technique is maintained under fatigue." if v > hi else
        "Force output is well within target range."
    )
    results.append(MetricScore("Propulsive force (est.)", v, "N", s, _status(s), lo, hi, fb, "low"))

    # --- Overall score (weighted) ---
    weights = {"high": 0.28, "medium": 0.18, "low": 0.08}
    total_weight = sum(weights[r.priority] for r in results)
    overall = int(sum(r.score * weights[r.priority] for r in results) / total_weight)

    if overall >= 85:
        verdict = "Optimal"
        verdict_detail = "This swim demonstrates excellent technique across all phases."
    elif overall >= 70:
        verdict = "Good"
        verdict_detail = "Solid swim with a few areas to refine."
    elif overall >= 55:
        verdict = "Needs work"
        verdict_detail = "Key technique issues identified — focus on the high-priority feedback below."
    else:
        verdict = "Suboptimal"
        verdict_detail = "Significant improvements needed. Consider working with a coach on fundamentals."

    return {
        "overall_score": overall,
        "verdict": verdict,
        "verdict_detail": verdict_detail,
        "metric_scores": [
            {
                "name": r.name,
                "value": r.value,
                "unit": r.unit,
                "score": r.score,
                "status": r.status,
                "target_low": r.target_low,
                "target_high": r.target_high,
                "feedback": r.feedback,
                "priority": r.priority,
            }
            for r in results
        ],
        "phase_summary": phase_summary,
        "benchmarks": {k: list(v) for k, v in bm.items()},
    }
