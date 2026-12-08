r"""
export the per-sensor pressure data out of Cometa .insoleX files into csv

the .insoleX holds every individual sensor (the .txt export only has the
region averages), so this is what you need to look at the pressure map

usage:
    python insoleX_to_csv.py                        # whole Cometa folder
    python insoleX_to_csv.py WalkNormal1.insoleX    # one file
    python insoleX_to_csv.py -o C:\temp\insoles     # pick output folder
    python insoleX_to_csv.py --tab                  # tab separated .txt

can also be imported:  from insoleX_to_csv import read_insolex
"""

import argparse
import struct
from pathlib import Path

import numpy as np
import pandas as pd

COMETA_DIR = Path(r"G:\Shared drives\HIT\A_OA-GO\TestInsoles\Cometa")


def read_insolex(path):
    """Parse a Cometa .insoleX into (DataFrame, meta).

    DataFrame is one row per time frame: Time(s), then one column per sensor
    (L01..L64, R01..R64) in kPa, then the per-insole mean.
    """
    raw = Path(path).read_bytes()

    # header is variable length, so walk it rather than assuming a byte offset:
    #   2 bytes magic, length-prefixed date string, 1 pad byte,
    #   f32 sample rate, u32 frame count, u16 device count,
    #   then per device: tag byte, length-prefixed name, 2 flags, f32 area
    pos = 2
    nchars = raw[pos]
    pos += 1
    date = raw[pos:pos + nchars].decode("latin-1")
    pos += nchars + 1

    rate, nframes, ndevices = struct.unpack_from("<fIH", raw, pos)
    pos += 10

    names, areas = [], []
    for _ in range(ndevices):
        pos += 1
        nchars = raw[pos]
        pos += 1
        names.append(raw[pos:pos + nchars].decode("latin-1"))
        pos += nchars + 2
        areas.append(struct.unpack_from("<f", raw, pos)[0])
        pos += 4

    # frame count from the header tells us the channel count, and doubles as a
    # check that we landed on the right byte offset
    databytes = len(raw) - pos
    if nframes == 0 or databytes % (nframes * 4 * ndevices):
        raise ValueError(
            f"{Path(path).name}: {databytes} data bytes does not divide into "
            f"{nframes} frames x {ndevices} devices of float32 "
            f"- header parsed to offset {pos}, layout may differ"
        )
    nchannels = databytes // (nframes * 4)
    per_device = nchannels // ndevices

    data = np.frombuffer(
        raw, dtype="<f4", count=nframes * nchannels, offset=pos
    ).reshape(nframes, nchannels)

    out = {"Time(s)": np.arange(nframes) / rate}
    means = {}
    for i, name in enumerate(names):
        # "Left Insole" -> L, "Right Insole" -> R, anything else -> D1, D2...
        tag = name[0].upper() if name[:1].isalpha() else f"D{i + 1}"
        block = data[:, i * per_device:(i + 1) * per_device]
        for j in range(per_device):
            out[f"{tag}{j + 1:02d}"] = block[:, j]
        means[f"{name}_Mean(kPa)"] = block.mean(axis=1)
    out.update(means)

    meta = {
        "date": date,
        "rate_hz": rate,
        "nframes": nframes,
        "duration_s": nframes / rate,
        "devices": names,
        "areas": areas,
        "channels_per_device": per_device,
        "header_bytes": pos,
    }
    return pd.DataFrame(out), meta


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*", type=Path, help="one or more .insoleX")
    ap.add_argument("-o", "--outdir", type=Path, help="default: next to input")
    ap.add_argument("--tab", action="store_true", help="tab separated .txt")
    args = ap.parse_args()

    files = args.files or sorted(COMETA_DIR.glob("*.insoleX"))
    if not files:
        ap.error(f"no .insoleX files given and none found in {COMETA_DIR}")

    for fpath in files:
        df, meta = read_insolex(fpath)

        sep, suffix = ("\t", ".txt") if args.tab else (",", ".csv")
        outdir = args.outdir or fpath.parent
        outdir.mkdir(parents=True, exist_ok=True)
        outpath = outdir / (fpath.stem + "_sensors" + suffix)
        df.to_csv(outpath, sep=sep, index=False, float_format="%.6g")

        print(
            f"{fpath.name}: {meta['nframes']} frames @ {meta['rate_hz']:g} Hz "
            f"({meta['duration_s']:.2f} s), "
            f"{meta['channels_per_device']} sensors x {len(meta['devices'])} "
            f"-> {outpath}"
        )


if __name__ == "__main__":
    main()
