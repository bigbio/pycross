"""Functions to collect input files and trigger conversion to .mgf format if necessary."""

from __future__ import annotations

import subprocess
import warnings
from itertools import chain
from multiprocessing import Pool
from typing import TYPE_CHECKING, NamedTuple

if TYPE_CHECKING:
    from multiprocessing.pool import AsyncResult
    from pathlib import Path

from pyopenms import MascotGenericFile, MSExperiment, MzMLFile

from pipeline.shared import create_subdirectory, get_available_memory, get_used_memory


class ConversionReturn(NamedTuple):
    file: str
    err: str | None


def _collect_input_files(input_path: Path) -> list[Path]:
    """Collects all .mgf, .mzML, or .raw files in the specified input path."""
    valid_extensions = ["*.mgf", "*.mzML", "*.raw"]
    filepaths: list[Path] = []

    if input_path.exists():
        if input_path.is_file():
            if input_path.suffix in valid_extensions:
                filepaths.append(input_path)

        elif input_path.is_dir():
            filepaths = list(chain.from_iterable(input_path.glob(p) for p in valid_extensions))

        else:
            msg = f"{input_path} is not a file or directory."
            raise TypeError(msg)
    else:
        msg = f"Path: {input_path} does not exist."
        raise FileNotFoundError(msg)

    if len(filepaths) == 0:
        msg = f"Path: {input_path} contains no valid .mgf, .mzML, or .raw files."
        raise FileNotFoundError(msg)

    return filepaths


def _run_thermo_raw_file_parser(filepath: Path, outdir: Path, thermo_parser_path: Path) -> ConversionReturn:
    """Uses the ThermoRawFileParser to convert .raw files to .mgf."""
    try:
        subprocess.run(
            [
                thermo_parser_path,
                f"-i={filepath}",
                "-f=0",
                f"-o={outdir}",
            ],
            check=True,
            shell=False,
        )
        return ConversionReturn(filepath.name, None)
    # The exception is intentionally silenced to prevent a single malformed data file from canceling a run
    except Exception as e:  # noqa: BLE001
        return ConversionReturn(filepath.name, str(e))


def _run_msconvert(
    filepath: Path,
    outdir: Path,
    msconvert_path: Path,
) -> ConversionReturn:
    """Uses MSConvert to convert .raw files to .mgf."""
    try:
        subprocess.run(
            [
                msconvert_path,
                filepath,
                "--mgf",
                "-o",
                outdir,
            ],
            check=True,
            shell=False,
        )
        return ConversionReturn(filepath.name, None)
    # The exception is intentionally silenced to prevent a single malformed data file from canceling a run
    except Exception as e:  # noqa: BLE001
        return ConversionReturn(filepath.name, str(e))


def _split_mzml(filepath: Path, outdir: Path) -> ConversionReturn:
    """Converts .mzML files into .mgf."""
    try:
        exp = MSExperiment()
        MzMLFile().load(filepath, exp)
        MascotGenericFile().store(outdir.joinpath(filepath.name).with_suffix(".mgf"), exp)
        return ConversionReturn(filepath.name, None)
    # The exception is intentionally silenced to prevent a single malformed data file from canceling a run
    except Exception as e:  # noqa: BLE001
        return ConversionReturn(filepath.name, str(e))


def _conversion_dispatcher(
    filepaths: list[Path],
    outdir: Path,
    thermo_parser_path: Path | None = None,
    msconvert_path: Path | None = None,
    *,
    max_threads: int,
    mem_limit: int,
) -> list[Path]:
    """Converts non-mgf files to .mgf format."""
    mgf_files: list[Path] = [filepath for filepath in filepaths if filepath.suffix == ".mgf"]
    mzml_files: list[Path] = [filepath for filepath in filepaths if filepath.suffix == ".mzML"]
    raw_files: list[Path] = [filepath for filepath in filepaths if filepath.suffix == ".raw"]

    if len(raw_files) != 0 or len(mzml_files) != 0:
        with Pool(processes=min(max(len(raw_files), len(mzml_files)), max_threads)) as pool:
            results: list[AsyncResult] = []

            # Convert all .raw files, ensuring that the memory limits are respected
            if len(raw_files) != 0:
                if thermo_parser_path is None and msconvert_path is None:
                    msg = "ThermoRawFileParser or MSConvert path must be specified if input contains .raw files."
                    raise TypeError(msg)

                # Default to msconvert if it is available, otherwise use thermorawfileparser
                conversion_func = _run_msconvert if msconvert_path is not None else _run_thermo_raw_file_parser
                parser_path = msconvert_path if msconvert_path is not None else thermo_parser_path

                while raw_files:
                    available_mem = get_available_memory(mem_limit)

                    next_raw = raw_files[-1]

                    if get_used_memory() + next_raw.stat().st_size >= available_mem:
                        continue

                    raw = raw_files.pop()

                    result = pool.apply_async(conversion_func, (raw, outdir, parser_path))
                    results.append(result)

            # Convert all .mzML files, ensuring that the memory limits are respected
            if len(mzml_files) != 0:
                mzml = mzml_files.pop(-1)
                while len(mzml_files) >= 1:
                    available_mem = get_available_memory(mem_limit)
                    while get_used_memory() + mzml.stat().st_size < available_mem:
                        result = pool.apply_async(_split_mzml, (mzml, outdir))
                        results.append(result)
                        mzml = mzml_files.pop(-1)

            # Collect all results from the pool to emits warnings about possibly malformed files
            for result in results:
                conversion_result = result.get()
                if conversion_result.err is not None:
                    warnings.warn(
                        f"[WARNING]: file {conversion_result.file} had error: {conversion_result.err}.", stacklevel=2
                    )

    # Collect all converted files
    mgf_files.extend(outdir.glob("*.mgf"))
    return mgf_files


def parse_input(
    input_path: Path,
    outdir: Path,
    thermo_parser_path: Path | None = None,
    msconvert_path: Path | None = None,
    *,
    max_threads: int,
    mem_limit: int,
) -> list[Path]:
    """Collects all .mgf, .mzML, and .raw files in the specified input path and converts all files to .mgf for xiSearch."""
    # Collects all input .mgf, .mzML, and .raw files
    filepaths: list[Path] = _collect_input_files(input_path=input_path)

    # Return early if all input files are .mgf files as no conversion is necessary
    if all(filepath.suffix == ".mgf" for filepath in filepaths):
        return filepaths

    outdir = create_subdirectory(outdir, "MGF")

    # Convert all non .mgf files to .mgf
    return _conversion_dispatcher(
        filepaths=filepaths,
        outdir=outdir,
        thermo_parser_path=thermo_parser_path,
        msconvert_path=msconvert_path,
        max_threads=max_threads,
        mem_limit=mem_limit,
    )
