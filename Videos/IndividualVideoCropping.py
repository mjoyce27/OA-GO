"""
This file is for individually cropping videos as needed.
Occasionally a camera won't stop/start with the group and a few trials are recorded into one long video.
Break it up into the individual trials based on the length/frame count of the trial recorded on the other cameras.
"""

import os
import subprocess

FULL_VIDEO = r"W:\OA_GaitRetraining\OA_GaitOutside\OA_GO_S05\Videos\Cam7b\8-17-2026\static_toTrim.MP4"
START_FRAME = 200
FRAME_LENGTH = 200
TRIAL = "static"


def get_fps(path):
    cmd = [
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=r_frame_rate",
        "-of", "default=noprint_wrappers=1:nokey=1", path,
    ]
    out = subprocess.check_output(cmd, text=True).strip()
    num, den = out.split("/")
    return float(num) / float(den)


def slice_video(full_video, start_frame, frame_length, trial):
    output_path = os.path.join(os.path.dirname(full_video), trial + ".MP4")

    fps = get_fps(full_video)
    start_time = start_frame / fps
    # Coarse seek (before -i) jumps to the nearest keyframe quickly; the
    # second seek (after -i) decodes forward the small remainder for an
    # exact frame-accurate start, without decoding the whole video.
    fast_seek = max(start_time - 2, 0)
    precise_offset = start_time - fast_seek

    cmd = [
        "ffmpeg", "-y",
        "-ss", f"{fast_seek:.6f}",
        "-i", full_video,
        "-ss", f"{precise_offset:.6f}",
        "-frames:v", str(frame_length),
        "-an",
        "-c:v", "libx264", "-crf", "16", "-preset", "fast",
        output_path,
    ]
    subprocess.run(cmd, check=True)
    print(f"Saved trimmed video to {output_path}")


if __name__ == "__main__":
    slice_video(FULL_VIDEO, START_FRAME, FRAME_LENGTH, TRIAL)
