"""
Processing Delsys EMG:
1. For each subject, load every maxAct*.csv file in BASE_DIR/subject/Delsys.
2. Downsample each muscle channel to TARGET_FS and run it through EMGcommon.filterEMG.
3. Find each muscle's max filtered value across all of that subject's maxAct files (MVC).
4. Filter every other (non-maxAct, e.g. walking) csv in the same folder the same way,
   then normalize both the maxAct and walking trials' signals by their muscle's MVC max.
5. Save the filtered + normalized signals to a .sto file per trial, named using the
   "Rename" column of RENAME (matched by the "Trial" column against the input filename).
"""


import numpy as np
import pandas as pd
from pathlib import Path

import EMGcommon

# subject numbers to process 
subjects = ["S05"]

# filepaths
BASE_DIR = Path(r"G:\Shared drives\HIT\A_OA-GO\Data")
EMG = "Delsys"
# use the "Rename" column here for the output filenames
RENAME = BASE_DIR / "CionicTrials.xlsx"

MUSCLES = ["FBL_LG", "FBL_VM", "FBL_VL", "FBL_ST", "FBL_BF", "CL_MG", "CL_LG", "CL_SOL", "CL_VM", "CL_VL", "CL_ST", "CL_BF"]

TARGET_FS = 1200


def read_delsys_csv(path):
    """Delsys export: header is on row 5 (0-indexed); rows 6-7 are units/sample-rate."""
    return pd.read_csv(
        path,
        skiprows=[0, 1, 2, 3, 4, 6, 7],
        header=0,
        skipinitialspace=True,
        index_col=False,
        low_memory=False,
    )


def load_channel(df, muscle):
    """Delsys export writes each channel's own Time/Value columns; rows past a
    channel's own sample count are blank, so drop those before returning."""
    t = pd.to_numeric(df[f"{muscle} Time Series (s)"], errors="coerce")
    v = pd.to_numeric(df[f"{muscle} (mV)"], errors="coerce")
    valid = t.notna() & v.notna()
    return t[valid].to_numpy(), v[valid].to_numpy()


def filter_file(path):
    """Downsample and filter every muscle channel in one maxAct csv.
    Returns (time, {muscle: filtered_signal})."""
    df = read_delsys_csv(path)

    time = None
    signals = {}
    for muscle in MUSCLES:
        t, emg_raw = load_channel(df, muscle)
        emg_resampled, t_resampled = EMGcommon.resample_to_fixed_rate(emg_raw, t, target_fs=TARGET_FS)
        signals[muscle] = EMGcommon.filterEMG(emg_resampled, TARGET_FS)
        if time is None:
            time = t_resampled

    return time, signals


def load_rename_lookup(subject):
    trials = pd.read_excel(RENAME, sheet_name=subject)
    return {
        str(row["Trial"]).strip(): str(row["Rename"]).strip()
        for _, row in trials.iterrows()
    }


def save_normalized(filtered_by_file, max_by_muscle, rename_lookup, filtered_dir, subject):
    for path, (time, signals) in filtered_by_file.items():
        trial = path.stem
        rename = rename_lookup.get(trial)
        if rename is None:
            print(f"[WARN] {subject}: '{trial}' not found in RENAME sheet, skipping")
            continue

        normalized = {muscle: signals[muscle] / max_by_muscle[muscle] for muscle in MUSCLES}

        out_path = filtered_dir / f"{rename}.sto"
        EMGcommon.write_sto(out_path, time, normalized)
        print(f"Saved {out_path}")


def main():
    for subject in subjects:
        emg_dir = BASE_DIR / subject / EMG
        csv_files = sorted(emg_dir.glob("*.csv"))
        maxact_files = [p for p in csv_files if p.stem.startswith("maxAct")]
        walking_files = [p for p in csv_files if not p.stem.startswith("maxAct")]

        if not maxact_files:
            print(f"[WARN] No maxAct files found for {subject} in {emg_dir}")
            continue

        filtered_dir = emg_dir / "Filtered"
        filtered_dir.mkdir(exist_ok=True)

        rename_lookup = load_rename_lookup(subject)

        # first pass: filter the maxAct (MVC) files and find each muscle's max
        maxact_filtered = {}
        max_by_muscle = {muscle: 0.0 for muscle in MUSCLES}

        for path in maxact_files:
            time, signals = filter_file(path)
            maxact_filtered[path] = (time, signals)
            for muscle, signal in signals.items():
                max_by_muscle[muscle] = max(max_by_muscle[muscle], np.max(signal))

        save_normalized(maxact_filtered, max_by_muscle, rename_lookup, filtered_dir, subject)

        # second pass: filter the remaining (walking) trials and normalize by the MVC max
        walking_filtered = {path: filter_file(path) for path in walking_files}
        save_normalized(walking_filtered, max_by_muscle, rename_lookup, filtered_dir, subject)


if __name__ == "__main__":
    main()
