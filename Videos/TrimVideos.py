"""
Trim full trial videos within each camera setup into segments for OpenCap processing.

Reads the per-trial segment files produced by FrameTrimmingDetection.py
(one Excel file per trial per detection camera, e.g. "baseline_Cam1b.xlsx"),
each containing one row per kept segment with its EndFrame.
"""


import re
import subprocess
import os
import sys
from fractions import Fraction
from pathlib import Path
import pandas as pd

# Change per subject
SUBJECT = "S15"
DATE = "11-18-2026"
# Which trials to trim, in this order. Cut this down to re-run just a subset,
#TRIALS = ["baseline", "feedback1", "feedback2", "feedback3", "feedback4", "feedback5"].
TRIALS = ["baseline", "feedback1"]

###############################################################################
# CONFIG
###############################################################################
# File Paths
DATA_DIR = Path(r"G:\Shared drives\HIT\A_OA-GO\Data")
# Full videos
VIDEO_DIR = Path(os.path.join(DATA_DIR, SUBJECT, "Videos"))
# Output trimmed videos here
TRIMMED_DIR = Path(os.path.join(DATA_DIR, SUBJECT, "TrimmedVideos"))
# Per-trial segment files (output of FrameTrimmingDetection.py)
SEGMENTS_BASE_DIR = Path(r"G:\Shared drives\HIT\A_OA-GO\Data")

TRIM_LENGTH = 360

# cams in each setup group
CAMERA_GROUPS = {
    "near": ["1b", "2b", "3b"],
    #"far":  ["4b", "5b", "7b"],
}
# Folder naming pattern, e.g. "Cam1b"
def cam_folder_name(cam: str) -> str:
    return f"Cam{cam}"

VIDEO_EXT = ".mp4"

# Nominal frame rate. NTSC video reporting "59.94fps" is actually 60000/1001.
# Using an exact Fraction avoids drift when converting frame numbers to
# timestamps for ffmpeg.
NOMINAL_FPS = Fraction(60000, 1001)

# If True, ffprobe each input video and warn (not fail) if its actual fps
# doesn't match NOMINAL_FPS, or if cameras within the same group (near/far)
# don't match each other.
VERIFY_FPS = True
FPS_TOLERANCE = 0.02  # allowed absolute difference in fps before warning

# Re-encode settings. Re-encoding (rather than stream copy) is what makes
# frame-accurate trimming possible.
VIDEO_CODEC = ["-c:v", "libx264", "-crf", "16", "-preset", "fast"]
INCLUDE_AUDIO = False  # set True to keep audio

###############################################################################


