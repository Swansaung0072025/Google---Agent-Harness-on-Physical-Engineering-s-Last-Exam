"""Tests for the agent budget cap from PLE_AGENT_TIME_BUDGET_SEC.

The eval jobs give one task less time than the evaluator allows, so the agent
finishes and reports before GitHub cancels the job.
"""

import time

import pytest

import taskbridge

TASK = {"instruction": "test task", "limits": {"agent_timeout_sec": 21600}}


def test_env_cap_lowers_the_session_deadline(monkeypatch):
    monkeypatch.setenv(taskbridge.AGENT_BUDGET_ENV, "19200")
    session = taskbridge.Session(None, TASK)

    remaining = session.time_left()
    assert remaining is not None
    assert remaining <= 19200
    assert remaining > 19200 - 5


def test_no_env_cap_keeps_the_evaluator_budget(monkeypatch):
    monkeypatch.delenv(taskbridge.AGENT_BUDGET_ENV, raising=False)
    session = taskbridge.Session(None, TASK)

    remaining = session.time_left()
    assert remaining is not None
    assert remaining <= 21600
    assert remaining > 21600 - 5


@pytest.mark.parametrize("value", ["", "  ", "0", "-5", "abc"])
def test_bad_env_cap_is_ignored(monkeypatch, value):
    monkeypatch.setenv(taskbridge.AGENT_BUDGET_ENV, value)
    assert taskbridge._env_budget_cap() is None


def test_cap_never_raises_a_budget(monkeypatch):
    monkeypatch.setenv(taskbridge.AGENT_BUDGET_ENV, "99999")
    session = taskbridge.Session(None, TASK)

    remaining = session.time_left()
    assert remaining is not None
    assert remaining <= 21600
    assert remaining > 21600 - 5
