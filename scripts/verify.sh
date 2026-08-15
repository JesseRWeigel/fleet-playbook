#!/usr/bin/env bash
# The verify command. Its exit code is the result.
#
# Nothing here prints success for a step it did not run. A dependency that is missing is a FAILURE
# and not a skip, because a skipped check and a passing check look identical in a log a week later.
#
# The tree is digested before and after. A verify run that edits the repository can pass on a later
# run for reasons an earlier run created, which is indistinguishable from working.

set -uo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT" || exit 1

STEP=0
FAILED=0

step() {
  STEP=$((STEP + 1))
  printf '\n== %d. %s\n' "$STEP" "$1"
}

check() {
  if [ "$1" -eq 0 ]; then
    printf '   PASS\n'
  else
    printf '   FAIL (exit %d)\n' "$1"
    FAILED=$((FAILED + 1))
  fi
}

digest_tree() {
  "$PY" - <<'EOF'
import hashlib, os, subprocess
out = subprocess.run(["git", "ls-files"], capture_output=True, text=True)
digest = hashlib.sha256()
for name in sorted(out.stdout.split()):
    if os.path.exists(name):
        with open(name, "rb") as handle:
            digest.update(name.encode())
            digest.update(handle.read())
print(digest.hexdigest())
EOF
}

# ---------------------------------------------------------------- interpreter and dependencies

step "python, standard library only"
PY="$(command -v python3 || true)"
if [ -z "$PY" ]; then
  printf '   FAIL no python3 on PATH. Install python 3.10 or newer; every check below needs it.\n'
  exit 1
fi
"$PY" - <<'EOF'
import sys

if sys.version_info < (3, 10):
    raise SystemExit(f"   FAIL python {sys.version.split()[0]} is too old, 3.10 or newer needed")
print(f"   python {sys.version.split()[0]}, no third party packages")
EOF
check $?
if ! command -v git >/dev/null 2>&1; then
  printf '   FAIL git is not on PATH, and the privacy scan reads the tracked file list from it\n'
  exit 1
fi
if [ "$FAILED" -ne 0 ]; then
  printf '\nVERIFY FAILED: the interpreter is unusable, so nothing below could be run honestly.\n'
  exit 1
fi

export PYTHONPATH="$ROOT"
export PYTHONDONTWRITEBYTECODE=1

BEFORE="$(digest_tree)"

# ---------------------------------------------------------------- the checks

step "unit tests"
"$PY" -m unittest discover -s tests 2>&1 | tail -4
check "${PIPESTATUS[0]}"

step "the measurement is deterministic"
A="$("$PY" scripts/measure.py | grep '^FINGERPRINT')"
B="$("$PY" scripts/measure.py | grep '^FINGERPRINT')"
if [ -n "$A" ] && [ "$A" = "$B" ]; then
  printf '   %s\n' "$A"
  check 0
else
  printf '   two runs disagreed:\n     %s\n     %s\n' "$A" "$B"
  check 1
fi

step "sabotage suite, three gates and a null control"
"$PY" scripts/sabotage.py 2>&1 | tail -4
check "${PIPESTATUS[0]}"

step "independent recomputation, reading the raw log with no help from the package"
"$PY" scripts/check_independent.py 2>&1 | tail -8
check "${PIPESTATUS[0]}"

step "privacy scan with a planted control"
"$PY" scripts/privacy_scan.py
check $?

step "every claim is cited and every token resolves"
"$PY" -m playbook check
check $?

step "the published page is not stale"
"$PY" scripts/build_docs.py --check
check $?

step "the bundle builds, twice, to the same bytes"
OUT_ONE="$(mktemp -d)"
OUT_TWO="$(mktemp -d)"
"$PY" -m playbook build --out "$OUT_ONE" >/dev/null 2>&1 &&
  "$PY" -m playbook build --out "$OUT_TWO" >/dev/null 2>&1
BUILD_STATUS=$?
if [ "$BUILD_STATUS" -ne 0 ]; then
  printf '   the bundle would not build\n'
  check 1
else
  "$PY" - "$OUT_ONE" "$OUT_TWO" <<'EOF'
import hashlib, os, sys

one, two = sys.argv[1], sys.argv[2]
problems = []


