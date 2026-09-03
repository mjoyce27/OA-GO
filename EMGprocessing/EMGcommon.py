import numpy as np
import pandas as pd
from scipy import signal
from scipy.interpolate import interp1d


def get_fs(timestamps):
    """Estimate actual sampling rate from a timestamp array (in seconds).
        Delsys is about 1259Hz and Cionic is about 2000Hz"""
    dt = np.diff(timestamps)
    fs = 1 / np.median(dt)  # median is robust to occasional dropped/jittered samples
    return fs


def resample_to_fixed_rate(data, timestamps, target_fs):
    """Resample signal using interpolation onto an evenly spaced grid at target_fs."""
    t_start, t_end = timestamps[0], timestamps[-1]
    n_samples = int(np.floor((t_end - t_start) * target_fs)) + 1
    new_timestamps = t_start + np.arange(n_samples) / target_fs

    interp_func = interp1d(timestamps, data, axis=0, kind='cubic',
                            bounds_error=False, fill_value="extrapolate")
    new_data = interp_func(new_timestamps)
    return new_data, new_timestamps


def filterEMG(emg, sr):
    """Filter the downsampled signal: 30-500Hz Butterworth, rectify, lowpass at 6Hz"""
    # 30-500Hz 4th order bandpass Butterworth filter
    # set order to 1 since bandpass doubles and so does filtfilt, so total 4x
    filt1 = 30
    filt2 = 500
    b, a = signal.butter(1, [filt1/(sr/2), filt2/(sr/2)], 'bandpass')
    bp_emg = signal.filtfilt(b,a,emg)

    # rectify each bp filtered
    abs_emg = abs(bp_emg)

    # 6 Hz 4th order lowpass Butterworth filter
    # set order to 2 since filtfilt will double
    lpfilt = 6
    b, a = signal.butter(2, lpfilt/(sr/2), 'low')
    lp_emg = signal.filtfilt(b,a,abs_emg)

    emg_filt = lp_emg

    return emg_filt


# Next two functions split the filtering steps from filterEMG
def bandpass(emg, sr):
    """Filter 30-500Hz Butterworth"""
    # 30-500Hz 4th order bandpass Butterworth filter
    # set order to 1 since bandpass doubles and so does filtfilt, so total 4x
    filt1 = 30
    filt2 = 500
    b, a = signal.butter(1, [filt1/(sr/2), filt2/(sr/2)], 'bandpass')
    bp_emg = signal.filtfilt(b,a,emg)
    return bp_emg

def rectify_lowpass(emg, sr):
    """Filter the downsampled signal: rectify, lowpass at 6Hz"""
    # rectify each bp filtered
    abs_emg = abs(emg)

    # 6 Hz 4th order lowpass Butterworth filter
    # set order to 2 since filtfilt will double
    lpfilt = 6
    b, a = signal.butter(2, lpfilt/(sr/2), 'low')
    lp_emg = signal.filtfilt(b,a,abs_emg)

    emg_filt = lp_emg

    return emg_filt


def write_sto(path, time, signals):
    muscles = list(signals.keys())
    n_rows = len(time)
    n_cols = 1 + len(muscles)

    with open(path, "w") as f:
        f.write(f"{path.stem}\n")
        f.write(f"nRows={n_rows}\n")
        f.write(f"nColumns={n_cols}\n")
        f.write("endheader\n")
        f.write("time\t" + "\t".join(muscles) + "\n")
        for i in range(n_rows):
            values = "\t".join(f"{signals[m][i]:.6f}" for m in muscles)
            f.write(f"{time[i]:.6f}\t{values}\n")
