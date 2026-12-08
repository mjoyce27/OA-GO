"""
Data was recorded with 2 EMG systems: Delsys and Cionic 
Time syncronize the systems and write synced trial output files
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy.signal import correlate, correlation_lags
import statistics
from scipy import interpolate
from os.path import join as osjoin
from pathlib import Path
import glob


# subject numbers to process
subjects = ["S01"]

BASE_DIR = Path(r"G:\Shared drives\HIT\A_OA-GO\Data")


def find_onset(sg, time, threshold_ratio=0.15, min_distance=10):
    """
    Finds the time where the signal first rises above `threshold_ratio`*max(signal).
    min_distance prevents false positives due to noise.
    Returns the time of onset.
    """
    threshold = threshold_ratio * np.max(sg)
    above_thresh = np.where(sg > threshold)[0]
    if len(above_thresh) == 0:
        return None  # no onset found
    # Optionally, ignore very early or isolated peaks by requiring min_distance
    for idx in above_thresh:
        # Check signal stays above threshold for next min_distance samples
        if idx+min_distance < len(sg) and np.all(sg[idx:idx+min_distance] > threshold):
            return time[idx]
    # fallback to first crossing
    return time[above_thresh[0]]


# also find peaks and cross correlation
def find_time_lag(sig1, sig2, fs):
    """
    Find the lag (in seconds) that best aligns sig2 to sig1.
    Positive lag means sig2 lags behind sig1.
    """
    # Normalize (zero mean, unit variance) - important for EMG since
    # amplitude can differ a lot between channels/sensors
    sig1_norm = (sig1 - np.mean(sig1)) / np.std(sig1)
    sig2_norm = (sig2 - np.mean(sig2)) / np.std(sig2)

    corr = correlate(sig1_norm, sig2_norm, mode='full')
    lags = correlation_lags(len(sig1_norm), len(sig2_norm), mode='full')

    lag_samples = lags[np.argmax(corr)]
    lag_seconds = lag_samples / fs

    return lag_samples, lag_seconds, corr, lags

def apply_shift(sig, lag_samples):
    if lag_samples > 0:
        return sig[lag_samples:]
    elif lag_samples < 0:
        return sig[:lag_samples]  # or pad, depending on your needs
    return sig



def main():
    for subject in subjects:
        cionic_dir = BASE_DIR / subject / "Cionic/Filtered"
        delsys_dir = BASE_DIR / subject / "Delsys/Filtered"

        trial = "baseline.sto"

        cionic_emg = pd.read_csv(cionic_dir / trial, sep="\t", skiprows=4)
        delsys_emg = pd.read_csv(delsys_dir / trial, sep="\t", skiprows=4)

        # get onset times from the 4 gastroc muscles 
        # 3 delsys
        


if __name__ == "__main__":
    main()