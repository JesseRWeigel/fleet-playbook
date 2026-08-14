# AGENTS.md, operating rules for the thousand fleet

**Every agent reads this first and re-checks itself against it before reporting.**
This file is written to survive context compaction. If you have compacted and are unsure of
your constraints, re-read this file rather than reconstructing them from memory.

## Non-negotiable

1. **No secrets in git.** No API keys, tokens, cookies, passwords, or personal identifiers in
   any committed file. `.env.example` with placeholder values is fine; `.env` is never committed.
   If you need a secret at runtime, read it from the environment and document the variable name.
2. **Never claim done without running it.** "Nothing claims to be done until it has been run and
   the output observed." A project's README status line must contain real pasted command output,
   not a description of what the output would be.
3. **Write `BLOCKED: <reason>` rather than improvising.** If a task needs a credential, a paid
   service, a domain, or a decision only Jesse can make, append a line to `STATE.md` and stop.
   Do not build a degraded substitute and call it complete. Do not work around the disk guard.
4. **No deception.** No fake reviews, fake engagement, impersonation, plagiarism, scraping in
   violation of terms, or content that misrepresents authorship. If a task seems to require it,
   mark it BLOCKED and explain.
5. **Report failure faithfully.** If tests fail, say so and paste the output. If you finished 6 of
   9 subtasks, say which 3 are missing and why. A partial result reported honestly is worth more
   than a complete-sounding summary that dissolves on inspection.

## Definition of done

A task is done when **all** of these hold:

- The deliverable exists at `projects/<slug>/`.
- `projects/<slug>/README.md` states what it is, how to run it, what's unfinished, and carries a
  `## Status` section with pasted output of the verify command.
- The verify command exits 0, run from a clean shell.
- If code: a git repo exists, is committed, and (unless `Repo: none`) is pushed to GitHub.
- A run record has been appended to `logs/runs.jsonl` via `tools/logrun.py`.

## Verification protocol

The agent that builds a thing does not get to declare it working.

- **Builder** writes code and a verify command, then runs it and reports honestly.
- **Verifier** is a *separate agent starting from clean context*. It receives only the task brief
  and the repo path, never the builder's transcript, because inheriting the builder's reasoning
  means inheriting the builder's blind spots. It runs the verify command itself, reads the diff,
  and returns pass/fail with pasted evidence.
- A clean verifier report on a large diff is *suspicious*, not reassuring. Budget roughly two real
  defects per non-trivial project and look until you find them or can say why they aren't there.

## Concurrency and isolation

- **Max 8 concurrent agents.** 12 cores is the hard ceiling; beyond 8 the box thrashes.
- **Fan out on read work only**, surveys, evals, catalog generation, research.
- **One writer per directory, always.** Two agents writing into the same `projects/<slug>/` will
  clobber each other. Use a git worktree for parallel work on the same repo.
- Check `nvidia-smi` and `df -h` before starting anything heavy. A `PreToolUse` disk guard blocks
  large downloads below 40 GB free; it is a safety rail, not an obstacle to route around.

## Model routing

Use the cheapest model that can do the job. `tools/genkit/genkit.py` wraps all of them.

