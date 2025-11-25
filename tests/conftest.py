from __future__ import annotations

import sys
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
src = ROOT / "src"
if str(src) not in sys.path:
    sys.path.insert(0, str(src))


def _ensure_rich_stub() -> None:
    if "rich" in sys.modules and "rich.console" in sys.modules:
        return

    console_module = types.ModuleType("rich.console")

    class _Console:  # pragma: no cover - lightweight stub
        def print(self, *_args, **_kwargs) -> None:
            """Minimal Console.print replacement."""

    console_module.Console = _Console
    rich_module = types.ModuleType("rich")
    rich_module.console = console_module
    sys.modules.setdefault("rich.console", console_module)
    sys.modules.setdefault("rich", rich_module)


_ensure_rich_stub()
