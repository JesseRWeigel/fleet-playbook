"""Every number the playbook states, and how it was derived.

A claim is a name, a value computed from the evidence snapshot, the file it came from, and one
sentence saying how. Chapters cite claims by name and never write a number themselves, so a
figure cannot drift away from the record: change the snapshot and the prose changes with it, and
`playbook.render` refuses to build a chapter that spells a number out by hand.

Nothing here reads pass or fail. These are measurements.
"""

from __future__ import annotations

import re
import statistics
from collections import Counter
from dataclasses import dataclass
from typing import Callable

from playbook.evidence import Evidence, EvidenceError

VERIFY_SCRIPT = "scripts/verify.sh"


@dataclass(frozen=True)
class Claim:
    name: str
    value: str
    source: str
    method: str
    kind: str = "scalar"


_REGISTRY: dict[str, Callable[[Evidence], Claim]] = {}


def claim(name: str, source: str, method: str, kind: str = "scalar"):
    def wrap(function: Callable[[Evidence], object]):
        def build(evidence: Evidence) -> Claim:
            return Claim(name, str(function(evidence)), source, method, kind)

        _REGISTRY[name] = build
        return function

    return wrap


def names() -> list[str]:
    return sorted(_REGISTRY)


def resolve(evidence: Evidence, name: str) -> Claim:
    if name not in _REGISTRY:
        raise EvidenceError(f"no claim named {name!r}")
    return _REGISTRY[name](evidence)


def resolve_all(evidence: Evidence) -> dict[str, Claim]:
    return {name: _REGISTRY[name](evidence) for name in names()}


# ----------------------------------------------------------------- formatting

def count(value: int) -> str:
    return f"{value:,}"


def percent(part: float, whole: float) -> str:
    if whole == 0:
        raise EvidenceError("a percentage with no denominator would be a fabricated number")
    return f"{100.0 * part / whole:.1f}%"


def duration(seconds: float) -> str:
    return f"{seconds:g} s"


# ----------------------------------------------------------------- the run log

@claim("runs_total", "runs.jsonl", "one line per recorded verify execution")
def _runs_total(ev: Evidence) -> str:
    return count(len(ev.runs))


@claim("projects_total", "runs.jsonl", "distinct slug over every recorded run")
def _projects_total(ev: Evidence) -> str:
    return count(len(ev.by_slug()))


@claim("runs_passed", "runs.jsonl", "runs whose recorded exit code is zero")
def _runs_passed(ev: Evidence) -> str:
    return count(sum(1 for run in ev.runs if run.exit_code == 0))


@claim("runs_failed", "runs.jsonl", "runs whose recorded exit code is not zero")
def _runs_failed(ev: Evidence) -> str:
    return count(sum(1 for run in ev.runs if run.exit_code != 0))


@claim("run_pass_rate", "runs.jsonl", "zero-exit runs over all runs")
def _run_pass_rate(ev: Evidence) -> str:
    return percent(sum(1 for run in ev.runs if run.exit_code == 0), len(ev.runs))


@claim("first_attempt_rate", "runs.jsonl",
       "projects whose earliest recorded run passed, over all projects")
def _first_attempt(ev: Evidence) -> str:
    grouped = ev.by_slug()
    return percent(sum(1 for runs in grouped.values() if runs[0].passed), len(grouped))


@claim("projects_rerun", "runs.jsonl", "projects with more than one recorded run")
def _projects_rerun(ev: Evidence) -> str:
    return count(sum(1 for runs in ev.by_slug().values() if len(runs) > 1))


@claim("projects_recovered", "runs.jsonl",
       "projects whose first run failed and whose last run passed")
def _projects_recovered(ev: Evidence) -> str:
    grouped = ev.by_slug()
    return count(sum(1 for runs in grouped.values()
                     if not runs[0].passed and runs[-1].passed))


@claim("projects_regressed", "runs.jsonl",
       "projects with a passing run followed later by a failing one")
