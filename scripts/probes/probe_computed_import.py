"""Must be rejected: the name is computed, so no reader can tell what it loads."""

import importlib

name = "play" + "book.render"
module = importlib.import_module(name)
