"""
Sync and compare in-lab force plate data with Janelle's Dynmaics Net model output for GRFs from OpenCap kinematics
"""

import numpy as np
import matplotlib.pyplot as plt
from scipy import signal
import pandas as pd
from pathlib import Path
from scipy.interpolate import interp1d



# forceplate data (processed to mot files)
FP = r"G:\Shared drives\HIT\A_OA-GO\Data\S01\Cortex\Edited\fp_baseline1_forces_filt12Hz.mot"
# Dynamics Net predictions
DN = r"G:\Shared drives\OAinHPL_DynamicsNet\DynamicsNet_pred\unwrap_angles\Subject1\fp_baseline_1_pred_world.csv"


def read_mot(fpath):
    with open(fpath, 'r') as f:
        # count = 0
        line = f.readline().strip()
        # while line and line.strip() != 'endheader':
        while line.lower() != 'endheader':
            line = f.readline().strip()
            # count += 1

        # df = pd.read_csv(f, delimiter='\t', header=0, skiprows=count-3)
        df = pd.read_csv(f, delimiter='\t', header=0)

    # each .mot data row ends in a tab, so pandas tacks on an extra all-NaN
    # "Unnamed: 28" column that isn't in the header's nColumns count
    empty = [c for c in df.columns if c.startswith("Unnamed:") and df[c].isna().all()]
    return df.drop(columns=empty)

# dynamics net predicts at 100 hz... so need to downsample the forceplate data to 100
def downsample(data, timestamps, target_fs):
    """Resample signal using interpolation onto an evenly spaced grid at target_fs."""
    t_start, t_end = timestamps[0], timestamps[-1]
    n_samples = int(np.floor((t_end - t_start) * target_fs)) + 1
    new_timestamps = t_start + np.arange(n_samples) / target_fs

    interp_func = interp1d(timestamps, data, axis=0, kind='cubic',
                            bounds_error=False, fill_value="extrapolate")
    new_data = interp_func(new_timestamps)
    return new_data, new_timestamps


def main():
    # read in force plate data
    fp = read_mot(FP)
    # read in dynamcis net csv
    dn = pd.read_csv(DN)

    # downsample force plate
    # .iloc[] for positional (row, column) indexing -- plain fp[:, 1:] is a
    # column-label lookup and fails. .to_numpy() because downsample() uses
    # timestamps[-1], which on a Series is a label lookup, not "last element".
    fp_time = fp.iloc[:, 0].to_numpy()
    fp_data = fp.iloc[:, 1:].to_numpy()
    downsamp_fp, downsamp_t = downsample(fp_data, fp_time, 100)

    # put it back in a DataFrame so the column names survive
    downsamp_fp = pd.DataFrame(downsamp_fp, columns=fp.columns[1:])
    downsamp_fp.insert(0, fp.columns[0], downsamp_t)

    plt.figure()
    plt.plot(downsamp_fp['time'], downsamp_fp['1_ground_force_vy']/(88.9*9.81), label='fp1')
    plt.plot(downsamp_fp['time'], downsamp_fp['2_ground_force_vy']/(88.9*9.81), label='fp2')
    plt.plot(downsamp_fp['time'], downsamp_fp['3_ground_force_vy']/(88.9*9.81), label='fp3')

    plt.plot(dn['time (sec)'], dn['grf_y_right (BW)'], label='DN right')
    plt.plot(dn['time (sec)'], dn['grf_y_left (BW)'], label='DN left')

    plt.legend()
    plt.show()



if __name__ == "__main__":
    main()