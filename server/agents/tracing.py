import os
from pathlib import Path

from dotenv import load_dotenv
from lmnr import Laminar

_initialized = False


def initialize_laminar() -> None:
    global _initialized
    project_root = Path(__file__).resolve().parents[2]
    load_dotenv(project_root / ".env")
    load_dotenv(project_root.parent / ".env")
    if not _initialized and os.environ.get("LMNR_PROJECT_API_KEY"):
        Laminar.initialize()
        _initialized = True
