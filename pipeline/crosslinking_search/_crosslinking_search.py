from __future__ import annotations

import subprocess
from typing import TYPE_CHECKING

from pipeline.shared import create_subdirectory

if TYPE_CHECKING:
    from pathlib import Path


def _run_xi_crosslinking_search(
    mgf: Path,
    fasta_database: Path,
    xi_search_path: Path,
    xi_search_config: Path,
    outdir: Path,
    max_threads: int,
    mem_limit: int,
) -> None:
    """Calls xiSearch with the specified memory and thread limits to perform a crosslinking search on the specified mgf file."""
    subprocess.run(
        [
            "java",
            f"-Xmx{mem_limit}",
            "-jar",
            xi_search_path,
            f"--fasta={fasta_database}",
            f"--xiconf=UseCPUs:{max_threads}",
            f"--peaks={mgf}",
            f"--config={xi_search_config}",
            f"--output={outdir.joinpath(mgf.with_suffix('.csv').name)}",
            f"--peaksout={outdir.joinpath(mgf.with_suffix('.peaks.csv').name)}",
        ],
        check=False,
    )


def crosslinking_search(
    filepaths: list[Path],
    fasta_database: Path,
    outdir: Path,
    xi_search_path: Path,
    xi_search_config: Path,
    *,
    max_threads: int,
    mem_limit: int,
    do_crosslinking_search: bool = True,
) -> list[Path]:
    """Performs an xiSEARCH crosslinking search on all provided mgf files."""
    if do_crosslinking_search:
        outdir = create_subdirectory(outdir, "CROSSLINKING_SEARCH")

        for mgf in filepaths:
            _run_xi_crosslinking_search(
                mgf=mgf,
                fasta_database=fasta_database,
                xi_search_path=xi_search_path,
                xi_search_config=xi_search_config,
                outdir=outdir,
                max_threads=max_threads,
                mem_limit=mem_limit,
            )
            filepaths = list(outdir.glob("*.csv"))
            filepaths = [path for path in filepaths if path.suffixes != [".peaks", ".csv"]]
    return filepaths
