from __future__ import annotations

from typing import TYPE_CHECKING, NamedTuple

import polars as pl
from pyopenms import MascotGenericFile, MSExperiment

from pipeline.plotting import plot_ppm_error
from pipeline.shared import create_subdirectory

if TYPE_CHECKING:
    from pathlib import Path


class MassError(NamedTuple):
    precursor_error: float
    ms2_error: float


def _calc_ppm_error(filepath: Path, outdir: Path, *, do_plotting: bool = False) -> MassError:
    """Calculates the precursor and ms2 error for a given peaks dataframe."""
    # Load output from xiSearch linear search
    minimum_match_score = 6
    xi_df = (
        pl.read_csv(
            filepath,
            infer_schema=False,
        )
        .with_columns(pl.col("decoy").str.replace_all(",", "").cast(pl.Int64))
        .with_columns(pl.col("match score").str.replace_all(",", "").cast(pl.Float64))
        .filter((pl.col("decoy") == 0) & (pl.col("match score") > minimum_match_score))
        .with_columns(pl.col("Scan").str.replace_all(",", "").cast(pl.Int64))
        .with_columns(pl.col("Run").replace("", None).cast(pl.Int64))
        .with_columns(pl.col("Precursor Error").str.replace_all(",", "").cast(pl.Float64))
    )

    peaks_df = (
        pl.read_csv(
            filepath.with_suffix(".peaks.tsv"),
            separator="\t",
            truncate_ragged_lines=True,
            infer_schema=False,
        )
        .with_columns(pl.col("CalcMZ").str.replace_all(",", "").cast(pl.Float64))
        .with_columns(pl.col("MS2Error").str.replace_all(",", "").cast(pl.Float64))
        .with_columns(pl.col("ScanNumber").str.replace_all(",", "").cast(pl.Int64))
        .with_columns(pl.col("Run").replace("", None).cast(pl.Int64))
        .with_columns(pl.col("IsPrimaryMatch").str.replace_all(",", "").cast(pl.Int64))
    )

    # Extract precursor dataframe
    precursor_error_df = xi_df.select(pl.col("Precursor Error"))

    # Only perform recalibration if there are adequate data points
    minimum_precursor_count = 50
    if len(precursor_error_df) < minimum_precursor_count:
        precursor_error = 0
        ms2_error_df = None
        ms2_error = 0
    else:
        # Calculate ms1 error
        precursor_error = precursor_error_df.median().item()

        # Calculate ms2 error
        ms2_error_bounds = [30, -30]
        ms2_error_df = (
            peaks_df.filter(pl.col("IsPrimaryMatch") == 1)
            .join(
                xi_df.select(pl.col("Scan", "Run", "decoy")),
                left_on=["ScanNumber", "Run"],
                right_on=["Scan", "Run"],
                how="inner",
                nulls_equal=True,
            )
            .with_columns(MS2Error_ppm=((pl.col("MS2Error") * 10.0**6) / pl.col("CalcMZ")))
            .filter((pl.col("MS2Error_ppm") <= ms2_error_bounds[0]) & (pl.col("MS2Error_ppm") >= ms2_error_bounds[1]))
            .select(pl.col("MS2Error_ppm"))
        )

        ms2_error = ms2_error_df.median().item()

    if do_plotting:
        plot_ppm_error(
            filepath=filepath,
            precursor_error_df=precursor_error_df,
            precursor_error=precursor_error,
            ms2_error_df=ms2_error_df,
            ms2_error=ms2_error,
            outdir=outdir,
        )
    return MassError(precursor_error, ms2_error)


def _recal_mz(filepath: Path, mass_error: MassError, outdir: Path) -> None:
    """Recalibrates the precursor m/z and ms2 peak m/z of a mgf file."""
    file = outdir.joinpath(f"recal_{filepath.name}").with_suffix(".mgf")
    mgf = filepath.parent.parent.joinpath("MGF", filepath.with_suffix(".mgf").name)
    exp = MSExperiment()
    MascotGenericFile().load(filename=mgf.__fspath__(), exp=exp)
    spectra = []
    for spectrum in exp:
        # Recalibrate the precursor mass
        precursors = spectrum.getPrecursors()
        for precursor in precursors:
            precursor.setMZ(precursor.getMZ() / (1 + mass_error.precursor_error / 10.0**6))
        spectrum.setPrecursors(precursors)
        # Recalibrate the ms2 mass
        ms2_mass = spectrum.get_peaks()
        spectrum.set_peaks((ms2_mass[0] / (1 + mass_error.ms2_error / 10.0**6), ms2_mass[1]))
        spectra.append(spectrum)
    exp.setSpectra(spectra)
    MascotGenericFile().store(file.__fspath__(), exp)


def recalibrate_mgf(
    filepaths: list[Path],
    outdir: Path,
    *,
    do_plotting: bool = False,
    do_recal: bool = True,
) -> list[Path]:
    """Recalibrates provided mgf files using xiSearch linear search results."""
    if do_recal:
        outdir = create_subdirectory(outdir, "MASS_RECAL")

        # Calculate mass errors using polars backend for parallelization
        mass_errors: list[MassError] = [
            _calc_ppm_error(filepath=filepath, outdir=outdir, do_plotting=do_plotting) for filepath in filepaths
        ]

        # Record calculated errors per file
        with outdir.joinpath("ms1_err.csv").open("w") as file:
            file.writelines(f"{filepaths[i]},{mass_errors[i].precursor_error}\n" for i in range(len(filepaths)))

            # Recalibrate masses in parallel
        for i, file in enumerate(filepaths):
            mass_error = mass_errors[i]
            _recal_mz(file, mass_error, outdir)

        # Collect recalibrated files
        filepaths = list(outdir.glob("recal_*.mgf"))
    return filepaths
