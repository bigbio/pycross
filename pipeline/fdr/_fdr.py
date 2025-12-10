from __future__ import annotations

import subprocess
from typing import TYPE_CHECKING

from pipeline.shared import create_subdirectory

if TYPE_CHECKING:
    from pathlib import Path


def _run_xi_fdr(
    xi_outputs: list[Path],
    fasta_database: Path,
    xi_fdr_path: Path,
    xi_search_config: Path,
    outdir: Path,
    mem_limit: int,
) -> None:
    """Calls xiFDR with the specified memory and thread limits to perform FDR correction on the specified xiSEARCH output file."""
    subprocess.run(
        [
            "java",
            f"-Xmx{mem_limit}",
            "-jar",
            xi_fdr_path,
            f"--fasta={fasta_database}",
            f"--xiconfig={xi_search_config}",
            "--linkfdr=5",
            "--xiversion=1.8.11",
            f"--csvOutDir={outdir}",
            ", ".join(str(xi) for xi in xi_outputs),
        ],
        check=False,
    )


def fdr(
    filepaths: list[Path],
    fasta_database: Path,
    outdir: Path,
    xi_fdr_path: Path,
    xi_search_config: Path,
    *,
    mem_limit: int,
    do_fdr: bool = True,
) -> list[Path]:
    """Performs an xiSEARCH crosslinking search on all provided xiSearch output files."""
    if do_fdr:
        outdir = create_subdirectory(outdir, "FDR")
        _run_xi_fdr(
            xi_outputs=filepaths,
            fasta_database=fasta_database,
            xi_fdr_path=xi_fdr_path,
            xi_search_config=xi_search_config,
            outdir=outdir,
            mem_limit=mem_limit,
        )
        filepaths = list(outdir.glob("*.csv"))
    return filepaths
