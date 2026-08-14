#!/usr/bin/env python3
"""Break the build on purpose and require the tests to notice.

Three gates. A sabotage counts only if it

  1. APPLIES. The target text is present and the file changed. A patch whose anchor has drifted
     does nothing at all, and a suite passing against an unmodified tree looks exactly like a
     suite that caught something.
  2. MOVES THE MEASUREMENT. `scripts/measure.py` prints a different fingerprint. A change that
     alters no output is a refactor, and requiring the tests to catch it would be requiring them
     to hold an opinion about style.
  3. Only then, is CAUGHT. The unit suite fails.

Each sabotage declares what gate two should look like, and is scored against that declaration
rather than against whatever it happens to do.

  attack  the fingerprint must differ from the baseline
  guard   dormant code, such as the digest test on an unedited snapshot. Disabling it changes no
          output at all, so the requirement inverts: the fingerprint must be IDENTICAL and the
          suite must fail anyway. A guard whose removal moves the output was never dormant and is
          reported as a misclassification rather than quietly scored.
  fatal   the measurement stops existing. The build raises instead of printing a fingerprint,
          which is a larger change than any different hash, and is scored separately so it can
          never be confused with a sabotage that merely moved a number.

The null control runs first. An unmodified copy of the tree, in a directory with a different name
and a different path length, must fingerprint identically. If it does not, the measurement tracks
where the code lives rather than what the code does, gate two passes for free for every sabotage
below, and the run is void.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKIP = {".git", ".venv", "__pycache__", "dist", ".pytest_cache"}

# (name, file, find, replace, mode), mode in attack, guard, fatal
SABOTAGES = [
    # --- the run log, read wrongly
    ("the first attempt rate reads the last run instead of the first", "playbook/claims.py",
     "return percent(sum(1 for runs in grouped.values() if runs[0].passed), len(grouped))",
     "return percent(sum(1 for runs in grouped.values() if runs[-1].passed), len(grouped))",
     "attack"),
    ("the run pass rate is divided by projects rather than runs", "playbook/claims.py",
     "return percent(sum(1 for run in ev.runs if run.exit_code == 0), len(ev.runs))",
     "return percent(sum(1 for run in ev.runs if run.exit_code == 0), len(ev.by_slug()))",
     "attack"),
    ("a regression is detected in the wrong direction", "playbook/claims.py",
     "if any(runs[i].passed and not runs[i + 1].passed for i in range(len(runs) - 1)):",
     "if any(not runs[i].passed and runs[i + 1].passed for i in range(len(runs) - 1)):",
     "attack"),
    ("the median verify time is reported as a mean", "playbook/claims.py",
     "return duration(statistics.median(run.seconds for run in ev.runs))",
     "return duration(statistics.mean(run.seconds for run in ev.runs))", "attack"),
    ("the span drops its inclusive day", "playbook/claims.py",
     "return count((last - first).days + 1)", "return count((last - first).days)", "attack"),
    ("every recorded exit code becomes zero", "playbook/evidence.py",
     'exit_code=int(record["exit_code"]),', "exit_code=0,", "attack"),
    # --- documents read wrongly
    ("a section runs on past its own heading", "playbook/evidence.py",
     'return (rest[:following.start()] if following else rest).strip("\\n")',
     'return rest.strip("\\n")', "attack"),
    ("the hardening table is matched by position rather than by header", "playbook/claims.py",
     '        if table.header[:2] == ("Project", "Defect"):\n            return count(len(table.rows))',
     "        if True:\n            return count(len(table.rows))", "attack"),
    ("the open-ended effort tier is held at its floor in both bounds", "playbook/claims.py",
     "    total = sum(tasks * (high if high is not None else low)\n"
     "                for _, tasks, low, high in _effort_rows(ev))",
     "    total = sum(tasks * low for _, tasks, low, high in _effort_rows(ev))", "attack"),
    # --- formatting, which is what the reader actually sees
    ("thousands separators are dropped", "playbook/claims.py",
     'return f"{value:,}"', 'return f"{value}"', "attack"),
    ("percentages lose their decimal place", "playbook/claims.py",
     'return f"{100.0 * part / whole:.1f}%"', 'return f"{100.0 * part / whole:.0f}%"', "attack"),
    # --- rendering
    ("the claim token pattern stops matching underscores", "playbook/render.py",
     'TOKEN = re.compile(r"\\{\\{\\s*([a-z0-9_]+)\\s*\\}\\}")',
     'TOKEN = re.compile(r"\\{\\{\\s*([a-z]+)\\s*\\}\\}")', "fatal"),
    ("reflow never wraps a line", "playbook/render.py",
     "            if line and sum(len(w) for w in line) + len(line) + len(word) > width:",
     "            if False:", "attack"),
    # --- the bundle
    ("bundle entries are left in discovery order", "playbook/bundle.py",
     "    return sorted(items, key=lambda entry: entry.path)", "    return items", "attack"),
    ("the claim table ships without its derivations", "playbook/bundle.py",
     'writer.writerow([name, " ".join(claim.value.split()), claim.source, claim.method])',
     'writer.writerow([name, " ".join(claim.value.split()), claim.source, ""])', "attack"),

    # --- guards, dormant while the tree is correct
    ("the snapshot digest check", "playbook/evidence.py",
     'if digest != entry["sha256"]:', "if False:", "guard"),
    ("the missing evidence file check", "playbook/evidence.py",
     "            if not os.path.exists(path):", "            if False:", "guard"),
    ("the empty run log check", "playbook/evidence.py",
     "        if not self.runs:", "        if False:", "guard"),
    ("the hand-typed number check", "playbook/render.py",
     "        if DIGIT.search(without_tokens):", "        if False:", "guard"),
    ("the unknown claim check", "playbook/render.py",
     'raise RenderError(f"{where}: {error}") from error',
     "return match.group(0)", "guard"),
    ("the chapter heading check", "playbook/render.py",
     '        if not lines or not lines[0].startswith("# "):', "        if False:", "guard"),
    ("the dead claim check", "playbook/render.py",
     "    return sorted(set(names()) - cited)", "    return []", "guard"),
]


def copy_tree(destination: str) -> None:
    os.makedirs(destination, exist_ok=True)
    for name in os.listdir(ROOT):
        if name in SKIP:
            continue
        source = os.path.join(ROOT, name)
        target = os.path.join(destination, name)
        if os.path.isdir(source):
            shutil.copytree(source, target, ignore=shutil.ignore_patterns(*SKIP))
        else:
            shutil.copy2(source, target)


def run(tree: str, args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, *args], cwd=tree, capture_output=True, text=True,
        env={**os.environ, "PYTHONPATH": tree, "PYTHONDONTWRITEBYTECODE": "1"},
    )


def fingerprint(tree: str) -> str | None:
    out = run(tree, ["scripts/measure.py"])
    for line in out.stdout.splitlines():
        if line.startswith("FINGERPRINT "):
            return line.split(" ", 1)[1].strip()
    return None


def tests_pass(tree: str) -> bool:
    return run(tree, ["-m", "unittest", "discover", "-s", "tests"]).returncode == 0


def main() -> int:
    workspace = tempfile.mkdtemp(prefix="fleet-playbook-sabotage-")

    baseline_tree = os.path.join(workspace, "baseline")
    copy_tree(baseline_tree)
    baseline = fingerprint(baseline_tree)
    if baseline is None:
        print("FAIL the baseline tree produced no fingerprint at all")
        return 1

    control_tree = os.path.join(workspace, "a-directory-named-something-else-entirely")
    copy_tree(control_tree)
    control = fingerprint(control_tree)
    if control != baseline:
        print("FAIL null control: an unmodified copy fingerprinted differently.")
        print(f"     baseline {baseline}\n     control  {control}")
        print("     The measurement tracks the working directory rather than the code, so gate "
              "two")
        print("     passes for free for every sabotage below. Not scoring this run.")
        return 1
    print(f"null control: an unmodified copy fingerprints identically ({baseline[:16]})")

    if not tests_pass(baseline_tree):
        print("FAIL the suite does not pass on an unsabotaged tree, so a failure below would "
              "mean nothing")
        return 1
    print("baseline: the suite passes before anything is broken\n")

    caught = 0
    caught_by_mode: dict[str, int] = {}
    failures: list[str] = []
    for index, (name, relative, find, replace, mode) in enumerate(SABOTAGES):
        tree = os.path.join(workspace, f"s{index:02d}")
        copy_tree(tree)
        path = os.path.join(tree, relative)
        with open(path, encoding="utf-8") as handle:
            original = handle.read()
        if find not in original:
            failures.append(f"{name}: DID NOT APPLY, the target text is not in {relative}")
            print(f"  gate 1 FAIL  {name}")
            continue
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(original.replace(find, replace, 1))

        moved = fingerprint(tree)
        if mode == "guard":
            if moved != baseline:
                failures.append(
                    f"{name}: declared a dormant guard, and the output moved. It was doing "
                    f"something visible, so it should be rerun as a plain attack.")
                print(f"  gate 2 FAIL  {name} (a dormant guard changed the output)")
                continue
        elif mode == "fatal":
            if moved is not None:
                failures.append(
                    f"{name}: declared fatal to the measurement, and the build still printed a "
                    f"fingerprint. Rescore it as an attack.")
                print(f"  gate 2 FAIL  {name} (the measurement survived)")
                continue
        else:
            if moved is None:
                failures.append(
                    f"{name}: declared an attack, and the measurement stopped existing rather "
                    f"than moving. Rescore it as fatal.")
                print(f"  gate 2 FAIL  {name} (no fingerprint to compare)")
                continue
            if moved == baseline:
                failures.append(
                    f"{name}: APPLIED and changed nothing measurable. Either the corpus never "
                    f"exercises that path, or this is a guard and should be scored as one.")
                print(f"  gate 2 FAIL  {name} (output unchanged)")
                continue

        if tests_pass(tree):
            failures.append(f"{name}: NOT CAUGHT, the suite passed on a broken tree")
            print(f"  gate 3 FAIL  {name}")
            continue

        caught += 1
        label = {"guard": "dormant guard", "fatal": "measurement destroyed"}.get(
            mode, "output moved")
        caught_by_mode[mode] = caught_by_mode.get(mode, 0) + 1
        print(f"  caught       {name} ({label})")

    print()
    breakdown = ", ".join(f"{count} {mode}" for mode, count in sorted(caught_by_mode.items()))
    print(f"{caught} of {len(SABOTAGES)} sabotages caught ({breakdown})")
    for message in failures:
        print(f"  FAIL {message}")
    if failures:
        print("SABOTAGE SUITE FAILED")
        return 1
    print("SABOTAGE SUITE PASSED")
    shutil.rmtree(workspace, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
