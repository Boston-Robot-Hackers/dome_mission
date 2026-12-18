#!/usr/bin/env python3
# mission_fsm.py — pure ROS-free mission-sequencing FSM
# Author: Pito Salas and Claude Code
# Version: 2
# Created: 2026-11-22
# Updated: 2026-12-17
# Open Source Under MIT license

"""Pure, ROS-free mission-sequencing FSM (F03 / TF03 T03).

Maps intent events and behavior-completion outcomes to state transitions and
emitted primitive commands. The ROS layer (mission_node) executes those commands
against the dome_nav ExploreArea action and Nav2's NavigateToPose and Spin; this
module knows nothing about ROS, actions, or label->pose resolution.

Behaviors:
  - explore:        IDLE -> EXPLORING -> IDLE (done on no-frontiers / stop)
  - locate targets: IDLE -> LOCATING -> IDLE (explore while semantic ingest
                    runs; F33 Phase C — ingest is always-on and external, so
                    LOCATING drives the same explore primitive, differing only
                    in mission intent/telemetry)
  - go to target:   IDLE -> GOING_TO_TARGET -> IDLE (drive to a resolved target)
  - turn:           IDLE -> TURNING -> IDLE (a quarter turn, in place)

STOP differs from the other aborts: it applies in every state, IDLE included,
and tells the ROS layer to cancel every goal, since another node may have sent
the one that is running.

Boundary decision (F03 open q, settled 2026-07-31): per-goal stop/abort
authority (goal timeouts, STUCK_T_S, blacklist exhaustion, per-goal
reselection) stays DOWN in dome_nav's explorer watchdog and never surfaces as
an FSM event. The FSM owns only mission-level authority: start/stop/preempt
intents and the single terminal ExploreArea outcome (EXPLORED_DONE / STOPPED /
NO_TARGETS_BLOCKED).
"""

import math
from dataclasses import dataclass, field
from enum import Enum, auto


class State(Enum):
    IDLE = auto()
    EXPLORING = auto()
    LOCATING = auto()
    GOING_TO_TARGET = auto()
    TURNING = auto()


class Intent(Enum):
    EXPLORE_START = auto()
    EXPLORE_STOP = auto()
    LOCATE_START = auto()
    GO_TO_TARGET = auto()
    CANCEL = auto()
    STOP = auto()
    TURN_LEFT = auto()
    TURN_RIGHT = auto()


class Outcome(Enum):
    """Terminal behavior results. Explore outcomes mirror the ExploreArea action
    result; drive and turn outcomes summarize a Nav2 action's result."""

    EXPLORED_DONE = auto()
    STOPPED = auto()
    NO_TARGETS_BLOCKED = auto()
    ARRIVED = auto()
    DRIVE_FAILED = auto()
    TURNED = auto()
    TURN_FAILED = auto()


class CommandType(Enum):
    START_EXPLORE = auto()
    CANCEL_EXPLORE = auto()
    DRIVE_TO_TARGET = auto()
    CANCEL_DRIVE = auto()
    TURN = auto()
    CANCEL_EVERY_GOAL = auto()


@dataclass(frozen=True)
class Command:
    """A primitive for the ROS layer to execute. label/map_name/turn_rad carry
    the payload the executor needs; label->pose resolution happens downstream.
    turn_rad is positive to the left."""

    type: CommandType
    map_name: str = ""
    label: str = ""
    turn_rad: float = 0.0


EXPLORE_STATES = (State.EXPLORING, State.LOCATING)
EXPLORE_OUTCOMES = (Outcome.EXPLORED_DONE, Outcome.STOPPED, Outcome.NO_TARGETS_BLOCKED)
DRIVE_OUTCOMES = (Outcome.ARRIVED, Outcome.DRIVE_FAILED)
TURN_OUTCOMES = (Outcome.TURNED, Outcome.TURN_FAILED)
# Which outcomes end which state.
ENDED_BY = {
    State.EXPLORING: EXPLORE_OUTCOMES,
    State.LOCATING: EXPLORE_OUTCOMES,
    State.GOING_TO_TARGET: DRIVE_OUTCOMES,
    State.TURNING: TURN_OUTCOMES,
}
EXPLORE_STATE = {
    Intent.EXPLORE_START: State.EXPLORING,
    Intent.LOCATE_START: State.LOCATING,
}
QUARTER_TURN_RAD = math.pi / 2.0
TURN_RAD = {Intent.TURN_LEFT: QUARTER_TURN_RAD, Intent.TURN_RIGHT: -QUARTER_TURN_RAD}


@dataclass
class MissionFsm:
    """Deterministic mission FSM. on_intent/on_done return the commands to emit
    and mutate state; both ignore events that don't apply to the current state
    (return [], state unchanged) so a stray event never wedges the FSM."""

    state: State = field(default=State.IDLE)

    def on_intent(
        self, intent: Intent, *, label: str = "", map_name: str = ""
    ) -> list[Command]:
        if intent is Intent.STOP:
            self.state = State.IDLE
            return [Command(CommandType.CANCEL_EVERY_GOAL)]
        if intent in (Intent.EXPLORE_STOP, Intent.CANCEL):
            return self.abort(intent)
        if self.state is not State.IDLE:
            return []
        if intent in TURN_RAD:
            self.state = State.TURNING
            return [Command(CommandType.TURN, turn_rad=TURN_RAD[intent])]
        if intent is Intent.GO_TO_TARGET:
            self.state = State.GOING_TO_TARGET
            return [Command(CommandType.DRIVE_TO_TARGET, label=label)]
        self.state = EXPLORE_STATE[intent]
        return [Command(CommandType.START_EXPLORE, map_name=map_name)]

    def abort(self, intent: Intent) -> list[Command]:
        if self.state in EXPLORE_STATES:
            self.state = State.IDLE
            return [Command(CommandType.CANCEL_EXPLORE)]
        if intent is Intent.CANCEL and self.state is State.GOING_TO_TARGET:
            self.state = State.IDLE
            return [Command(CommandType.CANCEL_DRIVE)]
        return []

    def on_done(self, outcome: Outcome) -> list[Command]:
        """A running behavior reported a terminal outcome; return to IDLE. No
        follow-up command — the executor already saw the action result."""
        if outcome in ENDED_BY.get(self.state, ()):
            self.state = State.IDLE
        return []
