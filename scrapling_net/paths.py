import os
from pathlib import Path


def data_path(*parts: str) -> str:
    base = os.environ.get("SCRAPLING_NET_HOME") or os.path.join(str(Path.home()), ".scrapling_net")
    return os.path.join(base, *parts)
