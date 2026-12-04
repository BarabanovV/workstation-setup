#!/usr/bin/python3
from pathlib import Path
import os
import sys

command = Path.home() / '.local/bin/skydimo-mode'
if len(sys.argv) != 2 or sys.argv[1] not in ('off', 'screen', 'vertical', 'horizontal'):
    sys.exit(2)
os.execv(command, [str(command), sys.argv[1]])
