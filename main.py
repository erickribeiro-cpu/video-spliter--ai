"""
Main entry point for QuickSplit Video application.
"""

import sys
import os

# Ensure project directory is in python path
current_dir = os.path.dirname(os.path.abspath(__file__))
if current_dir not in sys.path:
    sys.path.insert(0, current_dir)

from gui import ApplicationGUI


def main():
    app = ApplicationGUI()
    app.mainloop()


if __name__ == "__main__":
    main()
