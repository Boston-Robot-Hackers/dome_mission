---
version: "3.1"
generated: "2026-12-17"
covers: []
---

# dome_mission: theory of operation

## What this package is for

People ask the DOME robot for things: by voice, through a language model, or
with a key on the gamepad. Every such request arrives as one message on one
topic, `/intent`. **dome_mission is the single place that acts on it.**

A request is one of two kinds:

- **A question**: what do you see, what is your status, what can I say. The
  robot answers aloud and nothing else changes.
- **A piece of work**: explore, drive to a named object, turn a quarter turn,
  stop. The robot can do one piece of work at a time, so something has to
  remember what is under way and decide what a new request means in that light.

That memory is a small state machine. The rest of the package exists to feed
it requests and to carry out what it decides.

## One handler, on purpose

Only `mission_node` subscribes to `/intent`. With two handlers, each would
see half of the picture: one could start a drive that the other's "stop" knows
nothing about. With one, **a stop is a single path that ends everything**.

The message is typed (`dome_mission_msgs/Intent`): a `name` drawn from the
message's own constants, a `source`, and two slots, `label` and `map_name`.
A sender cannot invent a field, and the handler does not parse text.

## The pieces

```mermaid
flowchart LR
    senders["voice, LLM, gamepad"] -->|/intent| node[mission_node]
    node --> queries[QueryHandlers]
    queries -->|wording| replies[query_replies]
    node --> fsm[MissionFsm]
    fsm -->|commands| node
    node --> store[SemanticTargetStore]
    node -->|ExploreArea| explorer[dome_nav explorer]
    node -->|NavigateToPose, Spin| nav2[Nav2]
    node -->|/announcement| speech[dome_voice]
    node -->|/mission/state| watchers[anyone watching]
```

| Module | Role | ROS? |
|---|---|---|
| `mission_fsm.py` | What state the mission is in, and what each request or result does to it | no |
| `label_resolver.py` | Which of the known targets "the chair" means | no |
| `query_replies.py` | What the robot says in answer to a question | no |
| `query_handlers.py` | The subscriptions and the service call behind those answers | yes |
| `mission_node.py` | The node: receives intents, runs the state machine, sends the goals | yes |

**The decisions are in the three ROS-free modules**, so they can be tested as
plain functions. The two ROS modules hold no rules of their own; they translate
between messages and those functions.

## How a request flows

1. An `Intent` arrives. If its name is a question, `QueryHandlers` answers it
   and the flow ends.
2. Otherwise the node maps the name to a mission intent and hands it to
   `MissionFsm`, which changes state and returns a list of **commands**.
3. The node carries out each command by sending or cancelling an action goal.
4. When the action server reports a result, the node tells the state machine,
   which returns to `IDLE`.
5. After every change, the node publishes the state on `/mission/state`.

## Three rules the design rests on

- **Nothing in the node waits.** A handler sends a goal and returns; the result
  comes to a callback. The node runs on one thread, so a handler that waited
  would make the robot deaf to "stop" for as long as it waited.
- **A stop cancels every goal, whoever sent it.** Other programs also send
  goals to the explorer and to Nav2. A stop that cancelled only this node's own
  goal would leave theirs running.
- **Motion needs its action server.** dome_mission never publishes a velocity.
  With Nav2 down, a turn is refused aloud and a drive fails back to `IDLE`.

## Reading guide

| Doc | Read it for |
|---|---|
| `01-mission_fsm.md` | The states, and why a stop is different from a cancel |
| `03-label_resolver.md` | How a label becomes one pose |
| `04-mission_node.md` | The node: goals, the stop, turns, the robot's pose |
| `06-queries.md` | The spoken answers |
| `X02-robot_launch.md` | The launch file |
