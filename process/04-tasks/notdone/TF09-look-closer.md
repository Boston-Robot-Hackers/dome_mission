# TF09 Go and look closer at uncertain candidates (F09)

**Date Created:** 2026-12-28

- **TF09.0 is a check on recordings, outside any package.** The user
  decides on its result.
- **TF09.1 onward wait on dome_semantic F43 being kept** and on TF09.0.

## TF09.0 — Do close views settle it? From the recordings

**Status**: done (2026-12-28): within 1 m, 8 of 10 placed things have a
nearest view the user called an object and none of 5 pieces of furniture
does; 85 of 121 candidates were never seen that close. Waiting on the
user's decision. `process/04-tasks/results/TF09-results.md`

**Description**: With the user's labels of dome_semantic TF43.2 (and the
tiles of `disc3` and `sun01` once labelled): for each tracked candidate,
its nearest view the colour picture shows, and whether any view was
called an object.

- Candidates seen within 1 m, 1 to 1.5 m, and only beyond: the share with
  an *object* view.
- For the things the user placed: the range of their best view.
- For furniture and fragments: whether a close view ever passed.

Written to `process/04-tasks/results/TF09-results.md`. **The user
decides** whether to go on.

**Test**: none; a measurement and a decision.

## TF09.1 — Settle the open questions

**Status**: not done

**Description**: Decided 2026-12-28: looking closer is a behaviour of its
own, runnable alone or at the same time as exploring. Still to settle
with the user: when both run, which gets the robot next; how many looks
before dropping; the budget; the distance to stand at (TF09.0 points to
under 0.75 m). Recorded in the feature file.

**Test**: none; decisions.

## TF09.2 — What dome_semantic publishes

**Status**: not done

**Description**: Agree, and write as a dome_semantic feature, the output
this behaviour reads: each candidate's position, best view score, and
count of close looks. No code here.

**Test**: none; an interface agreed.

## TF09.3 — Choose the next candidate and where to stand

**Status**: not done

**Description**: Pure code: from the candidates, the robot's pose and the
map, the next one to visit (no good view yet, under the look limit,
nearest first) and a pose about 1 m from it on open floor, facing it.
Shares the standing-pose step with F07.

**Test**: a candidate with a good view is not chosen; of two without, the
nearer is; one at its look limit is not; the pose is on free cells at the
set distance and faces the candidate; none is returned when no free spot
exists.

## TF09.4 — The behaviour

**Status**: not done

**Description**: Sequential code as F05 set out: choose, drive
(`NavigateToPose`), wait for a fresh view, record the look, repeat until
none is left or the budget is spent. Stoppable like explore and go-to.
Runs alone on a made map, or together with explore, taking turns by the
rule of TF09.1.

**Test**: with stand-in navigation and candidates: it visits in order,
stops at the budget, stops on cancel, and moves on when a drive fails;
with explore running too, each gets its turn by the rule and exploring
still finishes.

## TF09.5 — Robot run

**Status**: not done

**Description**: A room with six placed objects, scored against a sheet,
with and without close looks.

**Test**: none; a robot run the user watches.

## TF09.6 — Update the spec

**Status**: not done

**Description**: Add the behaviour to `process/02-doc/spec.md`.

**Test**: none; a document.

## TF09.7 — Write the tests

**Status**: not done

**Description**: Once the behaviour has settled, write the tests named in
TF09.3 and TF09.4 and run the suite.

**Test**: the suite passes.
