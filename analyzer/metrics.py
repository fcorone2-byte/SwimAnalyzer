"""
metrics.py — Compute swim performance metrics from pose data.

All metrics are derived from keypoint positions + swimmer biometrics.
Real-world scale is estimated using the swimmer's known height vs.
their pixel height in frame.
"""

import numpy as np
from pose import FramePose, get_body_center, get_midpoint
from phases import PhaseResult


def estimate_scale(frames: list[FramePose], real_height_m: float) -> float:
    """
    Estimate meters-per-pixel using swimmer's known height.
    Finds the frame where the swimmer appears most upright/tallest.
    Returns scale factor (m/px). Assumes normalized coords (0-1) over frame height.
    We use a canonical frame height of 720px as reference.
    """
    frame_ref_px = 720.0
    pixel_heights = []
    for f in frames:
        if not f.detected:
            continue
        if "nose" in f.landmarks and "left_ankle" in f.landmarks:
            nose_y = f.landmarks["nose"][1]
            ankle_y = f.landmarks["left_ankle"][1]
            h_norm = abs(ankle_y - nose_y)
            if h_norm > 0.1:
                pixel_heights.append(h_norm * frame_ref_px)

    if not pixel_heights:
        return real_height_m / (720 * 0.6)  # fallback

    median_px_height = float(np.median(pixel_heights))
    return real_height_m / median_px_height  # m/px


def compute_velocity_profile(
    frames: list[FramePose],
    scale: float,
    sample_fps: float,
) -> list[dict]:
    """
    Compute instantaneous horizontal velocity for each frame.
    Returns list of {frame_idx, timestamp, velocity_ms, position_m}
    """
    velocities = []
    positions = []

    centers = []
    for f in frames:
        c = get_body_center(f)
        centers.append((f.frame_idx, f.timestamp, c))

    cum_x = 0.0
    for i in range(1, len(centers)):
        fi, ti, ci = centers[i]
        fp, tp, cp = centers[i - 1]
        if ci is None or cp is None:
            continue
        dx_norm = ci[0] - cp[0]
        frame_h_px = 720.0
        dx_m = dx_norm * frame_h_px * scale
        dt = ti - tp
        if dt <= 0:
            continue
        v = abs(dx_m / dt)
        cum_x += abs(dx_m)
        velocities.append({
            "frame_idx": fi,
            "timestamp": round(ti, 3),
            "velocity_ms": round(v, 3),
            "position_m": round(cum_x, 3),
        })

    return velocities


def compute_stroke_rate(
    frames: list[FramePose],
    phase_results: list[PhaseResult],
    sample_fps: float,
) -> float:
    """
    Estimate stroke rate (strokes per minute) during the swimming phase.
    Uses wrist Y-position periodicity via FFT to find dominant cycle frequency.
    """
    swim_frames = [
        f for f, p in zip(frames, phase_results)
        if p.phase == "swimming" and f.detected and "right_wrist" in f.landmarks
    ]

    if len(swim_frames) < 20:
        return 0.0

    wrist_y = np.array([f.landmarks["right_wrist"][1] for f in swim_frames])
    wrist_y -= wrist_y.mean()

    fft = np.fft.rfft(wrist_y)
    freqs = np.fft.rfftfreq(len(wrist_y), d=1.0 / sample_fps)

    # Ignore DC and very high freq noise
    valid = (freqs > 0.3) & (freqs < 3.5)
    if not valid.any():
        return 0.0

    peak_freq = freqs[valid][np.argmax(np.abs(fft)[valid])]
    spm = float(peak_freq * 60)
    return round(spm, 1)


def compute_underwater_distance(
    velocity_profile: list[dict],
    phase_results: list[PhaseResult],
) -> float:
    """
    Estimate distance covered during the underwater phase (meters).
    """
    phase_map = {p.frame_idx: p.phase for p in phase_results}
    uw_vels = [v for v in velocity_profile if phase_map.get(v["frame_idx"]) == "underwater"]

    if len(uw_vels) < 2:
        return 0.0

    total_dist = 0.0
    for i in range(1, len(uw_vels)):
        dt = uw_vels[i]["timestamp"] - uw_vels[i - 1]["timestamp"]
        avg_v = (uw_vels[i]["velocity_ms"] + uw_vels[i - 1]["velocity_ms"]) / 2
        total_dist += avg_v * dt

    return round(total_dist, 2)


