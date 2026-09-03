"""
Interactive comparison of a subject's maxAct trials: one subplot per muscle,
one colored line per trial (resampled + filtered, not MVC-normalized).
Saved as an HTML file and opened in the default browser.
"""

import webbrowser

import plotly.graph_objects as go
from plotly.subplots import make_subplots

import CionicEMG_Filter2sto as cionic
import DelsysEMG_Filter2sto as delsys

# Change per subject
SUBJECT = "S01"

# Which EMG system to plot: "Delsys" or "Cionic"
SOURCE = "Cionic"

SOURCES = {
    "Delsys": (delsys, "*.csv"),
    "Cionic": (cionic, "*.npz"),
}

NCOLS = 3
COLORS = ["#1f77b4", "#ff7f0e", "#2ca02c", "#d62728", "#9467bd", "#8c564b", "#e377c2", "#7f7f7f"]

OPEN_IN_BROWSER = True


def build_figure(subject: str, source: str):
    module, glob_pattern = SOURCES[source]

    emg_dir = module.BASE_DIR / subject / module.EMG
    maxact_files = sorted(p for p in emg_dir.glob(glob_pattern) if p.stem.startswith("maxAct"))
    if not maxact_files:
        raise ValueError(f"No maxAct files found for {subject} in {emg_dir}")

    trial_data = {path.stem: module.filter_file(path) for path in maxact_files}

    muscles = module.MUSCLES
    nrows = -(-len(muscles) // NCOLS)

    fig = make_subplots(
        rows=nrows, cols=NCOLS, subplot_titles=muscles,
        vertical_spacing=0.06, horizontal_spacing=0.05,
    )

    for i, muscle in enumerate(muscles):
        row, col = i // NCOLS + 1, i % NCOLS + 1
        for j, (trial, (time, signals)) in enumerate(trial_data.items()):
            fig.add_trace(
                go.Scatter(
                    x=time, y=signals[muscle], mode="lines", name=trial,
                    legendgroup=trial, showlegend=(i == 0),
                    line=dict(color=COLORS[j % len(COLORS)], width=1),
                    hovertemplate=f"{trial}<br>t=%{{x:.3f}}s<br>EMG=%{{y:.4f}} mV<extra></extra>",
                ),
                row=row, col=col,
            )
        fig.update_yaxes(title_text="EMG (mV)", row=row, col=col)
        fig.update_xaxes(title_text="Time (s)", row=row, col=col)

    fig.update_layout(
        title=f"{subject} {source} maxAct trials - filtered EMG by muscle",
        height=1300, width=1600,
        legend=dict(orientation="h", yanchor="bottom", y=1.04, xanchor="center", x=0.5),
        hovermode="closest",
    )
    return fig


def main():
    fig = build_figure(SUBJECT, SOURCE)

    module, _ = SOURCES[SOURCE]
    out_path = module.BASE_DIR / SUBJECT / module.EMG / f"{SUBJECT}_{SOURCE}_maxAct_comparison.html"
    fig.write_html(out_path)
    print(f"Saved {out_path}")

    if OPEN_IN_BROWSER:
        webbrowser.open(out_path.resolve().as_uri())


if __name__ == "__main__":
    main()
