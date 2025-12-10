"""Processing pipeline for xiSearch based crosslinking data."""

from argparse import ArgumentError
from pathlib import Path

import tomlparse

from pipeline.crosslinking_search import crosslinking_search
from pipeline.fdr import fdr
from pipeline.input import parse_input
from pipeline.linear_search import linear_search
from pipeline.shared import (
    configure_polars,
    create_subdirectory,
    regularize_path,
    set_max_threads,
    set_memory_limit,
    validate_file,
)

if __name__ == "__main__":
    parser = tomlparse.ArgumentParser()
    parser.add_argument(
        "-i",
        "--INPUT",
        default=None,
        type=Path,
        help="Path to input file or directory of files. Must be in .mgf, .mzML, or .raw format.",
    )
    parser.add_argument(
        "-o", "--OUTPUT_DIRECTORY", default=None, help="Path to output directory. Defaults to 'INPUT'/OUTPUT."
    )
    parser.add_argument(
        "-mt",
        "--MAX_THREADS",
        default=None,
        type=int,
        help="Specifies the maximum number of threads used for file conversion, xiSearch, and mass recalibration. Defaults to one thread per available cpu.",
    )
    parser.add_argument(
        "-ml",
        "--MEMORY_LIMIT",
        default=None,
        type=int,
        help="Specifies the maximum amount of memory used for parallel operations. Defaults to all available memory.",
    )
    parser.add_argument(
        "-mp",
        "--MSCONVERT_PATH",
        default=None,
        type=Path,
        help="Specifies the path to MSConvert executable for parsing .raw file input. At least one of this or Thermo Raw File Parser Path must be set to process .raw files.",
    )
    parser.add_argument(
        "-tp",
        "--THERMO_RAW_FILE_PARSER_PATH",
        default=None,
        type=Path,
        help="Specifies the path to Thermo Raw File Parser executable for parsing .raw file input. At least one of this or MSConvert Path must be set to process .raw files. No shell expansion is performed.",
    )
    parser.add_argument(
        "-f",
        "--FASTA_DB",
        default=None,
        type=Path,
        help="Specifies a path to a fasta database file for use in linear and crosslinking searches.",
    )
    parser.add_argument(
        "-xp",
        "--XI_SEARCH_PATH",
        default=None,
        type=Path,
        help="Specified the path to xiSearch .jar. This must be set to perform a linear or crosslinking search.",
    )
    parser.add_argument(
        "-xlc",
        "--XI_SEARCH_LINEAR_CONFIG",
        default=None,
        type=Path,
        help="Specifies the path to an xiSearch configuration file. This must be set to perform a linear search.",
    )
    parser.add_argument(
        "-dr",
        "--DO_RECALIBRATION",
        default=False,
        help="If present, recalibration will be performed on input spectra.",
        action="store_true",
    )
    parser.add_argument(
        "-dc",
        "--DO_CROSSLINKING_SEARCH",
        default=False,
        help="If present, processed spectra will be searched for crosslinks.",
        action="store_true",
    )
    parser.add_argument(
        "-xcc",
        "--XI_SEARCH_CROSSLINKING_CONFIG",
        default=None,
        type=Path,
        help="Specifies the path to an xiSearch configuration file. This must be set to perform a crosslinking search.",
    )
    parser.add_argument(
        "-df",
        "--DO_FDR",
        default=True,
        help="If present, crosslinking search outputs will undergo FDR correction.",
        action="store_true",
    )
    parser.add_argument(
        "-xfdr",
        "--XI_FDR_PATH",
        default=None,
        type=Path,
        help="Specifies the path to xiFDR .jar. This must be set to perform FDR correction.",
    )
    parser.add_argument(
        "-dm",
        "--DO_MASS_ERROR_PLOTS",
        default=False,
        help="If present, mass error plots for ms1 and ms2 spectra will be generated.",
        action="store_true",
    )
    args = parser.parse_args()
    if not args.INPUT:
        msg = "INPUT path is required to be specified either on the command line or in a provided config.toml file"
        raise ArgumentError(argument=args.INPUT, message=msg)

    # Establish input and output paths in standardized format
    input_path = regularize_path(args.INPUT)
    outdir = args.OUTPUT_DIRECTORY if args.OUTPUT_DIRECTORY is not None else create_subdirectory(input_path, "OUTPUT")

    # Configure resource limits
    max_threads = set_max_threads(args.MAX_THREADS)
    mem_limit = set_memory_limit(args.MEMORY_LIMIT)

    # Confirm that xiSearch and the relevant configurations are provided if recalibration or crosslinking search is to be performed
    if args.DO_RECALIBRATION:
        validate_file(args.XI_SEARCH_LINEAR_CONFIG)
    if args.DO_CROSSLINKING_SEARCH:
        validate_file(args.XI_SEARCH_CROSSLINKING_CONFIG)
    if args.DO_RECALIBRATION or args.DO_CROSSLINKING_SEARCH:
        validate_file(args.XI_SEARCH_PATH)
    if args.DO_FDR:
        validate_file(args.XI_FDR_PATH)

    # HACK: Configures polars thread limit prior to import.  # noqa: FIX004
    # This is done as polars doesn't currently expose an easy way to configure
    # Thread pool size after import. Update this to a less hacky solution once
    # issue https://github.com/pola-rs/polars/issues/6157 is resolved
    configure_polars(max_threads=max_threads)
    from pipeline.mass_recal import recalibrate_mgf

    # Collect input files, converting to .mgf format if necessary
    mgf_files = parse_input(
        input_path=input_path,
        outdir=outdir,
        thermo_parser_path=args.THERMO_RAW_FILE_PARSER_PATH,
        msconvert_path=args.MSCONVERT_PATH,
        max_threads=max_threads,
        mem_limit=mem_limit,
    )

    # Perform linear searches on each input file to determine mass error if recalibration is enabled
    linear_search_results = linear_search(
        filepaths=mgf_files,
        fasta_database=args.FASTA_DB,
        outdir=outdir,
        xi_search_path=args.XI_SEARCH_PATH,
        xi_search_config=args.XI_SEARCH_LINEAR_CONFIG,
        max_threads=max_threads,
        mem_limit=mem_limit,
        do_recal=args.DO_RECALIBRATION,
    )

    # Recalibrate each input file if recalibration is enabled
    recalibrated_mgfs = recalibrate_mgf(
        filepaths=linear_search_results,
        outdir=outdir,
        do_plotting=args.DO_MASS_ERROR_PLOTS,
        do_recal=args.DO_RECALIBRATION,
    )

    # Perform crosslinking search on each input file if it is enabled
    crosslinking_search_results = crosslinking_search(
        filepaths=recalibrated_mgfs,
        fasta_database=args.FASTA_DB,
        outdir=outdir,
        xi_search_path=args.XI_SEARCH_PATH,
        xi_search_config=args.XI_SEARCH_CROSSLINKING_CONFIG,
        max_threads=max_threads,
        mem_limit=mem_limit,
        do_crosslinking_search=args.DO_CROSSLINKING_SEARCH,
    )

    # Perform FDR correction
    fdr(
        filepaths=crosslinking_search_results,
        fasta_database=args.FASTA_DB,
        outdir=outdir,
        xi_fdr_path=args.XI_FDR_PATH,
        xi_search_config=args.XI_SEARCH_CROSSLINKING_CONFIG,
        mem_limit=mem_limit,
        do_fdr=args.DO_FDR,
    )
