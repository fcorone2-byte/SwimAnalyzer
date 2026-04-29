"""
pose.py — MediaPipe pose extraction from swim video
Extracts body keypoints frame by frame and returns structured landmark data.
"""

import cv2
import mediapipe as mp
import numpy as np
from dataclasses import dataclass
from typing import Optional

mp_pose = mp.solutions.pose

# Key landmark indices we care about for swimming
LANDMARKS = {
    "nose": 0,
    "left_shoulder": 11,
    "right_shoulder": 12,
    "left_elbow": 13,
    "right_elbow": 14,
    "left_wrist": 15,
    "right_wrist": 16,
    "left_hip": 23,
    "right_hip": 24,
    "left_knee": 25,
    "right_knee": 26,
    "left_ankle": 27,
    "right_ankle": 28,
}


@dataclass
class FramePose:
    frame_idx: int
    timestamp: float  # seconds
    landmarks: dict   # name -> (x, y, z, visibility)  normalized 0-1
    detected: bool


def extract_poses(video_path: str, sample_every: int = 2) -> list[FramePose]:
    """
    Extract pose landmarks from every Nth frame of a video.
    Returns a list of FramePose objects in temporal order.
    """
    cap = cv2.VideoCapture(video_path)
    if not cap.isOpened():
        raise ValueError(f"Cannot open video: {video_path}")

    fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
    frames = []
    frame_idx = 0

    with mp_pose.Pose(
        static_image_mode=False,
        model_complexity=1,
        smooth_landmarks=True,
        min_detection_confidence=0.5,
        min_tracking_confidence=0.5,
    ) as pose:
        while True:
            ret, frame = cap.read()
            if not ret:
                break

            if frame_idx % sample_every == 0:
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                result = pose.process(rgb)
                timestamp = frame_idx / fps

                if result.pose_landmarks:
                    lm_raw = result.pose_landmarks.landmark
                    lm = {
                        name: (
                            lm_raw[idx].x,
                            lm_raw[idx].y,
                            lm_raw[idx].z,
                            lm_raw[idx].visibility,
                        )
                        for name, idx in LANDMARKS.items()
                    }
                    frames.append(FramePose(frame_idx, timestamp, lm, True))
                else:
                    frames.append(FramePose(frame_idx, timestamp, {}, False))

            frame_idx += 1

    cap.release()
    return frames


def get_midpoint(pose: FramePose, a: str, b: str) -> Optional[tuple]:
    """Return midpoint between two landmarks."""
    if a not in pose.landmarks or b not in pose.landmarks:
        return None
    ax, ay = pose.landmarks[a][:2]
    bx, by = pose.landmarks[b][:2]
    return ((ax + bx) / 2, (ay + by) / 2)


def get_body_center(pose: FramePose) -> Optional[tuple]:
    """Approximate body center as midpoint of shoulders and hips."""
    sh = get_midpoint(pose, "left_shoulder", "right_shoulder")
    hp = get_midpoint(pose, "left_hip", "right_hip")
    if sh and hp:
        return ((sh[0] + hp[0]) / 2, (sh[1] + hp[1]) / 2)
    return None


def get_shoulder_angle(pose: FramePose) -> Optional[float]:
    """
    Angle of shoulder line relative to horizontal (degrees).
    Used to detect body roll and dive angle.
    """
    if "left_shoulder" not in pose.landmarks or "right_shoulder" not in pose.landmarks:
        return None
    lx, ly = pose.landmarks["left_shoulder"][:2]
    rx, ry = pose.landmarks["right_shoulder"][:2]
    return float(np.degrees(np.arctan2(ry - ly, rx - lx)))


def get_spine_angle(pose: FramePose) -> Optional[float]:
    """
    Angle of spine (shoulder midpoint to hip midpoint) relative to horizontal.
    Used for dive angle and streamline position.
    """
    sh = get_midpoint(pose, "left_shoulder", "right_shoulder")
    hp = get_midpoint(pose, "left_hip", "right_hip")
    if not sh or not hp:
        return None
    dx = hp[0] - sh[0]
    dy = hp[1] - sh[1]
    angle = float(np.degrees(np.arctan2(dy, dx)))
    return angle
