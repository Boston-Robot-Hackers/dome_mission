# TF08 — Merge the Brain for Feature F08

**Date Created:** 2026-11-23

Task file name: `TF08-merge-the-brain.md`.

Each step is numbered `TF08.N`, starting at `.0`. For each step, add a test when
feasible; if not feasible, note why.

**Not approved for code.** This is the detail of dome2's TF23.4. Amended
2026-12-17 to match F08's *Amendments*.

## TF08.0 — Settle open points

**Status**: done 2026-12-17

**Description**: Decide these and record them in F08.

*Settled 2026-12-17, by the user:*

- the threading model: one thread, no waits in callbacks (F08, *Key decisions*);
- `list_objects` answers from `/oak/detections`: what the camera sees now.

*Settled 2026-12-17, by dome2's F23:*

- the announcement contract is `dome_voice_msgs/Announcement`;
- `get_status` says battery level and what the robot is doing, so the question
  of where it gets its speeds is gone. The level is `percent` on
  `/telemetry/battery` (dome_telemetry);
- `count_objects` is dropped;
- Nav2's behavior server is launched in the `explore` and `navigate` stacks
  (F08, *The behavior server*).

**Test**: none (a decision step).

## TF08.1 — The typed `/intent` message

**Status**: done 2026-12-17; the tests named here are TF08.6's

**Description**: Create `dome_mission_msgs` with the `/intent` message (D4): the
names dome_mission handles today plus `stop`, `turn_left`, `turn_right`,
`get_status`, `describe_scene`, `list_objects` and `get_help`. `mission_node`
subscribes to it, and the JSON parsing in `intent_parser.py` goes. dome_voice
(two nodes) and dome_pad publish the typed message in the same step, so `/intent`
never has two types. Add the package to dome2's `stack/packages.yaml`.

*Creating its GitHub repo is outward-facing: ask the user first.*

**Test**: unit tests for each name, its slots, and an unknown name; dome_voice's
and dome_pad's publishers build a message `mission_node` accepts.

## TF08.2 — Single active-goal and stop

**Status**: done 2026-12-17, but for its tests (TF08.6)

**Description**: One place that tracks the active goal across all action
clients (`ExploreArea`, `NavigateToPose`, `Spin`). A new motion intent preempts
it. This also closes the parked "late result clobbers a newer goal handle" bug.

`stop` cancels more than the active goal: **every Nav2 and explorer goal, whoever
sent it** (D3), so one from rviz2 or `dm explore-start` stops too. It does not
latch the master stop (D2).

*Done 2026-12-17 (commit `38b179f`):* a cancel that comes before the action
server has accepted the goal is kept, with `dome_common`'s `SingleGoal`.

**Test**: unit tests with fake clients: stop while idle, stop during each goal
type, stop with a goal another node sent, preempt, late result after preempt.

## TF08.3 — Motion behaviors

**Status**: built 2026-12-17; refused correctly with Nav2 down, not yet turned on the robot

**Description**: Turns as Nav2 `Spin` ±90°: send the goal and return, with the
result in a callback. Replace the 1 s `wait_for_server` in the drive path with
`server_is_ready()`. With no `Spin` server (Nav2 down), the turn is refused and an
announcement says why (D6). `drive_square` is not built; `dm pattern` covers it.

**Test**: tests with a mocked action server: a turn each way, stop mid-turn, a
rejected goal, and no server; no handler calls `wait_for_server`.

## TF08.4 — Query handlers

**Status**: built 2026-12-17 and heard from a lone `mission_node`; tests are TF08.6's

**Description**: Port `describe_scene`, `list_objects` and `get_help` from
dome_control's `PerceptionBehavior` and `MotionBehavior`. `get_status` is new:
battery level and what the robot is doing (D7); find the battery's topic first.
Answer each as a `dome_voice_msgs/Announcement` on `/announcement`. The robot's
pose, wherever a handler needs it, comes from TF.

**Test**: node tests with a mocked `/describe_scene` and scripted
`/oak/detections`, asserting the announcement text and priority; `get_status`
with and without a battery reading.

## TF08.5 — Republish state on every transition

**Status**: done 2026-12-17

**Description**: Make `/mission/state` follow every behavior, including after
`on_done`. This closes the parked "state not republished" bug.

*Done 2026-12-17 (commit `38b179f`):* the state follows the end of the work for
the behaviours that exist today. The turns get it when TF08.3 builds them.

**Test**: node test asserting the state sequence for a turn and for a stop.

## TF08.6 — Test suite for F08

**Status**: not done

**Description**: Review coverage across TF08.1–TF08.5 and fill gaps.

**Test**: full `/usr/bin/python3 -m pytest test/` passes.

## TF08.7 — Live demo in sim

**Status**: not done

**Description**: Run F08's *How to Demo* with dome_control not running. Record command, setup, expected and actual
results.

**Test**: manual (needs the live sim stack).

## What was built (2026-12-17)

- **`dome_mission_msgs/Intent`**: `name` (one of its constants), `source`, and the
  two slots `label` and `map_name`. dome_voice (`voice_input`, `llm_node`) and
  dome_pad (`pad_buttons`) publish it. `intent_parser.py` is deleted.
- **A stop** gives up this node's goals, then sends an empty cancel request to
  `explore_area`, `navigate_to_pose`, `navigate_through_poses` and `spin`. It is
  sent once: the repeat while a `/stop` holds is dome2's TF23.6.
- **`list_objects` says the camera's own class names.** dome_control used
  dome_semantic's display names; dome_mission may not import dome_semantic
  (dome2 F23, *Target*).
- **`get_status` knows only what `mission_node` started.** A survey begun with
  `dm explore-start` is reported as idle.
- **Checked by running** a lone `mission_node` with no Nav2: the four answers
  were published on `/announcement`, a turn was refused aloud, a stop returned
  the state to IDLE, and an unknown name was logged and dropped.

**dome2's TF23.5 (built 2026-12-17) starts `mission_node`** through this
package's new `launch/robot.launch.py`, wherever dome2 starts voice.
`mission_explore.launch.py` is deleted.
