# TF10 Answer "what do you see" from label-free discovery, for F10

**Date Created:** 2026-12-29

## Status

| Step | Title | Status |
|---|---|---|
| TF10.0 | Settle D1 to D3 and the sentences with the user | not done |
| TF10.1 | Choose the objects to report | not done |
| TF10.2 | Word the answer | not done |
| TF10.3 | Both intents answer from `/semantic/discovered` | not done |
| TF10.4 | Spec | not done |
| TF10.5 | Tests | not done |
| TF10.6 | Demo on the robot | not done |

## TF10.0 — Settle D1 to D3 and the sentences with the user

**Description**: from a real recorded catalogue (a `dm discover` run folder),
write by hand the sentences the robot would say in each case of F10's
*Behaviour*, and change them until the user says they are settled. The user
answers D1 to D3.

With D1a, also check on the robot's TF that the camera faces forward, and read
its field of view from `/oak/camera_info`.

With D1d, add a step before TF10.1: build dome_viz F23 in **dome_semantic**.

**Test**: none; an agreement.

## TF10.1 — Choose the objects to report

**Description**: a pure function in `query_replies.py`: the object list and the
robot's pose in `map` give the promoted objects in view (D1a). Range and field
of view are named constants. A `schema_version` other than 1 is an error.

**Test** will check: an object ahead within 2.0 m is included; one behind, to
the side or farther is not; candidate, dropped, wall and unknown objects are
not.

## TF10.2 — Word the answer

**Description**: a pure function: the chosen objects give the sentence settled
in TF10.0, with names counted and unnamed objects as D3 says.

**Test** will check: none, one, several of one name, mixed names, and unnamed
objects each give the settled sentence.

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
