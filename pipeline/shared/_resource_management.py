"""Functions for managing memory utilization."""

from multiprocessing import cpu_count
from os import environ, getpid

from psutil import Process, virtual_memory


def set_max_threads(max_threads: int | None) -> int:
    """Sets the program to use one thread per cpu core if no other limit is specified."""
    return max_threads if max_threads is not None else cpu_count()


def set_memory_limit(mem_limit: int | None) -> int:
    """Sets the program to use all available memory if no other limit is specified."""
    return mem_limit if mem_limit is not None else virtual_memory().total


def get_available_memory(mem_limit: int | None) -> int:
    """Gets the available memory as the lower of the memory limit or available memory."""
    return min(mem_limit if mem_limit is not None else set_memory_limit(None), virtual_memory().available)


def get_used_memory() -> int:
    """Gets the memory used by the process and all subprocesses."""
    return Process(getpid()).memory_info().rss


def configure_polars(max_threads: int | None) -> None:
    max_threads = set_max_threads(max_threads)
    environ["POLARS_MAX_THREADS"] = f"{max_threads}"
