---
version: "3.1"
generated: "2026-12-17"
covers:
  - dome_mission/mission_fsm.py
---

# The mission state machine

## What it is

`MissionFsm` remembers the one piece of work the robot is doing and decides
what each new request means. It is a plain Python class: it imports nothing
from ROS, sends no messages and knows no action servers. It is given
**intents** and **outcomes**, and it returns **commands**.

That separation is the point. The rules of the mission ("you cannot start a
drive while exploring", "a stop always applies") can be read in one screen and
tested without a robot.

## States, and what ends them

```mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> EXPLORING: EXPLORE_START
    IDLE --> GOING_TO_TARGET: GO_TO_TARGET
    IDLE --> TURNING: TURN_LEFT / TURN_RIGHT
    EXPLORING --> IDLE: outcome, EXPLORE_STOP, CANCEL
    GOING_TO_TARGET --> IDLE: outcome, CANCEL
    TURNING --> IDLE: outcome
    note right of IDLE: STOP leads here from every state
```

Each working state is ended by its own kind of outcome, and no other:

```python
ENDED_BY = {
    State.EXPLORING: EXPLORE_OUTCOMES,
    State.GOING_TO_TARGET: DRIVE_OUTCOMES,
    State.TURNING: TURN_OUTCOMES,
}
```

So `on_done` is one lookup. An outcome that does not belong to the current
state is ignored: a late "arrived" cannot end an exploration that began after
it.

## Three ways to end work early

The intents that end work are not interchangeable, and the order of the checks
in `on_intent` encodes the difference:

```python
# In:  intent     the request, already mapped from its /intent name
#      label      GO_TO_TARGET only: which target to drive to
#      map_name   EXPLORE_START only: "" means the session's map
# Out: the commands for the node to carry out; [] when the request does not apply
if intent is Intent.STOP:
    self.state = State.IDLE
    return [Command(CommandType.CANCEL_EVERY_GOAL)]
if intent in (Intent.EXPLORE_STOP, Intent.CANCEL):
    return self.abort(intent)
if self.state is not State.IDLE:
    return []
```

- **`STOP` applies in every state, `IDLE` included.** The state machine knows
  only the work it started, but another program may have sent the goal that is
  moving the robot. So even from `IDLE` it emits `CANCEL_EVERY_GOAL` and leaves
  the reach of that command to the node.
- **`EXPLORE_STOP` ends an exploration and nothing else.** During a drive it
  does nothing.
- **`CANCEL` ends an exploration or a drive**, each with the one command that
  cancels that goal. During a turn it does nothing: a quarter turn is over
  before a cancel would matter, and `STOP` covers it.

Everything after those three checks *starts* work, and work starts only from
`IDLE`. A request to start something while busy returns no commands and
changes nothing. There is no queue and no preemption: the person asks again
when the robot is free, or stops it first.

## Commands, not actions

A `Command` names a primitive and carries what the node needs to perform it:

| Command | Payload | Meaning |
|---|---|---|
| `START_EXPLORE` | `map_name` | begin an exploration |
| `CANCEL_EXPLORE` | | give up this node's exploration |
| `DRIVE_TO_TARGET` | `label` | drive to the target with this label |
| `CANCEL_DRIVE` | | give up this node's drive |
| `TURN` | `turn_rad` | turn in place; positive is to the left |
| `CANCEL_EVERY_GOAL` | | cancel every goal, this node's or not |

The state machine does not turn a label into a pose, and it does not know that
a turn is done by Nav2. A left and a right turn are the same command with
opposite signs:

```python
QUARTER_TURN_RAD = math.pi / 2.0
TURN_RAD = {Intent.TURN_LEFT: QUARTER_TURN_RAD, Intent.TURN_RIGHT: -QUARTER_TURN_RAD}
```

## What stays out

**The state changes when the request is made, not when the work begins.** On
`GO_TO_TARGET` the state becomes `GOING_TO_TARGET` at once, before the node
knows whether the label exists or Nav2 is up. If the node cannot begin, it
reports a failed outcome and the state returns to `IDLE`. The state machine
therefore never needs a "starting" state, at the cost of a state that is
briefly ahead of the truth.

**Per-goal decisions stay in dome_nav.** Whether one exploration goal has taken
too long, or a frontier should be given up, is the explorer's business. The
state machine sees an exploration as one piece of work with one final outcome:
`EXPLORED_DONE`, `STOPPED` or `NO_TARGETS_BLOCKED`.

## Observations

- **A request made while busy vanishes silently.** The node logs the state but
  the person hears nothing. Returning a "busy" command would let the node say
  so aloud.
- **`on_done` always returns an empty list.** The return value promises
  follow-up commands that no outcome produces; returning nothing would be
  plainer until a sequence (a patrol, say) needs it.
