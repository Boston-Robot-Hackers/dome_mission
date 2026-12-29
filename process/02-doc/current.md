# dome_mission — Current

## Open

### Status when we left off (2026-12-17)

- **F10 is built** (2026-12-29, approved as D17): "what do you see" answers from
  label-free discovery's `/semantic/discovered`. Owed: rebuild, then the robot
  demo (TF10.6).
- **F08 is built, as dome2's TF23.4** (TF08.1 to TF08.5). `mission_node` handles
  every `/intent`, a typed `dome_mission_msgs/Intent`: a stop that cancels every
  goal, turns through Nav2's `Spin`, spoken answers, pose from TF.
- **`launch/robot.launch.py` starts `mission_node`** (dome2's TF23.5); dome2 includes
  it wherever it starts voice. `mission_explore.launch.py` is deleted.
- **Left in F08:** its tests (TF08.6) and the demo (TF08.7; on the robot it is
  dome2's TF23.11). A turn has not yet been made on the robot.
- **Tests no longer reach the live graph:** `test/conftest.py` turns ROS discovery
  off, after a test run sent a running explorer a goal on 2026-12-17.
- **Literate docs rewritten from the source** (2026-12-17). `LOCATE_START` and the
  `LOCATING` state are removed (user): nothing could ask for them.
  `tools/nav_intent_check.py` is deleted; it needed `/amcl_pose`.
- **I02 (pose from `/amcl_pose`) should be fixed** by the pose from TF; check it on
  the robot, then close.
- Also open, neither approved: **F07** (go-to approach pose), and the plan to merge
  all dome_* repos into one (`repo-consolidation.md`).

### Next

**Not in order.** The order across DOME packages is dome2's
`stack/backlog-rank.md`; `make -C ~/ros2_ws/src/dome2 backlog` prints it.

- **F08 (merge the brain)**: not approved for code. Amended 2026-12-17 to dome2's
  F23, of which it is step TF23.4: a typed `/intent`, a stop that cancels every
  goal, pose from TF. TF08.0's decisions are settled.
- **F04 (check-targets patrol)**: Low. No longer blocked except for the live
  demo (I02).
- **F06 (explore with extent and capture)**: Medium, draft. Needs dome_nav's
  extent fields.
- **F07 (go-to approach pose)**: Medium. Small, testable now, no other-repo
  dependency. F04 reuses its function.
- **F02 (typed intent status)** is parked in `deferred/`. Its task file names
  the pre-F03 `nav_manager_node`, so it needs re-scoping before it is picked up.

### Decisions pending

- **`spin_survey`**: retire it, or re-express it as `Nav2 Spin` goals.
  *Unverified* whether pause-and-capture fits.
- **Consolidate the dome_* repos into one?** Plan liked, not started. The
  procedure, trial run and caveats are in `process/02-doc/repo-consolidation.md`.
- **I03**: collapse `intent_parser.py`'s four-guard LBYL validation into one
  EAFP `try`/`except`? Two sub-questions are open: broad-except masking risk,
  and where the specific failure reason gets logged.

The two parked `mission_node` bugs (state not republished after `on_done`, a
late result clobbering a newer goal handle) are now TF08.2 and TF08.5.

### Needed from other repos

Not dome_mission features.

- **dome_control**: archived whole after F08, in dome2's TF23.8.
- **dome_nav**: extent fields on `ExploreArea.Goal` (F06). Also a map mode
  after mapping (localization vs lifelong SLAM), which resolves I02.
- **dome_semantic**: nothing new required. A hierarchical map with rooms waits
  until a behavior needs it.

### Blocked

- **Go-to-label live-verify**: the producer exists (`dome_semantic` publishes
  `/semantic/targets`). Still blocked on I02 (no live `/amcl_pose`) and on
  `dome_nav` I13 (Nav2 params not migrated to Kilted).
- **dome2 F05 (launch-file cleanup)**: `launch/mission_explore.launch.py`
  includes `dome_nav`, which the two-level launch convention forbids. Split it
  or move it to dome2 once `dome_nav` I13 lands. See
  `dome2/process/03-features/notdone/F05-launch-file-cleanup.md`.

### Open issues

- **I01**: the explore-manager crash fix landed in `dome_nav` `894c799` but
  isn't live-verified. Close it once it is.
- **I02**: the explore/sim stack has no `amcl`, so `/amcl_pose` has no
  publisher. Needs a localization-mode handoff after explore.
- **I03**: see **Decisions pending**.

### Non-blocking noise

- slam_toolbox's legacy `.pgm`/`.yaml` map export intermittently fails
  (`dome_nav/slam_manager_node.py:161-176`, `result=255` `WARNING`). The pose
  graph save is unaffected. It's dome_nav's to fix if anyone needs the legacy
  file.
