"""Keep each verification run's scratch directory local and independent."""
from pathlib import Path
from uuid import uuid4
import pytest

ROOT=Path(__file__).resolve().parents[1]


def pytest_configure(config):
    selected=config.option.basetemp
    if selected is None:
        config.option.basetemp=str(ROOT/'temp/pytest-runs'/uuid4().hex)
    elif not Path(selected).resolve().is_relative_to(ROOT):
        raise pytest.UsageError('Test scratch directories must stay inside this project')
