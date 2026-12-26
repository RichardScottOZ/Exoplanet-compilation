"""Package interface for the Exoplanet Database Compilation project."""

import re
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

from exoplanet_compilation.cli import (
    collect_data,
    generate_visualizations,
    main,
    show_statistics,
)
from exoplanet_compilation.data_sources import ExoplanetDataCollector
from exoplanet_compilation.demo_data import generate_demo_data
from exoplanet_compilation.visualizations import ExoplanetVisualizer

__all__ = [
    "ExoplanetDataCollector",
    "ExoplanetVisualizer",
    "__version__",
    "collect_data",
    "generate_demo_data",
    "generate_visualizations",
    "main",
    "show_statistics",
]

try:
    __version__ = version("exoplanet-compilation")
except PackageNotFoundError:
    pyproject = Path(__file__).resolve().parent.parent / "pyproject.toml"
    match = (
        re.search(r'^version = "([^"]+)"$', pyproject.read_text(encoding="utf-8"), re.MULTILINE)
        if pyproject.exists()
        else None
    )
    __version__ = match.group(1) if match else "0.0.0"
