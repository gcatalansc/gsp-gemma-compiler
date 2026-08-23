"""Public API for the exact-contract GSP-Gemma compiler."""

from typing import TYPE_CHECKING, Any

if TYPE_CHECKING:
    from gspgemma.api import CompilationResult, GSPCompiler, GSPRunResult

__all__ = ["CompilationResult", "GSPCompiler", "GSPRunResult", "__version__"]

__version__ = "0.3.0.dev0"


def __getattr__(name: str) -> Any:
    if name in {"CompilationResult", "GSPCompiler", "GSPRunResult"}:
        from gspgemma.api import CompilationResult, GSPCompiler, GSPRunResult

        return {
            "CompilationResult": CompilationResult,
            "GSPCompiler": GSPCompiler,
            "GSPRunResult": GSPRunResult,
        }[name]
    raise AttributeError(name)
