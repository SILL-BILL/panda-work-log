"""Run from any working directory: py run.py."""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from panda_work_log.ui import main


if __name__ == "__main__":
    main()