| Work | Model |
|---|---|
| Planning, architecture, final verification | Claude Opus (this fleet's default) |
| Independent second opinion on a hard problem | `codex exec` (gpt-5.6-sol, xhigh) |
| Bulk classification, labeling, summarizing | `genkit --model tiny` (gemma4:e4b, local, free) |
| Code generation at volume | `genkit --model coder` (qwen3-coder:30b, local, free) |
| Long-context reading | `genkit --model longctx` (nemotron-3-nano, local) |
| Free hosted heavy reasoning | `genkit --model ultra` (nemotron-3-ultra-550b via OpenRouter) |
| Images | `genkit image` (gemini-3-pro-image) |
| Speech | `genkit tts` (gemini-2.5-flash-preview-tts) |

**Budget note:** the OpenRouter key is free-tier with a **$5 lifetime cap**. Use only `:free`
models there. Local Ollama and the Gemini free tier are the default for volume work.

## Context discipline

- Keep the task brief and this file in context. Do not read whole lockfiles, `node_modules`, or
  build output. Long context degrades retrieval well before the window is full.
- Prefer `rg`/`grep` with a targeted pattern over reading files end to end.
- Sub-agents exist partly to keep large exploration out of the parent's context. Have them return
  conclusions, not file dumps.
- Load MCP servers per task, not globally. Name in your brief the ones you need.

## Repo conventions

- Public by default. Private when content is personal (family, finances, health, private
  correspondence) or when publishing early would give away a genuine first-mover advantage.
- Commit author email must be `<email>`, Vercel deploys from private repos fail
  silently otherwise.
- Every repo: `README.md`, `.gitignore`, a license for public repos (MIT unless a reason otherwise).
- Never `git push --force` to a shared branch. Never commit to `main` on Jesse's pre-existing repos
  without saying so; branch instead.

## Known traps

Every one of these cost real time in this workspace. They recur.

**A verify command that passes on a broken implementation is the default failure.** Before
trusting one, stub out the core logic and confirm the command notices. A suite that only runs
offline tests while the real pipeline sits unexercised will pass on a syntax error in the main
module. If your verify skips a section because a dependency is unreachable, exit nonzero. A
skipped suite is "could not verify", never "verified".

**Commit early.** Agents die. Seven died simultaneously on a provider session limit here, and
their work survived only because it was recoverable from uncommitted working trees. Commit after
each working piece rather than once at the end.

**GitHub push protection rejects synthetic secrets.** A fake key that matches a real pattern gets
the whole push blocked, and it scans full history so a later fix does not help. Store
credential-shaped fixtures as templates your loader expands at runtime, for example
`sk-or-v1-{FILL:64}`, so no complete pattern exists on disk. Never use the allowlist bypass link.

**Never name a module after a stdlib module.** Python prepends a script's directory to
`sys.path`, so `tools/queue.py` made `import queue` inside `concurrent.futures` resolve to our
file, and `ThreadPoolExecutor` died pointing at stdlib internals. Check new names against
`sys.stdlib_module_names`.

**Do not `rmtree` a directory you only partly own.** Regenerating derived output must not delete
the `.git`, README, or license that something else put alongside it.

**A validator that shares code with the thing it validates cannot catch that code's bugs.** A
leak check reusing the filter's own regex inherited the same bug and reported clean on output
that was not. Write the second check independently.

**A page's entire script can fail to parse while every unit test passes.** One unbalanced
parenthesis meant an inline script never ran, so the page rendered as static HTML with no numbers
in it. All 43 Node tests passed the whole time, because they imported the modules directly and
never loaded the page. Load the page and assert on something the script must have produced, not
merely that the file exists and the tests are green.

**`body { overflow-x: hidden }` hides the bug and breaks the check that would find it.** Three
separate projects here reached for it, and in each one it both masked real overflow and made the
`documentElement.scrollWidth` probe vacuous, so the page reported clean while content sat off
screen. Do not hedge against overflow; find the element that overflows. Detect it by walking
elements and comparing `getBoundingClientRect().right` against `clientWidth`, ignoring anything
inside an ancestor with `overflow-x: auto`, because content scrolling inside its own container is
correct and only content escaping the page is not. Real causes found this way: grid items default
to `min-width: auto`, a `<select>` sizes to its widest option, a `fieldset` carries
`min-inline-size: min-content`, and Chromium propagates a table's min-content width into the root
scroll area even when clipped.

**Bash tilde-expands the replacement in `${var/#$HOME/~}`,** so the unescaped form substitutes
`$HOME` for `$HOME` and silently does nothing. It needs `\~`. This matters because verify output
gets pasted into READMEs, and an absolute `/home/<user>/...` path there is both private and
unportable.

**After fixing a path, grep the whole tree for the pattern.** Two projects had the same
hardcoded playwright path in TWO files, so repairing the one that failed left the second to fail
identically on the next run. The failing line tells you where the symptom surfaced, not how many
copies exist.

**Run your verify from OUTSIDE the source tree before calling it reproducible.** Three projects
in one day passed verify in place and failed in a fresh clone, all for the same reason: the
browser check resolved `playwright-core` from a hardcoded path to a SIBLING project, so it only
ever worked in the directory it was written in. A fourth had `.gitattributes` rules in the wrong
order, and git announced it would convert a CRLF fixture to LF on checkout, which would have made
the CRLF regression test pass without the parser ever seeing a `\r`.

`git clone . /tmp/x && cd /tmp/x && bash scripts/verify.sh` takes seconds and catches an entire
class of "works on my machine". Do it before publishing.

When an optional dependency genuinely is missing, still FAIL rather than skip, and make the
message actionable: name the install command and say what the rest of the suite covers without it.
A skipped check reports the same success as one that ran, and an unactionable failure only teaches
people to ignore the check.

**Do not commit build output.** One project here carried 82 MB of compiled binaries against its
own 0.87 MB of work, unreferenced by any code, because a download cache sat inside the repo.
Check `git ls-files` for anything over a megabyte before the first push. Untracking afterwards
fixes the working tree and not the history, and rewriting the history of a published repo is a
force-push you should ask about rather than perform.

**One NUL byte in a source file makes your secret scan blind to that whole file.** git and grep
classify a file containing a NUL as binary, and `grep -I` and `git grep -I` then skip it entirely.
Proven here by committing a real `ghp_` token and a `/home/<user>` path into such a file: the scan
printed "no credential-shaped strings" and the verify passed.

Three projects in this workspace had one, and in every case the NUL was CORRECT code that should
not be removed: tar's typeflag for a regular file, and a key separator chosen precisely because it
cannot occur in a filename. The fix is to write it as the two-character escape `\0` instead of
embedding the byte. Identical semantics, and the file stays text so the scan can read it.

Two lessons beyond the byte itself. A scan that skips a file reports the same "ok" as a scan that
read it and found nothing, which is the silent-failure pattern again. And detection needs its own
test: `grep -P '\x00'` is not available in every grep on this box and returned no matches while
Python found the byte immediately, so an audit built on it silently reported everything clean.

**Prove your sabotage worked before concluding the verify is weak.** Three times in one
session an attack "passed" because the attack itself did nothing:

- `KNOWN = [] or [...]` in Python evaluates to the second operand, so the list was never emptied.
- Patching a `short:` field when the rendered output reads from `long:`, so the text never changed.
- Setting a value that the code path under test does not consult.

Each time the honest-looking conclusion was "the verify has a gap", and each time the verify was
fine. So make the sabotage observable first: run the tool, look at the output with your own eyes,
and confirm it is now wrong. Only then does a passing verify mean anything. An attack you have not
verified is a no-op with a confident write-up attached, and it will make you weaken a check that
was already correct.

**The automated form of that is the three-gate rule, and gate 2 needs a null control.** A
sabotage counts only if it (1) APPLIES and changes the file, (2) CHANGES THE MEASURED OUTPUT, and
only then (3) is CAUGHT. A harness that measures the output with a fingerprint gets gate 2 for
free, and that is the trap: on 2026-08-06 a harness in this fleet fingerprinted the tool's output
including a CLI line reading `letters written to <out>`, where `<out>` was an absolute path inside
a per-sabotage temporary directory. Every fingerprint therefore differed from the baseline for a
reason having nothing to do with the sabotage, gate 2 passed automatically, and eleven sabotages
scored as proven were proving nothing.

So run a NULL CONTROL first, before any sabotage: copy the tree unchanged into a second directory
and require it to fingerprint identically to the baseline. If it does not, the measurement is a
function of where the code lives rather than of the code, and the whole run is void. Abort rather
than report a score. Scrub the working directory out of anything you hash, and use relative paths
in the commands you measure.

Two corollaries found the same day:

- **A guard inverts gate 2.** Code that is dormant when the input is correct, such as an auditor
  that finds nothing wrong with a correct document, cannot change the output when you disable it.
  For those the requirement is the opposite and stricter: output UNCHANGED and the unit suite
  FAILS. A "guard" sabotage that does change the output was never a guard, and should be rerun as
  a plain attack. Two sabotages were reclassified by that test.
- **A no-op can mean the corpus is too clean, not that the check is weak.** Removing PDF string
  escaping changed nothing, because balanced parentheses are legal unescaped in a PDF string and
  every description in the corpus was balanced. The fix was a fixture with an unclosed parenthesis,
  not deleting the sabotage. When a sabotage is a no-op, ask first whether the input ever exercises
  the code.

**Have verify check its own README.** Twelve verify scripts here pass without ever looking at
the README, which means a project can report 33 green checks while its README still says
"TODO: replace with a real description". That happened. The check is three lines: the README
exists, it contains a Status section, and that section contains the verify script's own success
line. Cheap, and it closes the gap between "the code works" and "the project is done".

While you are there, remember the count in the README is a claim like any other. A pasted
"49 tests passed" goes stale the moment someone adds a test, so either regenerate the block from
a real run or have verify assert the number still matches.

**Do not audit a tree while its builder is still writing to it.** A verifier here read
`src/parse.js`, then read it again ninety seconds later and found a field that had not existed,
because the builder was still working. Any verdict from that is untrustworthy in both directions:
a defect may already be fixed, and a pass may be against code that no longer exists. The fix is a
handshake, not a lock. The builder announces when the tree is settled and names the commit to
judge; the verifier pins a snapshot and waits. Detect the race by comparing file mtimes between
your own tool calls, which is how it was caught.

Where the two can overlap usefully: a verifier that has already confirmed a defect should hand it
over immediately rather than saving it for the final report, so the builder folds the fix into the
settled tree instead of a second round. Find-then-fix in series costs twice.

**The Playwright browser is one shared instance across all running agents.** A concurrent
agent can navigate it out from under you mid-check, so your measurements silently describe a
different project's page. Assert page identity inside every evaluation, for example by checking
`document.title` or a known element, and treat navigate-then-measure as one atomic step rather
than two. This is the same class of bug as the shared port below, and it produces the same
symptom: a green check taken against the wrong artifact.

**A validator that only compares two derivations passes when both are wrong together.** Checking
a published page against the analysis script that produced it cannot catch a bug in the analysis
script. Where a number matters, derive it a third time from the raw data with code that shares
nothing with the aggregator. An agent here made the aggregator undercount on purpose and only
the independent recount caught it.

**A stale local server on your port silently serves someone else's page.** Starting
`python3 -m http.server 8731` when 8731 is already bound fails, in the background, while `curl`
happily returns 200 from the *other* project's site that was already there. The check looked
green against entirely the wrong file. Bind to port 0 to get a free one, or assert on the served
content, not the status code.

**`max-width: 100%` on an image silently defeats a 1:1 rendering guarantee.** The standard
responsive idiom scaled 512px panels to 301px on a 390px viewport, which for a dithering
comparison meant the page was showing the browser's resampling while claiming it never did.
Measured in a real browser: 20 of 53 images affected, plus sideways body scroll. Give the image
its intrinsic size and let the container scroll. Check at a narrow viewport, not just at desktop.

**Case-insensitive credential regexes false-positive on base64.** `AKIA[0-9A-Z]{16}` matched
`AkiAqaMkgIem1yaUXNKiJ2M` inside an inline PNG because the sweep used `grep -i`. AWS key IDs are
uppercase by definition. Keep secret patterns case-sensitive where the real format is, or every
page with an embedded image becomes a false alarm.

**Resolve every outbound link against the deployed site.** A confidently-written
`github.com/JesseRWeigel/thousand-catalog` was a repo name that never existed. It looked correct
in review and 404'd in public. Fetch the live page and HEAD every link.

**A claim you wrote from reading may be refuted by measuring, so measure before publishing.** The
standard pitch for Riemersma dithering is isotropic artifacts. Measured, this implementation shows
*more* diagonal structure than Floyd-Steinberg. When a hypothesis fails, encode the refutation as
a passing test, otherwise the plausible version creeps back into the README later.

**Run it in a real browser before believing a web deliverable works.** A canvas bug throwing on
every frame survived five unit tests and a node runtime harness, because none of them ran the
draw loop.

**Silent failures are the worst class of bug in anything advisory.** `catch(() => null)` collapses
"could not check" and "checked, found nothing" into the same value, and downstream code cannot
recover the difference. Make the return type carry it.

**The GPU is one shared resource.** Check `nvidia-smi` and `/api/ps` before loading a model.
Measurement tasks need exclusive access and will silently produce garbage without it. The
workstation also runs a Minecraft bot swarm holding roughly 13 GB, which is not yours to stop.

**`pkill -f <pattern>` matches your own shell**, because the pattern appears in its command line.
Use `pgrep`, filter out your own PID, and kill explicit PIDs.

## Writing style for any prose deliverable

Jesse's stated preferences: **no em dashes, and no antithetical parallelism** (the
"it's not X, it's Y" / "not just X but Y" construction). Write plainly and directly.
