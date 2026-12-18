---
version: "3.0"
generated: "2026-12-17"
covers:
  - dome_mission/mission_node.py
---

# The mission node

## What it does

`mission_node` is the only subscriber to `/intent`. It turns each request into
either a spoken answer or a change in what the robot is doing, and it is the
only part of the package that sends goals.

It holds no rules of its own. Which request is allowed when is `MissionFsm`'s
business; which chair is meant is `SemanticTargetStore`'s; what to say is
`query_replies`'. The node is the seam where those plain functions meet ROS:
messages in, action goals out.

## What it talks to

| Direction | Name | Type | For |
|---|---|---|---|
| in | `/intent` | `dome_mission_msgs/Intent` | every request |
| in | `/semantic/targets` | `SemanticTargetArray` | the targets a drive can go to |
| in | TF, `map` to `base_footprint` | | where the robot is |
| out | `explore_area` | `ExploreArea` action | exploring (dome_nav) |
| out | `navigate_to_pose` | `NavigateToPose` action | driving to a target (Nav2) |
| out | `spin` | `Spin` action | turning (Nav2) |
| out | four `.../_action/cancel_goal` services | `CancelGoal` | the stop |
| out | `/announcement` | `Announcement` | anything said aloud |
| out | `/mission/state` | `String` | the state's name, for watchers |

The subscriptions and the service call behind the spoken answers belong to
`QueryHandlers`, which the node builds and owns.

## Sorting a request

```python
# In:  msg   one Intent: .name is one of the message's constants, .source says
#            who asked, .label and .map_name are the slots
# Out: nothing; the request is answered, carried out, or logged and dropped
answer = self.queries.handlers.get(msg.name)
if answer is not None:
    self.get_logger().info(f"intent {msg.name} from {msg.source}")
    answer()
    return
intent = MISSION_INTENTS.get(msg.name)
if intent is None:
    self.get_logger().warning(f"Unknown intent {msg.name!r} from {msg.source}")
    return
commands = self.fsm.on_intent(intent, label=msg.label, map_name=msg.map_name)
...
self.publish_mission_state()
for command in commands:
    self.execute(command)
```

Questions are tried first and never reach the state machine, so asking for the
status in the middle of a drive disturbs nothing. A name in neither table is
logged and dropped: the message type lets any string through, and an unknown one
is the sender's mistake, not something to guess at.

Both slots are handed to the state machine whatever the intent. It reads the one
the intent uses and ignores the other.

## One thread, and nothing waits

The node runs under a plain `rclpy.spin`: one thread, one callback at a time.
That makes the code easy to reason about, since no two handlers ever run
together, and it imposes one discipline: **no handler may wait for anything**.
A handler that blocked for a reply would hold the only thread, and a "stop"
arriving meanwhile would sit in the queue.

So every piece of work has the same shape:

```mermaid
sequenceDiagram
    participant I as /intent
    participant N as mission_node
    participant F as MissionFsm
    participant S as action server
    I->>N: Intent
    N->>F: on_intent
    F-->>N: commands
    N->>S: send goal (returns at once)
    Note over N: free to hear the next intent
    S-->>N: accepted, later the result
    N->>F: on_done(outcome)
    N->>N: publish /mission/state
```

The same rule decides how a missing server is handled. Each start checks
`server_is_ready()`, which answers from what the node already knows, in place of
waiting for the server to appear. A missing server is an immediate failure.

## Goals that may be given up

A goal is sent, accepted and finished in three separate messages, and a stop may
come between any two. Each action client is wrapped in a `SingleGoal` from
`dome_common`, which holds at most one wanted goal and makes two promises the
node relies on. I have read its interface but not re-checked its internals here:

- A goal given up before the server accepted it is cancelled when the
  acceptance arrives.
- Once a goal is given up, neither its rejection nor its result is reported.

The second promise is why the node's result handlers need no "is this still the
current goal?" test. A result that arrives is, by construction, the result of
the goal still wanted.

Starting work is then three near-identical functions. The turn is the shortest:

```python
# In:  turn_rad   how far to turn in place, in radians; positive is to the left
# Out: nothing; a Spin goal is on its way, or the turn has been refused aloud
if not self.spin_client.server_is_ready():
    self.get_logger().warning("Spin server unavailable; turn refused")
    self.announce(TURN_REFUSED_TEXT)
    self.finish(Outcome.TURN_FAILED)
    return
goal = Spin.Goal()
goal.target_yaw = turn_rad
goal.time_allowance.sec = TURN_TIME_ALLOWANCE_S
self.turn_goal.send(
    goal,
    functools.partial(self.on_rejected, Outcome.TURN_FAILED),
    functools.partial(self.on_nav2_result, Outcome.TURNED, Outcome.TURN_FAILED),
)
```

