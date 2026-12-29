# TF10 Answer "what do you see" from label-free discovery, for F10

**Date Created:** 2026-12-29

## Status

| Step | Title | Status |
|---|---|---|
| TF10.0 | Settle D37 to D39 and the sentences with the user | done 2026-12-29 |
| TF10.1 | Choose the objects to report | done 2026-12-29 |
| TF10.2 | Word the answer | done 2026-12-29 |
| TF10.3 | Both intents answer from `/semantic/discovered` | done 2026-12-29 |
| TF10.4 | Spec | done 2026-12-29 |
| TF10.5 | Tests | done 2026-12-29 |
| TF10.6 | Demo on the robot | done (2026-12-29): asked during `dm discover` run `disc4`; the user reports it worked. The sentences heard were not recorded |

## TF10.0 — Settle D37 to D39 and the sentences with the user

**Description**: the user approved the draft with its recommended options
(2026-12-29, D17), and the sentences as F10's *Behaviour* words them. They were
not tried by hand on a recorded catalogue first.

**Camera, checked in files, not on the running robot:**

- It faces forward: `dome2/config/dome3.urdf` mounts it with no yaw off the
  robot's heading, pitched 4 degrees down.
- Its horizontal field of view is 69.9 degrees at the lens calibration
  (dome_vision I08).

**Test**: none; an agreement.

## TF10.1 — Choose the objects to report

**Description**: a pure function in `query_replies.py`: the object list and the
robot's pose in `map` give the promoted objects in view (D37). Range and field
of view are named constants. A `schema_version` other than 1 is an error: it
is logged, and the answer says the list cannot be read (the node does not
stop).

**Test** will check: an object ahead within 2.0 m is included; one behind, to
the side or farther is not; candidate, dropped, wall and unknown objects are
not.

## TF10.2 — Word the answer

**Description**: a pure function: the chosen objects give the sentence settled
in TF10.0, with names counted and unnamed objects as D39 says.

**Test** will check: the decision (names counted, unnamed counted) and the
plurals. The wording of a sentence is not asserted (style guide, *Tests*).

## TF10.3 — Both intents answer from `/semantic/discovered`

**Description**: in `query_handlers.py`, subscribe to `/semantic/discovered`
and keep the latest list. `describe_scene` and `list_objects` answer from it,
using `count_publishers` to see whether discovery is running and the TF buffer
for the pose. Remove the `/oak/detections` subscription, the `/describe_scene`
client, `object_labels`, `objects_text` and `SCENE_UNAVAILABLE_TEXT`.

With no pose from TF, say "I don't know where I am on the map."

**Test** will check: no publisher gives the not-looking sentence even with a
kept list; no pose gives its sentence; a list with a pose gives the answer of
TF10.1 and TF10.2.

## TF10.4 — Spec

**Description**: in `process/02-doc/spec.md`, the queries read
`/semantic/discovered`. Add that note to F08's `describe_scene` and
`list_objects` rows.

**Test**: none; a document.

## TF10.5 — Tests

**Description**: write the tests named in TF10.1 to TF10.3, once the behaviour
has settled. They replace any TF08.6 test of the two old sources.
`test/conftest.py` keeps ROS discovery off.

**Test**: `/usr/bin/python3 -m pytest test/` passes.

## TF10.6 — Demo on the robot

**Description**: rebuild, then F10's *How to Demo*. **The robot moves.**

**Test**: none; checked by the user.