def digest(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


first = digest(os.path.join(one, "fleet-playbook.zip"))
if first != digest(os.path.join(two, "fleet-playbook.zip")):
    problems.append("two builds produced different archives")
tree = os.path.join(one, "fleet-playbook")
names = sorted(os.path.relpath(os.path.join(base, name), tree)
               for base, _, files in os.walk(tree) for name in files)
for wanted in ("README.md", "claims.csv", "evidence/manifest.json", "evidence/runs.jsonl"):
    if wanted not in names:
        problems.append(f"the bundle is missing {wanted}")
chapters = [name for name in names if name.startswith("chapters/")]
if len(chapters) < 5:
    problems.append(f"only {len(chapters)} chapters in the bundle")
for name in names:
    with open(os.path.join(tree, name), encoding="utf-8") as handle:
        if "{{" in handle.read() and not name.startswith("evidence/"):
            problems.append(f"{name} ships with an unresolved token")
print(f"   {len(names)} files, {len(chapters)} chapters, archive {first[:16]}, "
      f"{len(problems)} problem(s)")
sys.exit(1 if problems else 0)
EOF
  check $?
fi
rm -rf "$OUT_ONE" "$OUT_TWO"

step "a hand-typed number in a chapter is refused"
CONTROL="$(mktemp -d)"
"$PY" - "$CONTROL" <<'EOF'
import os, shutil, subprocess, sys

destination = sys.argv[1]
tracked = subprocess.run(["git", "ls-files"], capture_output=True, text=True).stdout.split()
for name in tracked:
    target = os.path.join(destination, name)
    os.makedirs(os.path.dirname(target), exist_ok=True)
    shutil.copy2(name, target)
planted = os.path.join(destination, "content", "chapters", "99-planted.md")
with open(planted, "w", encoding="utf-8") as handle:
    handle.write("# A chapter with a number in it\n\nThe log holds 255 runs, typed by hand.\n")
EOF
if (cd "$CONTROL" && PYTHONPATH="$CONTROL" "$PY" -m playbook check) > "$CONTROL/out.txt" 2>&1; then
  printf '   a chapter stating a number by hand was accepted, so the rule is not enforced\n'
  check 1
else
  MESSAGE="$(tail -1 "$CONTROL/out.txt")"
  printf '   refused: %s\n' "${MESSAGE:0:100}"
  check 0
fi
rm -rf "$CONTROL"

step "the README carries a real transcript"
"$PY" - <<'EOF'
import os
import re
import sys

WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
         "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
         "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18, "nineteen": 19,
         "twenty": 20, "twenty one": 21, "twenty two": 22, "twenty three": 23}


def spelled(readme, pattern, label, problems):
    """A count written out in the README prose, read back as a number."""
    match = re.search(pattern, readme, re.I | re.M)
    if not match:
        problems.append(f"the README no longer states {label}")
        return None
    word = " ".join(match.group(1).lower().split())
    if word not in WORDS:
        problems.append(f"the README states {label} as {word!r}, which is not a number")
        return None
    return WORDS[word]


def counts_agree(readme, transcript):
    """A count in the README is a claim like any other, so check it against the real run."""
    problems = []
    steps = re.search(r"VERIFY PASSED: fleet-playbook, (\d+) of (\d+) steps", transcript)
    sabotages = re.search(r"(\d+) of (\d+) sabotages caught \((\d+) attack, (\d+) fatal, "
                          r"(\d+) guard\)", transcript)
    if not steps or not sabotages:
        return ["the pasted transcript does not carry the step and sabotage totals"]

    pairs = [
        (r"^([A-Za-z]+) steps\.", "the number of verify steps", int(steps.group(2))),
        (r"breaks the build ([a-z]+(?: [a-z]+)?) ways", "the number of sabotages",
         int(sabotages.group(2))),
        (r"scored as ([a-z]+(?: [a-z]+)?) attacks", "the attack count", int(sabotages.group(3))),
        (r"([a-z]+(?: [a-z]+)?) dormant guards", "the guard count", int(sabotages.group(5))),
        (r"against ([a-z]+(?: [a-z]+)?) probe files", "the probe count",
         len([n for n in os.listdir("scripts/probes") if n.startswith("probe_")])),
        (r"^([A-Za-z]+) chapters on", "the chapter count",
         len([n for n in os.listdir("content/chapters") if n.endswith(".md")])),
    ]
    for pattern, label, actual in pairs:
        stated = spelled(readme, pattern, label, problems)
        if stated is not None and stated != actual:
            problems.append(f"the README says {label} is {stated}, the run says {actual}")
    return problems


with open("README.md", encoding="utf-8") as handle:
    readme = handle.read()

problems = []
outside = re.sub(r"```.*?```", "", readme, flags=re.S)
for marker in ("TODO", "NOT YET VERIFIED", "replace with a real description"):
    if marker in outside:
        problems.append(f"the README still carries the scaffold marker {marker!r}")
if "## Status" not in readme:
    problems.append("the README has no Status section")
else:
    status = readme.split("## Status", 1)[1]
    if "VERIFY PASSED: fleet-playbook" not in status:
        problems.append("the Status section does not contain a passing transcript")
    if "## Unfinished" not in readme:
        problems.append("the README does not say what is unfinished")
    fenced = re.findall(r"```(?:text)?\n(.*?)```", status, flags=re.S)
    if not fenced or len(fenced[0].splitlines()) < 20:
        problems.append("the Status transcript is too short to be a real run")
    else:
        problems += counts_agree(readme, fenced[0])
# The line count is deliberately not printed. This transcript gets pasted into the README, and a
# number that changes when it is pasted can never match the run that produced it.
print(f"   status section, unfinished section, pasted transcript, {len(problems)} problem(s)")
sys.exit(1 if problems else 0)
EOF
check $?

# ---------------------------------------------------------------- the tree must be unchanged

step "verify did not modify the tree it was verifying"
AFTER="$(digest_tree)"
if [ "$BEFORE" = "$AFTER" ]; then
  printf '   %s tracked files unchanged\n' "$(git ls-files | wc -l)"
  check 0
else
  printf '   the tree changed during verification\n     before %s\n     after  %s\n' \
    "$BEFORE" "$AFTER"
  check 1
fi

# ---------------------------------------------------------------- result

printf '\n'
if [ "$FAILED" -eq 0 ]; then
  printf 'VERIFY PASSED: fleet-playbook, %d of %d steps\n' "$STEP" "$STEP"
  exit 0
fi
printf 'VERIFY FAILED: %d of %d steps failed\n' "$FAILED" "$STEP"
exit 1
