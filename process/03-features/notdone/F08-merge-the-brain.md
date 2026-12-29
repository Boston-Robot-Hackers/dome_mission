# F08 — Merge the Brain into dome_mission

**Priority**: Medium

**Date Created:** 2026-11-23

**Done:** no

**Tasks File Created:** yes

**Tests Written:** no

**Test Passing:** no

**Description**: Make dome_mission the only `/intent` consumer, as F05
defines. Move dome_control's `behavior_manager_node` duties into `mission_node`.
dome_control then stops subscribing to `/intent`.

**Not approved for code.** The work is step TF23.4 of dome2's F23 (package
boundaries), which spans repos; this file and TF08 hold the detail.

**Amended 2026-12-17** to match the decisions in dome2's F23 (D1 to D7). What
changed is listed under *Amendments* below.

## Why

Two nodes split `/intent` by name today (dome_control F19), each with its own
parser. dome_control's `stop` is a motor halt that doesn't cancel dome_mission's
goals. It also can't interrupt motion inside `behavior_manager`, because motion
blocks that node's only executor thread. One consumer fixes both by
construction.

## What moves in

| Intent | Today (dome_control) | After (dome_mission) |
|---|---|---|
| `stop` | `RobotController.stop_robot()` (zero `/cmd_vel`) | cancel every Nav2 and explorer goal, whoever sent it |
| `turn_left` / `turn_right` | blocking 90° turn via `RobotController` | Nav2 `Spin` ±90°; refused, aloud, when Nav2 is not running |
| `get_status` | speeds from `RobotController` | battery level and what the robot is doing, as an `/announcement` |
| `describe_scene` | `/describe_scene` service → `/announcement` | same, moved as is; since F10, answers from `/semantic/discovered` |
| `list_objects` | caches `/oak/detections` | same: what the camera sees now, not what is on the map (user, 2026-12-17); since F10, the discovered objects in view, from `/semantic/discovered` |
| `get_help` | fixed announcement | same |

**Not moved:** `drive_square` (nothing sends it; `dm pattern` in dome2 covers it)
and `count_objects` (a stub).

## Key decisions

- **`/intent` is a typed message**, in a new `dome_mission_msgs` package, in
  place of JSON text (D4). dome_voice and dome_pad publish it in the same step,
  and both JSON parsers go: dome_control's `IntentParser` and the JSON half of
  dome_mission's `intent_parser.py`.
- **No `/cmd_vel` from dome_mission.** All motion goes through actions, so
  `stop` is one "cancel the goals" path.
- **A stop cancels every Nav2 and explorer goal, whoever sent it** (D3):
  dome_mission's own, and those from rviz2, the map page and `dm explore-start`.
  A `/stop` from the page does the same. The `/stop` half is dome2's TF23.6.
- **A spoken "stop" does not latch the master stop** (D2). It cancels goals only.
- **The robot's pose comes from TF**, as in dome_nav and dome_viz, not from
  `/amcl_pose`. This should also fix I02.
- **One thread, and no callback waits** (user, 2026-12-17). `mission_node` stays
  on the single-threaded `rclpy.spin` it has today: a handler sends its goal,
  leaves the result to a callback, and returns, so `stop` is always heard. No
  worker thread and no multi-threaded executor. A turn is one `Spin` goal, and
  with `drive_square` dropped nothing here is a long sequence. The patrol (F04)
  decides for itself in TF04.
- **The one blocking wait goes.** `mission_node.py:179` waits up to 1 s for the
  Nav2 server inside a callback; it becomes `server_is_ready()`, as the explore
  path already does.
- **Nav2 must be up for motion intents.** With Nav2 down, "left" and "right"
  are refused and the robot says so (D6). There is no fallback: dome_control's
  CLI goes with the package.
- **Announcements are `dome_voice_msgs/Announcement`**, used directly, with its
  priority constants. dome_control's wrapper is gone (dome2's TF23.1).

## Out of scope

- dome_control's side. The whole package is archived in dome2's TF23.8, after
  this feature.
- Starting `mission_node` from dome2's launch files: dome2's TF23.5.
- Patrol (F04) and explore-with-extent (F06).
- `spin_survey`: deleted with dome_control (dome2's F23), not re-expressed.

## Dependencies

- F05 (the definition).
- dome2's F23, which this is a step of, and its `dome_common` (TF23.3, done).
- **Nav2's behavior server runs in the `explore` and `navigate` stacks**
  (checked 2026-12-17, by reading; see *The behavior server* below).

## The behavior server

Checked on 2026-12-17 for dome2's TF23.0. Read from the files, not run that day.

- **Both stacks start the same unit.** `dome2/launch/explore.launch.py` and
  `navigate.launch.py` include dome_nav's `robot.launch.py` with the `nav2` unit.
- **That unit runs upstream `nav2_bringup`'s `navigation_launch.py`, whole**
  (`dome_nav/dome_nav/launch_units.py`). The Kilted copy on the Pi lists
  `behavior_server` among its lifecycle nodes and loads it into the container.
- **`spin`, `backup` and `drive_on_heading` are enabled** in
  `nav2_params_explore_real.yaml` and `nav2_params_explore_sim.yaml`, the two
  files the unit uses.
- **A robot log agrees:** the launch log of 2026-12-13 07:20 has
  `Loaded node '/behavior_server' in container '/nav2_container'`.

*Not checked:* that a `Spin` goal turns the robot. TF08.3's live run does that.

## Amendments (2026-12-17)

From dome2's F23, whose decisions the user answered that day.

- `drive_square` and `count_objects` are not moved in.
- "Stop" cancels every Nav2 and explorer goal, not only dome_mission's own (D3),
  and does not latch the master stop (D2).
- `/intent` becomes a typed message in `dome_mission_msgs` (D4).
- The pose comes from TF.
- "Left" and "right" with Nav2 down are refused aloud (D6); the CLI fallback is gone.
- `get_status` says battery level and what the robot is doing (D7), not speeds.
- The announcement contract is settled: `dome_voice_msgs/Announcement`.
- dome_control is archived, not trimmed.
- The threading model is settled: one thread, no waits in callbacks.
- `list_objects` answers from `/oak/detections`, not `/semantic/targets`.
  Replaced by F10: it answers from `/semantic/discovered`.

## How to Demo

**Setup**: sim stack with Nav2 (behavior server included), dome_semantic, and
`mission_node`. dome_control is **not** running. The robot demo is dome2's
TF23.11.

**Steps**:
1. `turn_left` intent, then `stop` mid-turn.
2. `exploration_start`, then `stop` while exploring.
3. Send a goal from rviz2, then `stop`.
4. `describe_scene`.
5. Stop Nav2, then `turn_left`.

**Expected output**:

- The turn and the exploration both halt on `stop`, and `/mission/state`
  returns to `IDLE`.
- The rviz2 goal is cancelled too.
- `describe_scene` produces an `/announcement`.
- With Nav2 down, the turn is refused with a spoken reason.
- `ros2 topic info /intent` shows one subscriber.

## Process Gate

After creating this feature file and the corresponding task file, **stop and present the plan to the user**. Do not write any code or content until the user gives explicit approval to proceed.
