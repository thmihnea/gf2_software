import sys
from pathlib import Path

# insert src/ onto sys.path so we can still use imports!
sys.path.insert(0, str(Path(__file__).parent.parent))
