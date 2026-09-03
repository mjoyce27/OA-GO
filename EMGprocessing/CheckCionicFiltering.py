import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

import EMGcommon

filepath = r"G:\Shared drives\HIT\A_OA-GO\Data\S04\Cionic\baseline.npz"
MUSCLES = ["FBL_MG"]
TARGET_FS = 1200


def main():
    # load in the cionic npz file
    file = np.load(filepath)
    walk_emg= pd.DataFrame(file['SI_10000004_emg']).rename(columns={'c3': 'gas', 'c4': 'sol'})
    walk_emg = walk_emg.drop_duplicates(subset='elapsed_s')

    gas = walk_emg['gas'].to_numpy()
    sol = walk_emg['sol'].to_numpy()
    t = walk_emg['elapsed_s'].to_numpy()

    fig, ax = plt.subplots(figsize=(12, 8))

    
    fs = EMGcommon.get_fs(t)
    print(f" sampling rate: {fs:.4f} Hz")

    # 1) standard filtering only
    filt_standard = EMGcommon.filterEMG(gas, fs)

    # 2) resample and then standard filtering
    emg_resampled, t_resampled = EMGcommon.resample_to_fixed_rate(gas, t, target_fs=TARGET_FS)
    filt_resampled = EMGcommon.filterEMG(emg_resampled, TARGET_FS)
    

    # 3) bandpass (antialias) filter, resample, then rectify/lowpass
    antialiased = EMGcommon.bandpass(gas, fs)
    resampled_aa, t_resampled_aa = EMGcommon.resample_to_fixed_rate(antialiased, t, target_fs=TARGET_FS)
    filt_antialias = EMGcommon.rectify_lowpass(resampled_aa, TARGET_FS)

    # 4) add in another step that downsamples again to 60Hz
    resample_filt_resampled, t_resampled_resampled = EMGcommon.resample_to_fixed_rate(filt_resampled, t_resampled, target_fs=60)

    ax.plot(t, filt_standard, color="tab:blue", label="1) standard filter, no resample")
    ax.plot(t_resampled, filt_resampled, color="tab:orange", label="2) resample, then standard filter")
    ax.plot(t_resampled_aa, filt_antialias, color="tab:green", label="3) bp, resample, rec+lp")
    ax.plot(t_resampled_resampled, resample_filt_resampled, color="tab:red", label="4) resample, filter, resample")
    ax.set_title('MG')
    ax.set_ylabel("EMG (mV)")
    ax.legend(loc="upper right")

    ax.set_xlabel("Time (s)")
    fig.tight_layout()
    plt.show()


if __name__ == "__main__":
    main()
