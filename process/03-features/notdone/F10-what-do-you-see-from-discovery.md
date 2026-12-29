# F10 — Answer "what do you see" from label-free discovery

**Status: DRAFT, not approved.**

**Priority**: not set (the user's call)

**Date Created:** 2026-12-29

**Done:** no

**Tasks File Created:** yes

**Tests Written:** no

**Test Passing:** no

**Description**: The spoken answer to "what do you see" must come from the
objects label-free discovery holds, in place of the fixed-class can/cup
detector.

Asked for by the user on 2026-12-29 (decision D8: b).

## Terms

- **Can/cup detector:** `dome_vision`'s fixed-class detector on the OAK-D
  Lite. Deprecated (user, 2026-12-28).
- **Label-free discovery:** dome_semantic F39. It finds objects from depth
  images, with no list of classes.
- **Catalogue:** the objects discovery holds, each with a map position.
- **Promoted object:** one seen from at least two viewpoints and not ruled out
  since (status `STATUS_PROMOTED`).
- **In view:** near the robot and in front of its camera now.

## Today

Two intents answer the question, and both depend on the detector.

| Intent | Code | Source | With the detector off |
|---|---|---|---|
| `describe_scene` | `query_handlers.py:70-86` | `/describe_scene` (`std_srvs/Trigger`), served by `dome_semantic/semantic_map_node.py:232` from detector targets | "I don't see any objects right now.", or "I can't describe the scene right now." if that node is not running |
| `list_objects` | `query_handlers.py:44-46, 64-65` | `/oak/detections` (`vision_msgs/Detection2DArray`) | "I see no objects." |

- The spoken "what do you see" reaches `describe_scene`
  (`dome_voice/test/test_llm_turn.py:122`). The keyword "objects" gives
  `list_objects` (`dome_voice/intent_mapper.py:15`).
- dome_voice describes both to its language model as what the camera sees
  "right now" (`dome_voice/llm_turn.py:58-59`).
- The first two answers are wrong rather than unavailable: they say there is
  nothing there.

## What discovery publishes

From `dome_semantic/discovery_node.py` and `discovery_messages.py`:

- `/semantic/discovered` (`dome_semantic_msgs/DiscoveredObjectArray`), in
  `map`, depth 1, volatile. `/semantic/discovered/markers` for RViz.
- **It publishes no image and no list of objects in view.** The in-view topic
  is dome_viz F23, a draft that is not built.
- **It publishes no liveness signal.** It publishes after placing what it has
  seen, on a new `/map`, and when a name arrives.

Each `DiscoveredObject` has `schema_version` (1), `status` (candidate,
promoted, dropped, wall, unknown), `object_id`, `center`, `size_m`,
`height_m`, `sighting_count`, `viewpoint_count`, `hit_frames`, `miss_frames`,
`first_seen`, `last_seen`, `name` and `description`.

- `name` is empty until a hosted model has named the object. Naming is off
  unless discovery has `model_server_url`; `dm discover` turns it on by
  default.

## Behaviour

- Both intents answer from the latest `/semantic/discovered`, promoted objects
  only.
- Names are counted: "I see two bottles, a shoe and one thing I have not named
  yet."
- **Discovery not running** (no publisher): "I'm not looking for objects right
  now." A list kept from an earlier run is not used.
- **Running, nothing to report:** "I don't see any objects."
- No service call and no waiting; `mission_node` keeps its one thread.
- dome_mission no longer calls `/describe_scene` or reads `/oak/detections`.
  dome_semantic's service is left as it is.

Discovery runs only in `dm discover`. In `dm slam`, `dm explore` and `dm nav2`
the answer is that the robot is not looking.

## Decisions for the user

**D1. Which objects the answer lists.**

- **a. Those in view (recommended).** Promoted objects within 2.0 m (the
  proposer's `max_range_m`) and inside the camera's horizontal field of view,
  about 70 degrees, worked out from the robot's pose in TF. It matches the
  question and the user's decision of 2026-12-17 (F08) that `list_objects`
  means what the camera sees now. It cannot tell that one object hides
  another, and it names an object that was taken away until discovery drops
  it.
- b. Every promoted object in the catalogue. Simplest, but it answers "what
  have you found", not "what do you see".
- c. Those with a recent `last_seen`. `last_seen` moves only when discovery
  places a batch, up to 10 s or more late.
- d. Wait for dome_viz F23's in-view topic, which also says when an object is
  hidden. Most accurate; it needs work in dome_semantic first.

**D2. Whether the two intents differ.**

- **a. Same answer (recommended).** Both are described as what the camera sees
  now.
- b. `describe_scene` lists the whole catalogue, `list_objects` what is in
  view.

**D3. Objects with no name.**

- **a. Count them (recommended):** "and two things I have not named yet". With
  naming off the answer is still true.
- b. Leave them out.

## Limits

- The catalogue is sent only when discovery publishes. A `mission_node` started
  after the last publish has no objects until the next one. If that matters in
  use, **dome_semantic** would have to latch the topic (transient local).

## Not included

- Driving to a discovered object, or `go to <label>` from the catalogue.
- Removing `/describe_scene` from dome_semantic.

## How to Demo

**Setup**: on the robot, `dm discover`, with two or three objects on the floor.
Drive until discovery has promoted and named them (seen in the map view or
RViz).

**Steps**:
1. Face the objects from about 1.5 m and say "hey jarvis, what do you see".
2. Say "hey jarvis, list objects".
3. Turn the robot away from them and ask again.
4. Stop discovery and ask again.

**Expected output**: steps 1 and 2 name the objects in front of the robot.
Step 3 does not name them. Step 4 says the robot is not looking for objects.

## Process Gate

After creating this feature file and the corresponding task file, **stop and present the plan to the user**. Do not write any code or content until the user gives explicit approval to proceed.
