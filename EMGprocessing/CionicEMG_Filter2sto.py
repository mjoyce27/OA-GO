"""
Processing Cionic EMG:
EMG is stored in an npz file, which have already been renamed to match the trial.
1. For each subject, load the maxAct trials for standing and seated calf raises.
2. Downsample each muscle channel to TARGET_FS and run it through EMGcommon.filterEMG.
3. Find each muscle's (here just MG and SOL on the feedback leg) max filtered value across the calf MVCs.
4. Filter every other (non-maxAct, e.g. walking) npz in the same folder the same way,
   then normalize all trials (maxAct and walking) signals by their muscle's MVC max.
5. Save the filtered + normalized signals to a .sto file per trial, named the same as
   the input npz file.
"""


import numpy as np
import pandas as pd
from pathlib import Path

import EMGcommon


subjects = ["S05"]

# filepaths
BASE_DIR = Path(r"G:\Shared drives\HIT\A_OA-GO\Data")
EMG = "Cionic"

MUSCLES = ["FBL_MG", "FBL_SOL"]

TARGET_FS = 1200


WRAP_PERIOD_S = 2 ** 32 / 1e6  # elapsed_s is a uint32 microsecond counter that overflows every ~4294.967s


def unwrap_elapsed_s(t):
    """Undo the ~71.6-minute uint32 microsecond-counter overflow in elapsed_s."""
    wraps = np.diff(t) < -WRAP_PERIOD_S / 2
    offsets = np.cumsum(wraps) * WRAP_PERIOD_S
    return t + np.concatenate(([0.0], offsets))


def read_cionic_npz(path):
    """Cionic files in .npz format"""
    file = np.load(path)
    df = pd.DataFrame(file['SI_10000004_emg']).rename(columns={'c3': 'FBL_MG', 'c4': 'FBL_SOL'})
    df = df.drop_duplicates(subset='elapsed_s')
    df['elapsed_s'] = unwrap_elapsed_s(df['elapsed_s'].to_numpy())
    return df


def load_channel(df, muscle):
    """EMG has one corresponding time column, labeled as elapsed_s; rows past a
    channel's own sample count are blank, so drop those before returning."""
    t = pd.to_numeric(df["elapsed_s"], errors="coerce")
    v = pd.to_numeric(df[f"{muscle}"], errors="coerce")
    valid = t.notna() & v.notna()
    return t[valid].to_numpy(), v[valid].to_numpy()


def filter_file(path):
    """Downsample and filter every muscle channel.
    Returns (time, {muscle: filtered_signal})."""
    df = read_cionic_npz(path)

    time = None
    signals = {}
    for muscle in MUSCLES:
        t, emg_raw = load_channel(df, muscle)
        emg_resampled, t_resampled = EMGcommon.resample_to_fixed_rate(emg_raw, t, TARGET_FS)
        signals[muscle] = EMGcommon.filterEMG(emg_resampled, TARGET_FS)
        if time is None:
            time = t_resampled

    return time, signals


def save_normalized(filtered_by_file, max_by_muscle, filtered_dir):
    for path, (time, signals) in filtered_by_file.items():
        normalized = {muscle: signals[muscle] / max_by_muscle[muscle] for muscle in MUSCLES}

        out_path = filtered_dir / f"{path.stem}.sto"
        EMGcommon.write_sto(out_path, time, normalized)
        print(f"Saved {out_path}")


def main():
    for subject in subjects:
        emg_dir = BASE_DIR / subject / EMG
        npz_files = sorted(emg_dir.glob("*.npz"))
        maxact_names = {"maxAct_standing", "maxAct_seated"}
        maxact_files = [p for p in npz_files if p.stem in maxact_names]
        walking_files = [p for p in npz_files if not p.stem.startswith("maxAct")]

        if not maxact_files:
            print(f"[WARN] No maxAct files found for {subject} in {emg_dir}")
            continue

        filtered_dir = emg_dir / "Filtered"
        filtered_dir.mkdir(exist_ok=True)

        # first pass: filter the maxAct (MVC) files and find each muscle's max
        maxact_filtered = {}
        max_by_muscle = {muscle: 0.0 for muscle in MUSCLES}

        for path in maxact_files:
            time, signals = filter_file(path)
            maxact_filtered[path] = (time, signals)
            for muscle, signal in signals.items():
                max_by_muscle[muscle] = max(max_by_muscle[muscle], np.max(signal))

        save_normalized(maxact_filtered, max_by_muscle, filtered_dir)

        # second pass: filter the remaining (walking) trials and normalize by the MVC max
        walking_filtered = {path: filter_file(path) for path in walking_files}
        save_normalized(walking_filtered, max_by_muscle, filtered_dir)


if __name__ == "__main__":
    main()
