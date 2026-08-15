"""Must be accepted: standard library only, no path into the package."""

import hashlib
import json
import re

digest = hashlib.sha256(json.dumps(re.findall(r"x", "xx")).encode()).hexdigest()
