"""Function to plot ppm error of Mass Spectrometry spectra."""

from __future__ import annotations

from typing import TYPE_CHECKING

import matplotlib.pyplot as plt
import seaborn as sns

from pipeline.shared import create_subdirectory

if TYPE_CHECKING:
    from pathlib import Path

    import polars as pl


def plot_ppm_error(
    filepath: Path,
    precursor_error_df: pl.DataFrame,
    precursor_error: float,
    ms2_error_df: pl.DataFrame | None,
    ms2_error: float,
    outdir: Path,
) -> None:
    """Plots precursor and ms2 error for a given xi_search linear file."""
    outdir = create_subdirectory(outdir, "PLOTS")

    # Plot a histogram of precursor error as well as the median
    sns.histplot(precursor_error_df, x="Precursor Error")
    plt.axvline(precursor_error)
    plt.title(f"MS1 Error Distribution \n Median: {precursor_error}")
    plt.ylabel("# of Identifications")
    plt.xlabel("Precursor Error (ppm)")
    plt.savefig(outdir.joinpath(f"MS1_Err_{filepath.stem}.png"))
    plt.close()

    if ms2_error_df is not None:
        # Plot a histogram of ms2 error as well as its median
        sns.histplot(ms2_error_df, x="MS2Error_ppm")
        plt.axvline(ms2_error)
        plt.xlabel("Mass Error (ppm)")
        plt.title(f"MS2 Error Distribution \n Median: {ms2_error}")
        plt.ylabel("# of Identifications")
        plt.xlim(-20, 20)
        plt.savefig(outdir.joinpath(f"MS2_Err_{filepath.stem}.png"))
        plt.close()
