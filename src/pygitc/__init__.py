"""pygitc: a friendly, safe Git CLI built on GitPython."""

from __future__ import annotations

import os

# Let pygitc report a missing git executable itself instead of GitPython failing at import.
os.environ.setdefault("GIT_PYTHON_REFRESH", "quiet")

__version__ = "0.1.0"
__all__ = ["__version__"]
