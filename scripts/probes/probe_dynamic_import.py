"""Must be rejected: the name is a literal, and importlib still gets there."""

import importlib

evidence = importlib.import_module("playbook.evidence")
