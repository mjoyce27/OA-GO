"""
Detect the frame ranges where a person is visible, and within each range find
the frame where the person is largest (closest to the camera and most fully
in view), using the YOLOv8-HumanDetection model:
https://github.com/J3lly-Been/YOLOv8-HumanDetection

activate yolo-env 
"""

import re
import tkinter as tk
from pathlib import Path
from tkinter import ttk

import cv2
import pandas as pd
from PIL import Image, ImageTk
from ultralytics import YOLO


# ============== CONFIG ==============
SUBJECT = "S15"
DATE = "11-18-2026"
CAM = "Cam1b"
TRIALS = ["baseline", "feedback1"] # "baseline", "feedback1", "feedback2", "feedback3", "feedback4", "feedback5"
SOURCE = r"G:\Shared drives\HIT\A_OA-GO\Data"   # base path to input videos
OUTPUT = r"G:\Shared drives\HIT\A_OA-GO\Data"                      # base path for output excel file of regions to trim
WEIGHTS = r"C:\Users\miche\NMBL\YOLOv8-HumanDetection\best.pt"            # path to model weights
CONF = 0.4                     # confidence threshold (0-1)
EDGE_MARGIN = 10                # px a box must clear every frame edge by to count as "full view"
GAP_TOLERANCE = 250               # merge ranges separated by a gap of this many frames or fewer
REVIEW_DISPLAY_SIZE = (960, 540)  # max width/height for the popup preview image
# =====================================


def frames_to_timestamp(frame_idx, fps):
    seconds = frame_idx / fps
    m, s = divmod(seconds, 60)
    h, m = divmod(m, 60)
    return f"{int(h):02d}:{int(m):02d}:{s:05.2f}"


def is_full_view(box, frame_width, frame_height, margin):
    x1, y1, x2, y2 = box
    return x1 > margin and y1 > margin and x2 < frame_width - margin and y2 < frame_height - margin


def merge_close_ranges(ranges, gap_tolerance):
    merged = [ranges[0]]
    for start_f, end_f in ranges[1:]:
        prev_start, prev_end = merged[-1]
        if start_f - prev_end - 1 <= gap_tolerance:
            merged[-1] = (prev_start, end_f)
        else:
            merged.append((start_f, end_f))
    return merged


def detect_regions(model, video_path):
    """Run person detection on one video and return its fps plus the merged
    visible-person ranges, each paired with its largest full-view frame."""
    cap = cv2.VideoCapture(str(video_path))
    fps = cap.get(cv2.CAP_PROP_FPS) or 60.0
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    frame_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    frame_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    cap.release()

    # stream=True returns a generator so we don't load the whole video into memory
    results_gen = model(str(video_path), stream=True, conf=CONF, verbose=False)

    # Per-frame bookkeeping: presence, box area, and whether the box is a full view.
    # Frame images themselves aren't kept here to avoid buffering the whole video in memory;
    # we re-seek for just the winning frames afterward.
    presence = []
    areas = []
    full_view = []

    for frame_idx, result in enumerate(results_gen):
        boxes = result.boxes
        person_detected = boxes is not None and len(boxes) > 0
        presence.append(person_detected)

        if person_detected:
            xyxy = boxes.xyxy.cpu().numpy()
            frame_areas = (xyxy[:, 2] - xyxy[:, 0]) * (xyxy[:, 3] - xyxy[:, 1])
            idx = frame_areas.argmax()
            areas.append(frame_areas[idx])
            full_view.append(is_full_view(xyxy[idx], frame_width, frame_height, EDGE_MARGIN))
        else:
            areas.append(0)
            full_view.append(False)

        if frame_idx % 100 == 0:
            print(f"  Processed frame {frame_idx}/{total_frames}")

    # Collapse the per-frame booleans into contiguous ranges
    ranges = []
    start = None
    for i, present in enumerate(presence):
        if present and start is None:
            start = i
        elif not present and start is not None:
            ranges.append((start, i - 1))
            start = None
    if start is not None:
        ranges.append((start, len(presence) - 1))

    if not ranges:
        return fps, []

    ranges = merge_close_ranges(ranges, GAP_TOLERANCE)

    # Within each range, prefer the largest full-view frame; fall back to the largest
    # frame overall if the person is never fully in view during that range.
    best_per_range = []
    for start_f, end_f in ranges:
        candidates = [i for i in range(start_f, end_f + 1) if full_view[i]] or list(range(start_f, end_f + 1))
        best_per_range.append(max(candidates, key=lambda i: areas[i]))

    return fps, list(zip(ranges, best_per_range))


