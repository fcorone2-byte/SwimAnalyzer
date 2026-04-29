"""
main.py — SwimAnalyzer Python backend entry point.

Called by the SwiftUI app via subprocess:
  python3 main.py --video /path/to/video.mp4 --profile '{"height_cm":178,...}'

Outputs a single JSON object to stdout. All errors go to stderr.
"""

import sys
import json
import argparse
import traceback

from pose import extract_poses
from phases import segment_phases, summarize_phases
from metrics import run_all_metrics
from scorer import score_metrics


def analyze(video_path: str, profile: dict) -> dict:
    height_m = profile["height_cm"] / 100.0
    weight_kg = profile["weight_kg"]
    level = profile.get("level", "intermediate")
    stroke = profile.get("stroke", "freestyle")

    # 1. Extract pose keypoints (sample every 2nd frame for speed)
    print("[1/4] Extracting pose keypoints...", file=sys.stderr)
    frames = extract_poses(video_path, sample_every=2)

    if not frames:
        raise ValueError("No frames could be extracted from the video.")

    detected = sum(1 for f in frames if f.detected)
    if detected < 10:
        raise ValueError(f"Pose detection failed on most frames ({detected}/{len(frames)} detected). "
                         "Ensure the swimmer is clearly visible from a side angle.")

    # Estimate FPS from frame timestamps
    if len(frames) > 1:
        sample_fps = (frames[-1].frame_idx - frames[0].frame_idx) / max(
            frames[-1].timestamp - frames[0].timestamp, 0.01
        )
    else:
        sample_fps = 15.0

    # 2. Segment into phases
    print("[2/4] Segmenting swim phases...", file=sys.stderr)
    phase_results = segment_phases(frames)
    phase_summary = summarize_phases(phase_results, fps=sample_fps)

    # 3. Compute metrics
    print("[3/4] Computing performance metrics...", file=sys.stderr)
    metrics = run_all_metrics(frames, phase_results, height_m, weight_kg, sample_fps)

    # 4. Score against benchmarks
    print("[4/4] Scoring against benchmarks...", file=sys.stderr)
    report = score_metrics(metrics, phase_summary, height_m, weight_kg, level, stroke)

    # Attach raw metrics to report for UI display
    report["raw_metrics"] = {
        k: v for k, v in metrics.items() if k != "velocity_profile"
    }
    report["velocity_profile"] = metrics["velocity_profile"]
    report["frames_analyzed"] = len(frames)
    report["frames_detected"] = detected
    report["profile"] = profile

    return report


def main():
    parser = argparse.ArgumentParser(description="SwimAnalyzer Python backend")
    parser.add_argument("--video", required=True, help="Path to swim video file")
    parser.add_argument("--profile", required=True, help="JSON string with swimmer profile")
    args = parser.parse_args()

    try:
        profile = json.loads(args.profile)
    except json.JSONDecodeError as e:
        print(json.dumps({"error": f"Invalid profile JSON: {e}"}))
        sys.exit(1)

    try:
        result = analyze(args.video, profile)
        print(json.dumps(result))
    except Exception as e:
        print(json.dumps({
            "error": str(e),
            "traceback": traceback.format_exc()
        }))
        sys.exit(1)


if __name__ == "__main__":
    main()