def _projects_regressed(ev: Evidence) -> str:
    total = 0
    for runs in ev.by_slug().values():
        if any(runs[i].passed and not runs[i + 1].passed for i in range(len(runs) - 1)):
            total += 1
    return count(total)


@claim("projects_ending_failed", "runs.jsonl", "projects whose most recent run failed")
def _projects_ending_failed(ev: Evidence) -> str:
    return count(sum(1 for runs in ev.by_slug().values() if not runs[-1].passed))


@claim("project_ending_failed_names", "runs.jsonl",
       "slug of every project whose most recent run failed")
def _ending_failed_names(ev: Evidence) -> str:
    failing = [slug for slug, runs in ev.by_slug().items() if not runs[-1].passed]
    return ", ".join(failing) if failing else "none"


@claim("most_run_project", "runs.jsonl", "the slug with the most recorded runs")
def _most_run_project(ev: Evidence) -> str:
    slug, runs = max(ev.by_slug().items(), key=lambda item: (len(item[1]), item[0]))
    return f"{slug} ({count(len(runs))})"


@claim("rerun_table", "runs.jsonl", "count of projects by number of recorded runs", kind="block")
def _rerun_table(ev: Evidence) -> str:
    spread = Counter(len(runs) for runs in ev.by_slug().values())
    lines = ["| Runs recorded | Projects |", "|---|---:|"]
    for number, projects in sorted(spread.items()):
        lines.append(f"| {number} | {count(projects)} |")
    return "\n".join(lines)


@claim("verify_median", "runs.jsonl", "median wall clock of a recorded verify run")
def _verify_median(ev: Evidence) -> str:
    return duration(statistics.median(run.seconds for run in ev.runs))


@claim("verify_p90", "runs.jsonl", "ninetieth percentile wall clock of a recorded verify run")
def _verify_p90(ev: Evidence) -> str:
    ordered = sorted(run.seconds for run in ev.runs)
    return duration(ordered[int(0.9 * len(ordered))])


@claim("verify_slowest", "runs.jsonl", "longest recorded verify run")
def _verify_slowest(ev: Evidence) -> str:
    return duration(max(run.seconds for run in ev.runs))


@claim("verify_hours", "runs.jsonl", "sum of every recorded verify run, in hours")
def _verify_hours(ev: Evidence) -> str:
    return f"{sum(run.seconds for run in ev.runs) / 3600:.1f} h"


@claim("verify_over_minute", "runs.jsonl", "recorded runs taking longer than sixty seconds")
def _verify_over_minute(ev: Evidence) -> str:
    return count(sum(1 for run in ev.runs if run.seconds > 60))


@claim("verify_script_rate", "runs.jsonl",
       f"projects whose latest recorded command runs {VERIFY_SCRIPT}, over all projects")
def _verify_script_rate(ev: Evidence) -> str:
    grouped = ev.by_slug()
    using = sum(1 for runs in grouped.values() if VERIFY_SCRIPT in runs[-1].verify)
    return percent(using, len(grouped))


@claim("active_days", "runs.jsonl", "distinct calendar days carrying at least one run")
def _active_days(ev: Evidence) -> str:
    return count(len({run.day for run in ev.runs}))


@claim("span_days", "runs.jsonl", "days from the first recorded run to the last, inclusive")
def _span_days(ev: Evidence) -> str:
    from datetime import date
    days = sorted({run.day for run in ev.runs})
    first, last = date.fromisoformat(days[0]), date.fromisoformat(days[-1])
    return count((last - first).days + 1)


@claim("busiest_day", "runs.jsonl", "the calendar day with the most recorded runs, and its count")
def _busiest_day(ev: Evidence) -> str:
    spread = Counter(run.day for run in ev.runs)
    day, runs = max(spread.items(), key=lambda item: (item[1], item[0]))
    return f"{day} ({count(runs)} runs)"


@claim("log_first_day", "runs.jsonl", "date of the earliest recorded run")
def _log_first_day(ev: Evidence) -> str:
    return min(run.day for run in ev.runs)


@claim("log_last_day", "runs.jsonl", "date of the latest recorded run")
def _log_last_day(ev: Evidence) -> str:
    return max(run.day for run in ev.runs)


