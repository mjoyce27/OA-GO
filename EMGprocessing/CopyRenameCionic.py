"""
Cionic .npz files are automatically downloaded to the cionic-python folder and saved by collection number.
Using the excel sheet CionicTrials.xlsx, copy the correct collections and rename them to match the trials.
Save the unprocessed npz files in the subject's data folder
"""
import shutil
from pathlib import Path
import pandas as pd

# Specifiy subject number
SUBJECT = "S04"

GASAVOID_PATH = Path(r"G:\My Drive\NMBL\OAMuscleCoordination\cionic-python\recordings\nmbl\mcr\GasAvoid")
FREEFORM_PATH = Path(r"G:\My Drive\NMBL\OAMuscleCoordination\cionic-python\recordings\nmbl\mcr\free-form")

COPY_TO_DIR = Path(r"G:\Shared drives\HIT\A_OA-GO\Data")
TRIALS_FILE = COPY_TO_DIR / "CionicTrials.xlsx"

def main():
    
    cionic_dir = COPY_TO_DIR / SUBJECT / "Cionic"
    cionic_dir.mkdir(parents=True, exist_ok=True)

    trials = pd.read_excel(TRIALS_FILE, sheet_name=SUBJECT)

    for _, row in trials.iterrows():
        trial = str(row["Trial"])
        collection = row["Collection"]
        rename = str(row["Rename"])

        if pd.isna(collection):
            print(f"WARNING: {trial} has no collection number, skipping")
            continue

        collection_num = int(collection)
        source_dir = FREEFORM_PATH if trial.startswith("maxAct") else GASAVOID_PATH
        source_file = source_dir / str(collection_num) / f"nmbl_mcr_{collection_num}.npz"

        if not source_file.exists():
            print(f"WARNING: collection {collection_num} ({trial}) not found in {source_dir}")
            continue

        dest_file = cionic_dir / f"{rename}.npz"
        shutil.copy2(source_file, dest_file)


if __name__ == "__main__":
    main()