def review_regions(region_items):
    """Step through each region's largest frame (across all trials) in a single
    window, letting the user keep or discard each one individually. Closing the
    window early counts any not-yet-reviewed regions as discarded."""
    decisions = [False] * len(region_items)
    state = {"index": 0}
    caps = {}  # one VideoCapture per source video, reused across that video's regions

    def get_cap(source):
        if source not in caps:
            caps[source] = cv2.VideoCapture(str(source))
        return caps[source]

    root = tk.Tk()
    root.title("Review regions")

    image_label = ttk.Label(root)
    image_label.pack(padx=10, pady=10)

    info_label = ttk.Label(root, justify="center")
    info_label.pack(pady=(0, 10))

    def show_region(index):
        if index >= len(region_items):
            root.destroy()
            return

        item = region_items[index]
        cap = get_cap(item["source"])
        cap.set(cv2.CAP_PROP_POS_FRAMES, item["best_idx"])
        ok, frame_img = cap.read()
        if not ok:
            decisions[index] = False
            show_region(index + 1)
            return

        rgb = cv2.cvtColor(frame_img, cv2.COLOR_BGR2RGB)
        preview = Image.fromarray(rgb)
        preview.thumbnail(REVIEW_DISPLAY_SIZE)
        photo = ImageTk.PhotoImage(preview)
        image_label.configure(image=photo)
        image_label.image = photo  # keep a reference so it isn't garbage collected

        info_label.configure(text=(
            f"Region {index + 1} of {len(region_items)}  —  Trial: {item['trial']}\n"
            f"Frames {item['start_f']}-{item['end_f']}  "
            f"({frames_to_timestamp(item['start_f'], item['fps'])} - {frames_to_timestamp(item['end_f'], item['fps'])})\n"
            f"Largest frame: {item['best_idx']} ({frames_to_timestamp(item['best_idx'], item['fps'])})"
        ))

    def make_decision(keep):
        decisions[state["index"]] = keep
        state["index"] += 1
        show_region(state["index"])

    button_row = ttk.Frame(root)
    button_row.pack(pady=(0, 10))
    ttk.Button(button_row, text="Yes - keep", command=lambda: make_decision(True)).pack(side="left", padx=10)
    ttk.Button(button_row, text="No - discard", command=lambda: make_decision(False)).pack(side="left", padx=10)

    show_region(0)
    root.mainloop()

    for cap in caps.values():
        cap.release()

    return [item for item, keep in zip(region_items, decisions) if keep]


def main():
    subject_short = re.search(r"S\d+", SUBJECT).group()
    model = YOLO(WEIGHTS)

    # Run detection for every trial first; the review pass happens once at the end
    # across all trials' regions together.
    region_items = []
    for trial in TRIALS:
        video_path = Path(SOURCE) / SUBJECT / "Videos" / CAM / DATE / f"{trial}.MP4"
        print(f"\nProcessing {trial} ({video_path})...")
        fps, trial_regions = detect_regions(model, video_path)

        if not trial_regions:
            print(f"  No person detected in {trial}.")
            continue

        for (start_f, end_f), best_idx in trial_regions:
            region_items.append({
                "trial": trial,
                "source": video_path,
                "fps": fps,
                "start_f": start_f,
                "end_f": end_f,
                "best_idx": best_idx,
            })

    if not region_items:
        print("\nNo regions found in any trial.")
        return

    kept = review_regions(region_items)

    if not kept:
        print("\nNo regions kept.")
        return

    kept_by_trial = {}
    for item in kept:
        kept_by_trial.setdefault(item["trial"], []).append(item)

    out_dir = Path(OUTPUT) / subject_short / "VideoSegments"
    out_dir.mkdir(parents=True, exist_ok=True)

    for trial, items in kept_by_trial.items():
        rows = [
            {
                "subject": subject_short,
                "trial": item["trial"],
                "EndFrame": item["end_f"],
                "LargeFrame": item["best_idx"],
                "EndTime": frames_to_timestamp(item["end_f"], item["fps"]),
                "LargeTime": frames_to_timestamp(item["best_idx"], item["fps"]),
            }
            for item in items
        ]
        out_path = out_dir / f"{trial}_{CAM}.xlsx"
        pd.DataFrame(rows, columns=["subject", "trial", "EndFrame", "LargeFrame", "EndTime", "LargeTime"]).to_excel(
            out_path, index=False
        )
        print(f"\nSaved {len(rows)} kept region(s) to {out_path}")


if __name__ == "__main__":
    main()