@claim("runs_without_repo", "runs.jsonl", "runs recorded with no repository url")
def _runs_without_repo(ev: Evidence) -> str:
    return count(sum(1 for run in ev.runs if not run.repo.strip()))


@claim("snapshot_captured", "manifest.json", "date the evidence snapshot was taken")
def _snapshot_captured(ev: Evidence) -> str:
    return ev.captured()


# ----------------------------------------------------------------- drift between records

@claim("state_verified_rows", "STATE.md", "rows under the verified heading of the state table")
def _state_rows(ev: Evidence) -> str:
    tables = ev.tables("STATE.md", "Verified, verify command exited 0")
    return count(sum(len(table.rows) for table in tables))


@claim("state_missing_projects", "STATE.md",
       "projects present in the run log and absent from the hand-maintained state table")
def _state_missing(ev: Evidence) -> str:
    tables = ev.tables("STATE.md", "Verified, verify command exited 0")
    listed = {row[1] for table in tables for row in table.rows if len(row) > 1}
    return count(len(set(ev.by_slug()) - listed))


@claim("results_verified_claim", "RESULTS.md",
       "the verified project count written into the results document")
def _results_claim(ev: Evidence) -> str:
    match = re.search(r"\*\*(\d+) verified\*\*", ev.doc("RESULTS.md"))
    if not match:
        raise EvidenceError("RESULTS.md no longer states a verified count")
    return count(int(match.group(1)))


@claim("state_blocked_rows", "STATE.md", "rows in the blocked table")
def _state_blocked(ev: Evidence) -> str:
    return count(sum(len(t.rows) for t in ev.tables("STATE.md", "Blocked")))


@claim("state_corrections", "STATE.md", "bolded entries under corrections worth keeping")
def _state_corrections(ev: Evidence) -> str:
    return count(len(ev.bold_leads("STATE.md", "Corrections worth keeping")))


@claim("wave_recovery_rows", "STATE.md",
       "verified rows whose note mentions the wave that stranded the work")
def _wave_rows(ev: Evidence) -> str:
    tables = ev.tables("STATE.md", "Verified, verify command exited 0")
    return count(sum(1 for table in tables for row in table.rows
                     if len(row) > 4 and "wave" in row[4].lower()))


@claim("agent_death_finding", "STATE.md",
       "what a provider session limit did to a wave of builders", kind="block")
def _agent_death(ev: Evidence) -> str:
    return _sentence(ev.section("STATE.md", "Corrections worth keeping"), "died simultaneously")


@claim("mid_session_pass_finding", "STATE.md",
       "the project logged as passing while it was not", kind="block")
def _mid_session(ev: Evidence) -> str:
    return _sentence(ev.section("STATE.md", "Corrections worth keeping"),
                     "logged as passing when it was not")


@claim("sandbox_finding", "STATE.md",
       "what the second execution channel could not reach", kind="block")
def _sandbox(ev: Evidence) -> str:
    return _sentence(ev.section("STATE.md", "Corrections worth keeping"), "no network route")


@claim("blocked_table", "STATE.md", "the blocked table as written", kind="block")
def _blocked_table(ev: Evidence) -> str:
    tables = ev.tables("STATE.md", "Blocked")
    if not tables:
        raise EvidenceError("STATE.md no longer carries a blocked table")
    lines = ["| Task | Blocker |", "|---|---|"]
    lines += [f"| {row[0]} | {row[1]} |" for row in tables[0].rows]
    return "\n".join(lines)


@claim("hardening_defects", "RESULTS.md",
       "rows in the table of defects found in projects that had already passed")
def _hardening_defects(ev: Evidence) -> str:
    for table in ev.tables("RESULTS.md"):
        if table.header[:2] == ("Project", "Defect"):
            return count(len(table.rows))
    raise EvidenceError("RESULTS.md no longer carries the hardening table")


