import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from datax.ai.diagnostic import diagnostic

diagnostic()
