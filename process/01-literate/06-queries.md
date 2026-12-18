---
version: "1.1"
generated: "2026-12-17"
covers:
  - dome_mission/query_replies.py
  - dome_mission/query_handlers.py
---

# The spoken answers

## What they are

Four intents move nothing. Each asks a question, and the robot answers with one
sentence:

| Intent | The answer comes from |
|---|---|
| `describe_scene` | the `/describe_scene` service |
| `list_objects` | the latest `/oak/detections` |
| `get_status` | the latest `/telemetry/battery`, and the mission state |
| `get_help` | a fixed sentence |

Two modules share the work. `query_replies.py` is ROS-free and holds the
*wording*. `query_handlers.py` holds the *plumbing*: two subscriptions, one
service client, and a table from intent name to function.

## Deciding apart from wording

A test should be able to check what the robot decided to say without reading an
English sentence, so that rewording a reply breaks nothing. Each answer is
therefore two functions: one returns the decision, one turns it into words.

For `list_objects` the decision is a list of labels:

```python
# In:  detections   the items of a vision_msgs/Detection2DArray; each has
#                   .results, the candidate labels with their scores
# Out: the best-scoring label of each detection, each label once, in the order
#      first seen; [] when nothing is detected
labels = []
for detection in detections:
    if not detection.results:
        continue
    best = max(detection.results, key=lambda result: result.hypothesis.score)
    if best.hypothesis.class_id not in labels:
        labels.append(best.hypothesis.class_id)
return labels
```

The function reads attributes and imports no message type, so a test can hand it
any objects of the same shape. Three cans in view are one "can": the answer says
what kinds of thing are there, not how many.

`objects_text` and `status_text` then make the sentences. `status_text` takes
the battery level as a number or `None`, and `None` has its own wording, so that
"no reading yet" is never spoken as zero percent.

## What "now" means

**`list_objects` reports what the camera sees, not what the robot knows.** It
reads the most recent detection message, whatever its age, and ignores the
semantic map. Asked in an empty corridor, the robot says it sees nothing even if
it mapped a dozen objects a minute ago.

**`get_status` reports what this node started.** The activity is the mission
state, worded through a table:

```python
ACTIVITY = {
    State.IDLE: "idle",
    State.EXPLORING: "exploring",
    State.GOING_TO_TARGET: "driving to a target",
    State.TURNING: "turning",
}
```

An exploration begun by another program does not pass through the state
machine, so the robot calls itself idle while it explores. The table is indexed
directly: a new state with no entry is a `KeyError`, not a silent "unknown".

## The one answer that takes time

Three answers are ready at once from values the handlers already hold.
`describe_scene` has to ask another node, and the owning node must not wait:

```python
def describe_scene(self):
    if not self.describe_scene_client.service_is_ready():
        self.node.get_logger().warning("/describe_scene is not running")
        self.node.announce(SCENE_UNAVAILABLE_TEXT)
        return
    answer = self.describe_scene_client.call_async(Trigger.Request())
    answer.add_done_callback(self.on_scene_described)
```

The call returns immediately and the reply is spoken from `on_scene_described`
when it comes. Both ways of failing, no service and a service that answers
`success = False`, end in the same spoken sentence and a logged reason. A
question asked aloud always gets something said back.

## How the node uses it

`QueryHandlers` is built with the node and creates its subscriptions on it. It
exposes one thing, `handlers`, a dictionary from intent name to a function of no
arguments. The node looks an incoming name up there first; a hit is called and
the intent goes no further. Every answer leaves through the node's `announce`,
so questions and the node's own refusals are published the same way.

## Observations

- **A stale detection is spoken as current.** If the camera has stopped, the
  last message is still "what I see". Keeping its stamp and refusing to answer
  from one older than a few seconds would be more honest.
- **The same holds for the battery level**, which is reported however old it is.
- **Labels are the detector's raw class names.** A display name per class would
  read better aloud.
- **`describe_scene` can be asked twice before the first reply.** Both calls go
  out and both replies are spoken. Ignoring a second request while one is
  pending would avoid the echo.
- **`get_status` could ask the explorer** whether it is running, so that work
  started elsewhere is reported.
