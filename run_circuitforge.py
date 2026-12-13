"""Entry script for PyInstaller builds and for running from source: python run_circuitforge.py"""

import sys

from circuitforge.app import main

if __name__ == "__main__":
    sys.exit(main())