def get_actual_fps(video_path: Path) -> float:
    """Query the real frame rate of a video via ffprobe."""
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=r_frame_rate",
        "-of", "default=noprint_wrappers=1:nokey=1",
        str(video_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    num, den = result.stdout.strip().split("/")
    return float(num) / float(den)


def frame_to_seconds(frame_num: int) -> float:
    return float(Fraction(frame_num) / NOMINAL_FPS)


def group_for_cam(cam: str) -> str:
    """Look up which camera group ("near"/"far") a given cam suffix belongs to."""
    for group_name, cams in CAMERA_GROUPS.items():
        if cam in cams:
            return group_name
    return None


# function for reading the per-trial segment files output by FrameTrimmingDetection.py
def load_windows(segments_dir: Path, trials: list) -> list:
    """
    Scans `segments_dir` for files named "<trial>_Cam<cam>.xlsx" and returns a
    list of dicts:
        {trial, camsetup, start_frame, end_frame, num_frames}
    in `trials` order, then file order, then row order within each file.

    Only the trials named in `trials` are loaded, so a subset can be re-run
    on its own.

    For Cam1b (near) files, the first segment runs from frame 0 to its
    EndFrame (this is the syncing task, hand punch). Every other segment (all Cam4b/far segments, and later Cam1b
    segments) runs from (EndFrame - TRIM_LENGTH) to EndFrame.
    """
    segment_files = [f for t in trials for f in sorted(segments_dir.glob(f"{t}_Cam*.xlsx"))]

    name_pattern = re.compile(r"^(?P<trial>.+)_Cam(?P<cam>\w+)$")

    rows = []
    for path in segment_files:
        match = name_pattern.match(path.stem)
        if not match:
            print(f"  [WARN] Skipping file with unrecognized name: {path.name}")
            continue

        trial = match.group("trial")
        cam = match.group("cam")
        camsetup = group_for_cam(cam)
        if camsetup is None:
            print(f"  [WARN] Skipping {path.name}: Cam{cam} is not in any camera group")
            continue

        df = pd.read_excel(path, engine="openpyxl")
        df.columns = [c.strip().lower() for c in df.columns]
        if "endframe" not in df.columns:
            raise ValueError(f"{path.name} is missing required column 'EndFrame'")

        for i, row in df.iterrows():
            end_frame = int(row["endframe"])

            if i == 0 and camsetup == "near":
                start_frame = 0
                num_frames = end_frame - start_frame + 1
            else:
                start_frame = end_frame - TRIM_LENGTH
                num_frames = TRIM_LENGTH

            if start_frame < 0:
                raise ValueError(
                    f"{path.name} row {i}: EndFrame {end_frame} is smaller than TRIM_LENGTH ({TRIM_LENGTH})"
                )

            rows.append({
                "trial": trial,
                "camsetup": camsetup,
                "start_frame": start_frame,
                "end_frame": end_frame,
                "num_frames": num_frames,
            })

    return rows


def trim_video(input_path: Path, output_path: Path, start_frame: int, num_frames: int) -> None:
    """
    Frame-accurate trim by converting the start frame to a timestamp and
    using -ss for a fast, accurate seek before decoding.
    """
    start_time = frame_to_seconds(start_frame)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    cmd = [
        "ffmpeg", "-y",
        "-ss", f"{start_time:.6f}",
        "-i", str(input_path),
        "-frames:v", str(num_frames),
        *VIDEO_CODEC,
    ]
    if INCLUDE_AUDIO:
        duration = num_frames / float(NOMINAL_FPS)
        cmd += ["-t", f"{duration:.6f}", "-c:a", "aac"]
    else:
        cmd += ["-an"]
    cmd += [str(output_path)]

    subprocess.run(cmd, check=True, capture_output=True, text=True)


def verify_fps_for_trial(trial: str, errors: list) -> None:
    """
    For a given trial, checks each camera group's 3 videos against each
    other and against NOMINAL_FPS, warning (not failing) on mismatch.
    """
    for group_name, cams in CAMERA_GROUPS.items():
        group_fps = {}
        for cam in cams:
            path = VIDEO_DIR / cam_folder_name(cam) / DATE / f"{trial}{VIDEO_EXT}"
            if not path.exists():
                continue
            try:
                group_fps[cam] = get_actual_fps(path)
            except Exception as e:
                print(f"  [WARN] Could not verify fps for {path}: {e}")

        if not group_fps:
            continue

        for cam, fps in group_fps.items():
            if abs(fps - float(NOMINAL_FPS)) > FPS_TOLERANCE:
                msg = (f"{trial} [{group_name}] {cam_folder_name(cam)} reports "
                       f"{fps:.4f}fps, expected ~{float(NOMINAL_FPS):.4f}fps")
                print(f"  [WARN] {msg}")
                errors.append(msg)

        fps_values = list(group_fps.values())
        if max(fps_values) - min(fps_values) > FPS_TOLERANCE:
            detail = ", ".join(f"{cam_folder_name(c)}={f:.4f}" for c, f in group_fps.items())
            msg = f"{trial} [{group_name} group] fps mismatch within group: {detail}"
            print(f"  [WARN] {msg}")
            errors.append(msg)


def main():
    subject_short = re.search(r"S\d+", SUBJECT).group()
    segments_dir = SEGMENTS_BASE_DIR / subject_short / "VideoSegments"
    if not segments_dir.exists():
        sys.exit(f"Segments directory not found: {segments_dir}")

    print(f"Subject: {SUBJECT}")
    print(f"Trials: {', '.join(TRIALS)}")

    errors = []

    rows = load_windows(segments_dir, TRIALS)
    found = {r["trial"] for r in rows}

    # A requested trial with no segment file is worth flagging, not skipping
    # silently -- it usually means FrameTrimmingDetection.py hasn't been run
    # on it yet.
    for trial in TRIALS:
        if trial not in found:
            msg = f"No segment files found for trial '{trial}' in {segments_dir}"
            print(f"  [WARN] {msg}")
            errors.append(msg)

    if not rows:
        sys.exit(f"No segment rows loaded from {segments_dir}")

    print(f"Loaded {len(rows)} segment row(s) across {len(found)} trial(s) from {segments_dir}.\n")

    if VERIFY_FPS:
        trials = [t for t in TRIALS if t in found]
        print("Checking frame rates per camera group...")
        for trial in trials:
            verify_fps_for_trial(trial, errors)
        print()

    for row in rows:
        trial = row["trial"]
        camsetup = row["camsetup"]
        start_frame = row["start_frame"]
        end_frame = row["end_frame"]
        num_frames = row["num_frames"]

        for cam in CAMERA_GROUPS[camsetup]:
            input_path = VIDEO_DIR / cam_folder_name(cam) / DATE / f"{trial}{VIDEO_EXT}"

            if not input_path.exists():
                msg = f"MISSING input file, skipping: {input_path}"
                print(f"  [WARN] {msg}")
                errors.append(msg)
                continue

            out_name = f"{trial}_{start_frame}_{end_frame}{VIDEO_EXT}"
            output_path = TRIMMED_DIR / cam_folder_name(cam) / out_name

            print(f"  {input_path.name:20s} [{cam_folder_name(cam)}] "
                  f"frame {start_frame:>6d} -> {end_frame:>6d} ({num_frames:>4d} frames) -> {out_name}")

            try:
                trim_video(input_path, output_path, start_frame, num_frames)
            except subprocess.CalledProcessError as e:
                msg = f"ffmpeg failed on {input_path} segment {start_frame}-{end_frame}: {e.stderr[-500:]}"
                print(f"    [ERROR] {msg}")
                errors.append(msg)

    print("\nDone.")
    if errors:
        print(f"\n{len(errors)} issue(s) encountered:")
        for e in errors:
            print(f"  - {e}")


if __name__ == "__main__":
    main()
