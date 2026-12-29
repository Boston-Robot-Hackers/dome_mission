#!/usr/bin/env python3
# query_replies.py — pure: what the robot says in answer to a question
# Author: Pito Salas and Claude Code
# Version: 3
# Created: 2026-12-17
# Updated: 2026-12-29
# Open Source Under MIT license

"""What the robot says when it is asked something, or asked for a turn it cannot make.

No rclpy: message types only. Each answer is decided by one function and worded
by another, so a test can check the decision without reading the sentence:

- `seen_answer` decides the answer to "what do you see" (`describe_scene` and
  `list_objects`) from the catalogue of label-free discovery (dome_semantic F39)
  and the robot's pose in `map`. An object is *in view* when it is promoted
  (discovery has seen it from two viewpoints and not ruled it out), within
  `VIEW_RANGE_M` of the robot, and inside the camera's horizontal field of view
  `VIEW_FOV_DEG`, centred on the robot's heading. Hidden objects are not detected.
- `seen_text` and `status_text` word the answers.
"""

import math
from collections import Counter
from dataclasses import dataclass
from enum import Enum, auto

from dome_semantic_msgs.msg import DiscoveredObject

from dome_mission.mission_fsm import State

DISCOVERED_SCHEMA_VERSION = 1
VIEW_RANGE_M = 2.0  # discovery's proposer sees no farther (max_range_m)
VIEW_FOV_DEG = 70.0  # OAK-D Lite, full width; half on each side of the heading

HELP_TEXT = (
    "You can say stop, explore, left, right, describe, objects, status and help."
)
TURN_REFUSED_TEXT = "I can't turn. Navigation is not running."

NUMBER_WORDS = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine")
IRREGULAR_PLURALS = {"knife": "knives", "shelf": "shelves"}

ACTIVITY = {
    State.IDLE: "idle",
    State.EXPLORING: "exploring",
    State.GOING_TO_TARGET: "driving to a target",
    State.TURNING: "turning",
}


@dataclass(frozen=True)
class RobotPose:
    """Where the robot is in `map`, and which way it faces."""

    x_m: float
    y_m: float
    yaw_rad: float


class SeenKind(Enum):
    NOT_LOOKING = auto()  # nothing publishes the catalogue
    NO_LIST = auto()  # discovery runs, but no catalogue has arrived
    UNREADABLE = auto()  # the catalogue has another schema_version
    NO_POSE = auto()
    NOTHING = auto()  # no promoted object is in view
    OBJECTS = auto()


@dataclass(frozen=True)
class SeenAnswer:
    """`named` holds (name, count) pairs in the order first listed."""

    kind: SeenKind
    named: tuple[tuple[str, int], ...] = ()
    unnamed_count: int = 0


def is_in_view(found: DiscoveredObject, robot: RobotPose) -> bool:
    east_m = found.center.x - robot.x_m
    north_m = found.center.y - robot.y_m
    if math.hypot(east_m, north_m) > VIEW_RANGE_M:
        return False
    off_rad = math.atan2(north_m, east_m) - robot.yaw_rad
    off_rad = math.atan2(math.sin(off_rad), math.cos(off_rad))  # wrap to +-pi
    return abs(off_rad) <= math.radians(VIEW_FOV_DEG / 2)


def seen_answer(
    is_publishing: bool,
    catalogue: list[DiscoveredObject] | None,
    robot: RobotPose | None,
) -> SeenAnswer:
    """What to answer. `catalogue` is None when none has arrived, `robot` is None
    when TF has no pose."""
    if not is_publishing:
        return SeenAnswer(SeenKind.NOT_LOOKING)
    if catalogue is None:
        return SeenAnswer(SeenKind.NO_LIST)
    if any(f.schema_version != DISCOVERED_SCHEMA_VERSION for f in catalogue):
        return SeenAnswer(SeenKind.UNREADABLE)
    if robot is None:
        return SeenAnswer(SeenKind.NO_POSE)
    names = [
        found.name.strip().lower()
        for found in catalogue
        if found.status == DiscoveredObject.STATUS_PROMOTED and is_in_view(found, robot)
    ]
    if not names:
        return SeenAnswer(SeenKind.NOTHING)
    named = Counter(name for name in names if name)
    return SeenAnswer(SeenKind.OBJECTS, tuple(named.items()), names.count(""))


SEEN_TEXTS = {
    SeenKind.NOT_LOOKING: "I'm not looking for objects right now.",
    SeenKind.NO_LIST: "I'm looking for objects, but I have no list of them yet.",
    SeenKind.UNREADABLE: "I can't read the list of objects.",
    SeenKind.NO_POSE: "I don't know where I am on the map.",
    SeenKind.NOTHING: "I don't see any objects.",
}


def number_word(count: int) -> str:
    return NUMBER_WORDS[count - 1] if count <= len(NUMBER_WORDS) else str(count)


def is_plural_name(name: str) -> bool:
    """A model sometimes names one object in the plural ("steps", "scissors")."""
    return name.endswith("s") and not name.endswith("ss")


def plural(name: str) -> str:
    head, space, last = name.rpartition(" ")
    if last in IRREGULAR_PLURALS:
        return f"{head}{space}{IRREGULAR_PLURALS[last]}"
    if is_plural_name(name):
        return name
    if name.endswith(("ss", "x", "ch", "sh")):
        return f"{name}es"
    if name.endswith("y") and name[-2:-1] not in ("", *"aeiou"):
        return f"{name[:-1]}ies"
    return f"{name}s"


def name_phrase(name: str, count: int) -> str:
    if count > 1:
        return f"{number_word(count)} {plural(name)}"
    if is_plural_name(name):
        return name
    article = "an" if name[0] in "aeiou" else "a"
    return f"{article} {name}"


def seen_text(answer: SeenAnswer) -> str:
    if answer.kind is not SeenKind.OBJECTS:
        return SEEN_TEXTS[answer.kind]
    phrases = [name_phrase(name, count) for name, count in answer.named]
    if answer.unnamed_count:
        things = "thing" if answer.unnamed_count == 1 else "things"
        count = number_word(answer.unnamed_count)
        phrases.append(f"{count} {things} I have not named yet")
    if len(phrases) > 1:
        phrases = [", ".join(phrases[:-1]), phrases[-1]]
    return f"I see {' and '.join(phrases)}."


def status_text(battery_percent: float | None, state: State) -> str:
    """`battery_percent` is None when no battery reading has arrived."""
    if battery_percent is None:
        battery = "I have no battery reading"
    else:
        battery = f"Battery {round(battery_percent)} percent"
    return f"{battery}. I am {ACTIVITY[state]}."
