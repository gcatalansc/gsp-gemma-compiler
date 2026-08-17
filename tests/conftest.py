from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest

from gspgemma.paths import REPORTS_ENV_VAR, set_reports_root_override


@pytest.fixture(autouse=True)
def isolate_generated_reports(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    if not os.environ.get(REPORTS_ENV_VAR):
        monkeypatch.setenv(REPORTS_ENV_VAR, str(tmp_path / "reports"))
    set_reports_root_override(None)
    yield
    set_reports_root_override(None)