Each start names its two endings as outcomes, bound into shared handlers with
`functools.partial`. `on_nav2_result` reports the good outcome only for
`STATUS_SUCCEEDED`; aborted and cancelled are both the bad one. A turn is given
15 seconds (`TURN_TIME_ALLOWANCE_S`), after which Nav2 gives it up.

**Only the turn speaks when it cannot start.** A drive or an exploration with no
server logs an error and fails back to `IDLE` in silence.

`finish` is the single way work ends. It tells the state machine the outcome and
publishes the state, so `/mission/state` cannot be left saying `EXPLORING` after
the exploration is over.

## The stop

The state machine answers `STOP` with one command, `CANCEL_EVERY_GOAL`:

```python
def cancel_every_goal(self):
    """Give up this node's goals, then cancel every goal on each action server."""
    for goal in (self.explore_goal, self.drive_goal, self.turn_goal):
        goal.cancel()
    for canceller in self.cancellers:
        if canceller.service_is_ready():
            canceller.call_async(CancelGoal.Request())
```

It works in two steps because there are two kinds of goal.

**The node's own goals** are given up through their `SingleGoal`. That cancels
them and also silences their results, which matters: the state is already `IDLE`
and a late "stopped" should change nothing.

**Everyone else's goals** are out of the node's reach as handles, but every ROS
action server offers a cancel service, and a request left empty (a zero goal ID
and a zero time) asks it to cancel all of its goals. That is how the action
interface defines an empty request; I have not tested it against each server.
The node keeps a client for that service on four actions:

```python
# A stop cancels every goal on these, the explorer first so that it sends no new one.
STOPPED_ACTIONS = ("explore_area", "navigate_to_pose", "navigate_through_poses", "spin")
```

The order is deliberate. The explorer sends Nav2 a new goal whenever one ends,
so cancelling Nav2 first would only prompt the next goal.

The request is sent **once** and its answer is not read. A server that is not
running is skipped. The stop cancels goals and does nothing else: it publishes no
zero velocity and does not hold the robot stopped afterwards.

## Where the robot is

A drive goes to the nearest matching target, which needs the robot's position:

```python
def robot_xy(self) -> tuple[float, float] | None:
    """Where the robot is on the map, or None while TF has no answer."""
    try:
        pose = self.tf_buffer.lookup_transform(
            "map", "base_footprint", rclpy.time.Time()
        )
    except TransformException as error:
        self.get_logger().warning(f"No pose on the map yet: {error}")
        return None
    return (pose.transform.translation.x, pose.transform.translation.y)
```

TF is used because it answers whichever node is localizing the robot, a mapper
or a localizer on a saved map. A topic published by one of them would be silent
under the other. `rclpy.time.Time()` asks for the latest transform, and the
lookup is made when the drive is asked for, so the position is as fresh as TF
is.

With no transform yet, the function returns `None` and the resolver takes the
first match. The warning in the log is the only sign that "nearest" was not
applied.

## The targets

Each `/semantic/targets` message replaces the store's contents. On the way in,
the node drops any target whose `schema_version` is not 1, and logs how many it
dropped. A target written to a different schema may mean something else by its
fields, and driving to a misread pose is worse than not knowing the target.

## The state, for late listeners

`/mission/state` carries the state's name as a string, published with
*transient-local* durability and a depth of 1: the last value is kept and
handed to any subscriber that joins later. A page opened in the middle of a run
shows the current state at once, without waiting for the next change. The node
also publishes once at start-up, so there is always a value to hand over.

## Observations

- **The stop is sent once and unconfirmed.** If the explorer sends Nav2 a goal
  in the instant between the two cancels, that goal survives. Reading the
  cancel answers, or repeating the request for a second, would close the gap.
- **A drive or exploration that cannot start says nothing aloud**, unlike a
  turn. The person who asked hears silence. One refusal sentence per kind of
  work would make the three consistent.
- **An unknown exploration outcome is read as `STOPPED`.** The lookup's default
  hides a disagreement with dome_nav about the result codes; it should at least
  be logged.
- **`execute` builds its table of six lambdas on every call.** A method per
  command type, looked up by name, would say the same with less.
- **The node is at the size where it should split.** The goal-sending code
  (start, reject, result for three actions) is a unit that could move out, as
  the questions already have.
- **A wrong-schema target is dropped one by one.** If the whole array is on a
  newer schema, the store empties and every drive fails with "no target"; a
  single clear error would explain it better.