def compute_propulsive_force(
    velocity_profile: list[dict],
    weight_kg: float,
) -> float:
    """
    Estimate average propulsive force (Newtons) during swimming phase.
    F = m * a, where acceleration is derived from velocity changes.
    This is an approximation — real force requires a load cell.
    """
    if len(velocity_profile) < 3:
        return 0.0

    velocities = np.array([v["velocity_ms"] for v in velocity_profile])
    timestamps = np.array([v["timestamp"] for v in velocity_profile])
    accelerations = np.abs(np.gradient(velocities, timestamps))

    # Use 75th percentile to capture peak propulsive bursts, not noise
    peak_acc = float(np.percentile(accelerations, 75))
    force = weight_kg * peak_acc
    return round(force, 1)


def compute_distance_per_stroke(
    stroke_rate_spm: float,
    velocity_profile: list[dict],
    phase_results: list[PhaseResult],
) -> float:
    """
    Distance per stroke = average swim speed / (stroke rate / 60)
    """
    if stroke_rate_spm <= 0:
        return 0.0

    phase_map = {p.frame_idx: p.phase for p in phase_results}
    swim_vels = [v["velocity_ms"] for v in velocity_profile if phase_map.get(v["frame_idx"]) == "swimming"]

    if not swim_vels:
        return 0.0

    avg_speed = float(np.median(swim_vels))
    strokes_per_sec = stroke_rate_spm / 60.0
    dps = avg_speed / strokes_per_sec if strokes_per_sec > 0 else 0.0
    return round(dps, 2)


def compute_body_roll(frames: list[FramePose], phase_results: list[PhaseResult]) -> float:
    """
    Average absolute shoulder roll angle during swimming phase (degrees).
    """
    from pose import get_shoulder_angle
    phase_map = {p.frame_idx: p.phase for p in phase_results}
    angles = []
    for f in frames:
        if phase_map.get(f.frame_idx) == "swimming" and f.detected:
            a = get_shoulder_angle(f)
            if a is not None:
                angles.append(abs(a))
    return round(float(np.median(angles)), 1) if angles else 0.0


def compute_dive_angle(frames: list[FramePose], phase_results: list[PhaseResult]) -> float:
    """
    Peak spine angle during the dive phase (degrees, magnitude).
    """
    from pose import get_spine_angle
    phase_map = {p.frame_idx: p.phase for p in phase_results}
    angles = []
    for f in frames:
        if phase_map.get(f.frame_idx) == "dive" and f.detected:
            a = get_spine_angle(f)
            if a is not None:
                angles.append(abs(a))
    return round(float(np.percentile(angles, 75)), 1) if angles else 0.0


def run_all_metrics(
    frames: list[FramePose],
    phase_results: list[PhaseResult],
    height_m: float,
    weight_kg: float,
    sample_fps: float,
) -> dict:
    """
    Master function — runs all metric computations and returns a clean dict.
    """
    scale = estimate_scale(frames, height_m)
    velocity_profile = compute_velocity_profile(frames, scale, sample_fps)

    stroke_rate = compute_stroke_rate(frames, phase_results, sample_fps)
    under_dist = compute_underwater_distance(velocity_profile, phase_results)
    force = compute_propulsive_force(velocity_profile, weight_kg)
    dps = compute_distance_per_stroke(stroke_rate, velocity_profile, phase_results)
    body_roll = compute_body_roll(frames, phase_results)
    dive_angle = compute_dive_angle(frames, phase_results)

    swim_vels = [v["velocity_ms"] for v in velocity_profile]
    top_speed = round(float(np.percentile(swim_vels, 90)), 2) if swim_vels else 0.0
    avg_speed = round(float(np.median(swim_vels)), 2) if swim_vels else 0.0

    return {
        "top_speed_ms": top_speed,
        "avg_speed_ms": avg_speed,
        "stroke_rate_spm": stroke_rate,
        "underwater_distance_m": under_dist,
        "propulsive_force_n": force,
        "distance_per_stroke_m": dps,
        "body_roll_deg": body_roll,
        "dive_angle_deg": dive_angle,
        "velocity_profile": velocity_profile,
        "scale_m_per_px": round(scale, 5),
    }