@claim("hardening_projects", "RESULTS.md", "distinct projects named in that table")
def _hardening_projects(ev: Evidence) -> str:
    for table in ev.tables("RESULTS.md"):
        if table.header[:2] == ("Project", "Defect"):
            return count(len({row[0] for row in table.rows}))
    raise EvidenceError("RESULTS.md no longer carries the hardening table")


# ----------------------------------------------------------------- the catalog and its cost

def _effort_rows(ev: Evidence) -> list[tuple[str, int, float, float | None]]:
    table = ev.tables("THROUGHPUT.md")[0]
    parsed = []
    for row in table.rows:
        span = row[2].replace(",", "")
        pair = re.match(r"([\d.]+)\s*to\s*([\d.]+)", span)
        if pair:
            parsed.append((row[0], int(row[1]), float(pair.group(1)), float(pair.group(2))))
            continue
        open_ended = re.match(r"([\d.]+)\+", span)
        if not open_ended:
            raise EvidenceError(f"cannot read an hours range from {row[2]!r}")
        parsed.append((row[0], int(row[1]), float(open_ended.group(1)), None))
    return parsed


@claim("catalog_total", "THROUGHPUT.md", "sum of the effort distribution")
def _catalog_total(ev: Evidence) -> str:
    return count(sum(row[1] for row in _effort_rows(ev)))


@claim("effort_table", "THROUGHPUT.md", "the effort distribution as published", kind="block")
def _effort_table(ev: Evidence) -> str:
    lines = ["| Effort | Tasks | Agent-hours each |", "|---|---:|---|"]
    for name, tasks, low, high in _effort_rows(ev):
        span = f"{low:g} to {high:g}" if high is not None else f"{low:g} or more"
        lines.append(f"| {name} | {count(tasks)} | {span} |")
    return "\n".join(lines)


@claim("agent_hours_floor", "THROUGHPUT.md",
       "tasks times the low end of their own hours range, summed")
def _agent_hours_floor(ev: Evidence) -> str:
    total = sum(tasks * low for _, tasks, low, _ in _effort_rows(ev))
    return f"{count(round(total))} h"


@claim("agent_hours_ceiling", "THROUGHPUT.md",
       "the same sum at the high end, with the open-ended tier held at its floor")
def _agent_hours_ceiling(ev: Evidence) -> str:
    total = sum(tasks * (high if high is not None else low)
                for _, tasks, low, high in _effort_rows(ev))
    return f"{count(round(total))} h"


@claim("concurrency_cap", "AGENTS.md", "the concurrent agent cap stated in the operating rules")
def _concurrency_cap(ev: Evidence) -> str:
    match = re.search(r"Max (\d+) concurrent agents", ev.doc("AGENTS.md"))
    if not match:
        raise EvidenceError("AGENTS.md no longer states a concurrency cap")
    return match.group(1)


@claim("floor_days_at_cap", "THROUGHPUT.md and AGENTS.md",
       "the hours floor divided by the concurrency cap, run around the clock")
def _floor_days(ev: Evidence) -> str:
    hours = sum(tasks * low for _, tasks, low, _ in _effort_rows(ev))
    cap = int(re.search(r"Max (\d+) concurrent agents", ev.doc("AGENTS.md")).group(1))
    return f"{hours / cap / 24:.0f} days"


@claim("catalog_done_rate", "runs.jsonl and THROUGHPUT.md",
       "projects with a recorded run, over the catalog total")
def _catalog_done_rate(ev: Evidence) -> str:
    return percent(len(ev.by_slug()), sum(row[1] for row in _effort_rows(ev)))


# ----------------------------------------------------------------- routing and cost control

@claim("routing_table", "AGENTS.md", "the model routing table as written", kind="block")
def _routing_table(ev: Evidence) -> str:
    for table in ev.tables("AGENTS.md", "Model routing"):
        if table.header == ("Work", "Model"):
            lines = ["| Work | Model |", "|---|---|"]
            lines += [f"| {row[0]} | {row[1]} |" for row in table.rows]
            return "\n".join(lines)
    raise EvidenceError("AGENTS.md no longer carries the routing table")


