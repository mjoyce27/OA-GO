"""
Data was recorded with 2 EMG systems: Delsys and Cionic 
Time syncronize the systems and write synced trial output files
"""

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from scipy import signal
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
# then plot all to see what looks right 