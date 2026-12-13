import json
import logging

import pytest

from ingredia.logging_setup import configure_logging


def test_log_lines_are_json(capsys: pytest.CaptureFixture[str]) -> None:
    configure_logging("INFO")
    logging.getLogger("ingredia.test").info("hello %s", "world")
    line = capsys.readouterr().out.strip()
    record = json.loads(line)
    assert record["message"] == "hello world"
    assert record["level"] == "INFO"
    assert record["logger"] == "ingredia.test"


def test_structured_fields_are_merged_into_the_json_line(
    capsys: pytest.CaptureFixture[str],
) -> None:
    configure_logging("INFO")
    logging.getLogger("ingredia.test").info("turn", extra={"ingredia": {"searches": 2}})
    record = json.loads(capsys.readouterr().out.strip())
    assert record["searches"] == 2
