"""
Get EMG percent change results (and plot for now)
"""


import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path


# subject numbers to process
subjects = ["S01", "S02", "S03", "S04", "S05"]

BASE_DIR = Path(r"G:\Shared drives\HIT\A_OA-GO\Data")

muscles = ["FBL_MG"]
bl_trial = "baseline"
feedback_trials =['feedback_1', 'feedback_2', 'feedback_3', 'feedback_4', 'feedback_5']


def heelStrike_toeOff(file):
    # find the heel strike and toe off times based on the action stream in the cionic npz file
    action = pd.DataFrame(file['DC_10000004_action'])
    # find heel strikes and toe offs 
    # 35 is heel strike and 36 is toe off
    heel_strike = action.loc[action['tcmd'] == 35, 'elapsed_s'].to_numpy()
    toe_off = action.loc[action['tcmd'] == 36, 'elapsed_s'].to_numpy()

    return heel_strike, toe_off

def steps(FBL_MG, t, heel_strike, toe_off):

    # now get the EMG for each step
    # start with the first heel strike
    toe_off = toe_off[toe_off > heel_strike[0]]
    stance_emg_means = []
    stance_time_segments = []   # time vectors
    stance_emg_segments = []    # full waveforms

    for hs in heel_strike:
        # toe-offs after this heel strike
        next_to = toe_off[toe_off > hs]
        
        if len(next_to) == 0:
            break  # no more complete stance phases
        
        to = next_to[0]
        
        # EMG indices during stance
        stance_idx = (t >= hs) & (t <= to)

        if not np.any(stance_idx):
            continue  # skip if no EMG samples
        
        emg_stance = FBL_MG[stance_idx]
        time_stance = t[stance_idx]
        
        # Average EMG during stance
        stance_emg_means.append(np.mean(emg_stance))
        
        # save full segments
        stance_emg_segments.append(emg_stance)
        stance_time_segments.append(time_stance)

    return stance_emg_means, stance_emg_segments

def avg50steps(pct_changes):
    # trim the beginning and end to clean up the steps
    steps2use = pct_changes[25:len(pct_changes)-10]
    window = 50
    # add a 0 to the front of the array and find the cumulative sum across it
    steps_cs = np.cumsum(np.insert(steps2use, 0, 0))
    # subtracting gets the sum across all 50 step windows, divide by 50 to get the average
    stepWindows = (steps_cs[window:] - steps_cs[:-window]) / window

    return stepWindows


def main():
    for subject in subjects:
        print(subject)
        emg_dir = BASE_DIR / subject / "Cionic/Filtered"
        npz_dir = BASE_DIR / subject / "Cionic"


        muscle_baseline = {}
        # read in the filtered emg csv and npz file for step segmenting
        bl_filt = pd.read_csv(f"{emg_dir}/{bl_trial}.sto", sep="\t", skiprows=4)
        bl_npz = np.load(f"{npz_dir}/{bl_trial}.npz")
        # get the timing of heel strike and toe off for baseline
        heel_strikeBL, toe_offBL = heelStrike_toeOff(bl_npz)

        for m in muscles:
            # step segment baseline trial
            bl_steps, blemg_segments = steps(bl_filt[m], bl_filt["time"], heel_strikeBL, toe_offBL)
            bl = np.mean(bl_steps)
            muscle_baseline[m] = bl

        # feedback trials
        plt.figure()
        feedback_percentChange = {}
        for trial in feedback_trials:
            emg = pd.read_csv(f"{emg_dir}/{trial}.sto", sep="\t", skiprows=4)
            npz = np.load(f"{npz_dir}/{trial}.npz")

            heel_strikeFB, toe_offFB = heelStrike_toeOff(npz)

            muscle_percentChange = {}
            for m in muscles:
                fb_steps, FB_emg_segments = steps(emg[m], emg["time"], heel_strikeFB, toe_offFB)
                # percent change with baseline for each step
                pct_change = np.round(((fb_steps - muscle_baseline[m]) / muscle_baseline[m]) * 100)
                #print(np.mean(pct_change[len(pct_change)-60:len(pct_change)-10]))
                muscle_percentChange[m] = pct_change
                movingAvg = avg50steps(pct_change)
                bestWindow = movingAvg.min()
                bestWindowLoc = movingAvg.argmin()
                print(bestWindow, bestWindowLoc)

            feedback_percentChange[trial] = muscle_percentChange

            mg_pct_change = feedback_percentChange[trial]["FBL_MG"]
            if subject == "S01" and trial == "feedback_2":
                mg_pct_change = mg_pct_change[:350]
            plt.plot(range(len(mg_pct_change)), mg_pct_change, marker="o", label=trial)

        

        plt.xlabel('Step number')
        plt.ylabel('Percent Change from Baseline')
        plt.title(subject)
        plt.legend()
        plt.tight_layout()
        plt.show()

            
        


if __name__ == "__main__":
    main()