@claim("routing_rows", "AGENTS.md", "rows in the model routing table")
def _routing_rows(ev: Evidence) -> str:
    table = next(t for t in ev.tables("AGENTS.md", "Model routing") if t.header == ("Work", "Model"))
    return count(len(table.rows))


@claim("routing_free_rows", "AGENTS.md",
       "routing rows whose model is marked local or free")
def _routing_free(ev: Evidence) -> str:
    table = next(t for t in ev.tables("AGENTS.md", "Model routing") if t.header == ("Work", "Model"))
    free = [row for row in table.rows if re.search(r"(?i)\b(local|free)\b", row[1])]
    return count(len(free))


@claim("openrouter_cap", "AGENTS.md", "the lifetime cap on the hosted free tier key")
def _openrouter_cap(ev: Evidence) -> str:
    match = re.search(r"\*\*\$(\d+) lifetime cap\*\*", ev.doc("AGENTS.md"))
    if not match:
        raise EvidenceError("AGENTS.md no longer states the hosted key cap")
    return f"${match.group(1)}"


@claim("traps_recorded", "AGENTS.md", "bolded entries under known traps")
def _traps(ev: Evidence) -> str:
    return count(len(ev.bold_leads("AGENTS.md", "Known traps")))


def _sentence(text: str, marker: str) -> str:
    """One sentence of source text, whitespace flattened so a line break cannot hide a phrase."""
    for part in re.split(r"(?<=[.;])\s+", " ".join(text.split())):
        if marker in part:
            return " ".join(part.split())
    raise EvidenceError(f"no sentence containing {marker!r}")


@claim("done_definition", "AGENTS.md",
       "the definition of done from the operating rules, verbatim", kind="block")
def _done_definition(ev: Evidence) -> str:
    return ev.section("AGENTS.md", "Definition of done")


@claim("verifier_rule", "AGENTS.md",
       "who is allowed to declare a thing working", kind="block")
def _verifier_rule(ev: Evidence) -> str:
    section = ev.section("AGENTS.md", "Verification protocol")
    for paragraph in section.split("\n\n"):
        if paragraph.lstrip().startswith("- **Builder**"):
            return paragraph.strip()
    raise EvidenceError("AGENTS.md no longer states the builder and verifier split")


@claim("null_control_rule", "AGENTS.md",
       "the null control paragraph from the known traps, verbatim", kind="block")
def _null_control(ev: Evidence) -> str:
    section = ev.section("AGENTS.md", "Known traps")
    for paragraph in section.split("\n\n"):
        if "NULL CONTROL" in paragraph:
            return " ".join(paragraph.split())
    raise EvidenceError("AGENTS.md no longer states the null control rule")


@claim("skip_rule", "AGENTS.md", "what a step that cannot run must do")
def _skip_rule(ev: Evidence) -> str:
    return _sentence(ev.section("AGENTS.md", "Known traps"), "A skipped suite is")


@claim("api_ledger", "STATE.md",
       "the measured corpus of the fleet's own hosted-model spend", kind="block")
def _api_ledger(ev: Evidence) -> str:
    return _sentence(ev.state_note("cost-accountant"), "Corpus:")


@claim("breakeven_finding", "STATE.md",
       "the measured break-even between a local model and a hosted tier", kind="block")
def _breakeven(ev: Evidence) -> str:
    return _sentence(ev.state_note("breakeven"), "never breaks even")


@claim("standby_finding", "STATE.md",
       "what charging idle hours does to that break-even", kind="block")
def _standby(ev: Evidence) -> str:
    return _sentence(ev.state_note("breakeven"), "Standby is a measured")


@claim("local_privacy_finding", "STATE.md",
       "why one project is only allowed to exist on a local model", kind="block")
def _local_privacy(ev: Evidence) -> str:
    return _sentence(ev.state_note("machine-diary"), "hosted API would mean")


@claim("determinism_finding", "STATE.md",
       "what thinking traces cost in reproducibility on a local model", kind="block")
def _determinism(ev: Evidence) -> str:
    return _sentence(ev.state_note("thinking-traces"), "Grades that flipped")
