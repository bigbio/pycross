"""Shared utilities for file path management."""

from os import PathLike
from pathlib import Path

type StrPath = Path | str | PathLike


def validate_file(file: Path | None) -> None:
    """Validates that a file was provided, exists, and is a file."""
    if file is None:
        msg = "No file was provided."
        raise TypeError(msg)
    if not file.exists():
        msg = f"File: {file} was not found."
        raise FileNotFoundError(msg)
    if not file.is_file():
        msg = f"Path: {file} is not a file."
        raise ValueError(msg)


def create_subdirectory(outdir: Path, subdir: StrPath) -> Path:
    """Creates the specified subdirectory in the output directory, returning the joined path."""
    outdir = outdir.joinpath(regularize_path(subdir))
    if not outdir.exists():
        outdir.mkdir(parents=True, exist_ok=True)
    return outdir


def regularize_path(path: StrPath) -> Path:
    """Regularizes pathlike objects to Path() objects."""
    match path:
        case Path():
            pass
        case str():
            path = Path(path)
        case PathLike():
            path = Path(path)
        case _:
            msg = f"{path} is not a pathlike object."
            raise TypeError(msg)
    return path
