"""The active problem's reference file.

Every problem uses the same worksheet (decision_spec.csv). Pick the problem with
the DG_PROBLEM environment variable (default: chlorine):

    DG_PROBLEM=jet_fuel uv run python experiments/decision_guard/v1/run_live.py

The rest of the code imports problem content only from here.
"""

from __future__ import annotations

import importlib
import os

from problems import PROBLEMS

NAME = os.getenv("DG_PROBLEM", "chlorine")
if NAME not in PROBLEMS:
    raise ValueError(f"DG_PROBLEM={NAME!r}; choose one of {PROBLEMS}")

_ref = importlib.import_module(f"problems.{NAME}")

TITLE: str = _ref.TITLE
PROBLEM_TEXT: str = _ref.PROBLEM_TEXT
ANSWER_TEXT: str = _ref.ANSWER_TEXT
DECISIONS = _ref.DECISIONS
BY_FIELD = _ref.BY_FIELD
FINAL_ANSWER_LEAK = _ref.FINAL_ANSWER_LEAK
judge_student = _ref.judge_student
normalize = _ref.normalize
HELP_REQUEST = _ref.HELP_REQUEST
SHARED_PATH = "_shared"
