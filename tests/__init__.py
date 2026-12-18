# The copy of c64re.testdisk imports "c64re.g64"; tests/c64re/g64.py hands it the copy in nmfix.
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
