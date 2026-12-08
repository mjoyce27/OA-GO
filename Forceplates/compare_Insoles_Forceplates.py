"""
comparing data collected with Cometa insoles and forceplates at the same time
"""

import numpy as np
import matplotlib.pyplot as plt
from scipy import signal
import pandas as pd
from pathlib import Path
from insoleX_to_csv import read_insolex

forceplate_path = "G:\Shared drives\HIT\A_OA-GO\TestInsoles\Forceplates\Edited\insoleTest_underShoe1_forces_filt12Hz.mot"
insole_path = "G:\Shared drives\HIT\A_OA-GO\TestInsoles\Cometa\EstForce\walking_trial5_insoleX.txt"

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

    return df


def find_peak_force(fp, threshold):
    # Only consider peaks over threshold
    peaks, properties = signal.find_peaks(fp, height=threshold)
    if len(peaks) == 0:
        return None  # or raise exception
    return peaks[0]  # Index of the first valid peak

grf = read_mot(forceplate_path)

norm = 611

grf1 = grf['1_ground_force_vy']
grf2 = grf['2_ground_force_vy']
grf3 = grf['3_ground_force_vy']
t = grf['time']


# find the peak force for forceplates 2 and 3 for the jumps
idxFP2 = find_peak_force(grf2, 700)   # right foot
idxFP3 = find_peak_force(grf3, 700)   # left foot



# No insole information in the c3d file.... weird so going to use the txt file for now instead 
# cometa = ezc3d.c3d(insole_path)
# print(cometa['parameters'].keys())
# print(cometa['data'].keys())

# analogs = cometa['data']['analogs'].shape
# print(analogs)
# analog_labels = cometa['parameters']['ANALOG']['LABELS']['value']
# print(len(analog_labels))
# print(analog_labels)

# print(cometa['parameters']['ANALOG']['DESCRIPTIONS']['value'])
# print(cometa['parameters']['FORCE_PLATFORM']['USED']['value'])

# if 'LABELS2' in cometa['parameters']['ANALOG']:
#     print(cometa['parameters']['ANALOG']['LABELS2']['value'])

# text file has average pressures per insole overall, and average pressures per insole region 
cometa = pd.read_csv(insole_path, sep="\t", skiprows=1)
cometa.columns = [c.strip().rstrip(":").strip() for c in cometa.columns]

right_estF = cometa["Right Insole_Est. Force(N)"]
left_estF = cometa["Left Insole_Est. Force(N)"]

#est_A = 0.015 # rough estimation for area of insole 

#est_right_force = right_avgKPa *1000 * est_A
#est_left_force = left_avgKPa *1000 * est_A

# find the jump peaks 
right_peak = find_peak_force(right_estF, 445) # threshold usually 525, 445 for under shoe trial
left_peak = find_peak_force(left_estF, 445)


# align times 
fp_t = t[idxFP2]
is_t = cometa["Time(s)"][right_peak]

if fp_t > is_t:
    diff = fp_t - is_t
    align_t_is = cometa["Time(s)"] + diff
else: 
    diff = is_t - fp_t
    align_t_fp = t + diff


# fig, (ax1, ax2) = plt.subplots(nrows=2, ncols=1)
# ax1.plot(t, grf1, label='fp1')
# ax1.plot(t, grf2, label='fp2')
# ax1.plot(t, grf3, label='fp3')
# ax1.legend()

# ax2.plot(cometa["Time(s)"], est_left_force, label="Left Insole (avg)")
# ax2.plot(cometa["Time(s)"], est_right_force, label="Right Insole (avg)")
# ax2.legend()
# plt.show()


plt.figure()
plt.plot(t, grf1/norm, label='fp1')
plt.plot(t, grf2/norm, label='fp2')
plt.plot(t, grf3/norm, label='fp3')
plt.plot(align_t_is, left_estF/469, label="Left Insole (est avg)")
plt.plot(align_t_is, right_estF/469, label="Right Insole (est avg)")
plt.legend()
plt.show()

#469 number to normalize estimated force with 


# raw = open(insoleX_path, 'rb').read()
# a = np.frombuffer(raw[72:], dtype='<f4').reshape(-1, 128)
# left, right = a[:, :64], a[:, 64:]

# data, meta = read_insolex(insoleX_path)
# print(meta)
# print(data)