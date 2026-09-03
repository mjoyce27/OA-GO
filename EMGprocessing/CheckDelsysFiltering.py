import matplotlib.pyplot as plt
import pandas as pd

import EMGcommon

filepath = r"G:\Shared drives\HIT\A_OA-GO\Data\S04\Delsys\baseline_1_0.csv"
MUSCLES = ["FBL_LG", "FBL_VM", "CL_MG"]
TARGET_FS = 1200


def load_channel(df, muscle):
    """Delsys export writes each channel's own Time/Value columns; rows past a
    channel's own sample count are blank, so drop those before returning."""
    t = pd.to_numeric(df[f"{muscle} Time Series (s)"], errors="coerce")
    v = pd.to_numeric(df[f"{muscle} (mV)"], errors="coerce")
    valid = t.notna() & v.notna()
    return t[valid].to_numpy(), v[valid].to_numpy()


def main():
    # header is on row 5 (0-indexed); rows 6-7 are units/sample-rate, not data.
    # index_col=False keeps pandas from treating trailing blank cells as an index.
    df = pd.read_csv(
        filepath,
        skiprows=[0, 1, 2, 3, 4, 6, 7],
        header=0,
        skipinitialspace=True,
        index_col=False,
        low_memory=False,
    )

    fig, axes = plt.subplots(len(MUSCLES), 1, sharex=True, figsize=(12, 8))

    for ax, muscle in zip(axes, MUSCLES):
        t, emg = load_channel(df, muscle)
        fs = EMGcommon.get_fs(t)
        print(f"{muscle} sampling rate: {fs:.4f} Hz")

        # 1) standard filtering only
        filt_standard = EMGcommon.filterEMG(emg, fs)

        # 2) resample and then standard filtering
        emg_resampled, t_resampled = EMGcommon.resample_to_fixed_rate(emg, t, target_fs=TARGET_FS)
        filt_resampled = EMGcommon.filterEMG(emg_resampled, TARGET_FS)
        

        # 3) bandpass (antialias) filter, resample, then rectify/lowpass
        antialiased = EMGcommon.bandpass(emg, fs)
        resampled_aa, t_resampled_aa = EMGcommon.resample_to_fixed_rate(antialiased, t, target_fs=TARGET_FS)
        filt_antialias = EMGcommon.rectify_lowpass(resampled_aa, TARGET_FS)

        
        ax.plot(t_resampled, filt_resampled, color="tab:orange", label="2) standard filter + resample")
        ax.plot(t_resampled_aa, filt_antialias, color="tab:green", label="3) antialias + resample + filter")
        ax.plot(t, filt_standard, color="tab:blue", label="1) standard filter")
        ax.set_title(muscle)
        ax.set_ylabel("EMG (mV)")
        ax.legend(loc="upper right")

    axes[-1].set_xlabel("Time (s)")
    fig.tight_layout()
    plt.show()


if __name__ == "__main__":
    main()
