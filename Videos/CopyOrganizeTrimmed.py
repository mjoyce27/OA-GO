"""
Copy and reorganize trial video data from W Drive into Google Drive
with folder structure for OpenCap processing.
"""

from pathlib import Path
import shutil

# ---- CONFIG ----
SUBJECT_W = "S15"       # subject number/folder name in W drive
SUBJECT_G = "S15"          # subject number/folder name in G drive
DATE = "11-18-2026"   # date folder name

COPY_FROM_DIR = Path(r"G:\Shared drives\HIT\A_OA-GO\Data")
COPY_TO_DIR = Path(r"G:\Shared drives\HIT\A_OA-GO\Data")



# Map camera folder name -> session type
CAMERA_SESSION_MAP = {
    "Cam1b": "session_NearCams",
    "Cam2b": "session_NearCams",
    "Cam3b": "session_NearCams",
    #"Cam4b": "session_FarCams",
    #"Cam5b": "session_FarCams",
    #"Cam7b": "session_FarCams",
}

SPECIAL_TRIALS = ["ExtrinsicsTrial", "static"]
VIDEO_EXT = ".MP4"


def copy_trial_video(src_path, dest_root, subject, cam):
    """Copy a single trial video into its InputMedia/TrialName folder."""
    session = CAMERA_SESSION_MAP[cam]
    trial_name = src_path.stem  # filename without extension

    dest_dir = dest_root / subject / session / "Videos" / cam / "InputMedia" / trial_name
    dest_dir.mkdir(parents=True, exist_ok=True)

    dest_path = dest_dir / f"{trial_name}{VIDEO_EXT}"
    shutil.copy2(src_path, dest_path)
    print(f"Copied: {src_path} -> {dest_path}")


def process_trimmed_videos(subject_dir, subject):
    """Copy all standard trial videos from TrimmedVideos/CamNumber/."""
    trimmed_dir = subject_dir / "TrimmedVideos"
    if not trimmed_dir.exists():
        print(f"No TrimmedVideos folder found for {subject}")
        return

    for cam in CAMERA_SESSION_MAP:
        cam_dir = trimmed_dir / cam
        if not cam_dir.exists():
            continue

        for video_file in cam_dir.glob(f"*{VIDEO_EXT}"):
            copy_trial_video(video_file, COPY_TO_DIR, subject, cam)


def process_special_videos(subject_dir, subject, date):
    """Copy ExtrinsicsTrial.MP4 and static.MP4 from Videos/CamNumber/date/."""
    videos_dir = subject_dir / "Videos"
    if not videos_dir.exists():
        print(f"No Videos folder found for {subject}")
        return

    for cam in CAMERA_SESSION_MAP:
        date_dir = videos_dir / cam / date

        if not date_dir.exists():
            print(f"No date folder '{date}' found for camera {cam} — skipping")
            continue

        for trial_name in SPECIAL_TRIALS:
            src_file = date_dir / f"{trial_name}{VIDEO_EXT}"
            if src_file.exists():
                copy_trial_video(src_file, COPY_TO_DIR, subject, cam)
            else:
                print(f"Missing {trial_name}{VIDEO_EXT} for camera {cam}")


def main():
    subject_dir = COPY_FROM_DIR / SUBJECT_W

    if not subject_dir.exists():
        print(f"Subject directory not found: {subject_dir}")
        return

    print(f"Processing subject: {SUBJECT_W}, date: {DATE}")
    process_trimmed_videos(subject_dir, SUBJECT_G)
    process_special_videos(subject_dir, SUBJECT_G, DATE)


if __name__ == "__main__":
    main()