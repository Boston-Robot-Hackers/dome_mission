#!/usr/bin/env python3
# query_replies.py — pure: what the robot says in answer to a question
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-17
# Updated: 2026-12-17
# Open Source Under MIT license

"""What the robot says when it is asked something, or asked for a turn it cannot make.

ROS-free. Each answer is decided by one function and worded by another, so a test
can check the decision without reading the sentence:

- `object_labels` picks what `list_objects` names: the best-scoring label of each
  detection the camera reports now, each label once, in the order seen.
- `objects_text` and `status_text` word the answers.
"""

from dome_mission.mission_fsm import State

HELP_TEXT = (
    "You can say stop, explore, left, right, describe, objects, status and help."
)
TURN_REFUSED_TEXT = "I can't turn. Navigation is not running."
SCENE_UNAVAILABLE_TEXT = "I can't describe the scene right now."

ACTIVITY = {
    State.IDLE: "idle",
    State.EXPLORING: "exploring",
    State.LOCATING: "looking for targets",
    State.GOING_TO_TARGET: "driving to a target",
    State.TURNING: "turning",
}


def object_labels(detections) -> list[str]:
    """The labels in a `vision_msgs/Detection2DArray`, or anything shaped like one."""
    labels = []
    for detection in detections:
        if not detection.results:
            continue
        best = max(detection.results, key=lambda result: result.hypothesis.score)
        if best.hypothesis.class_id not in labels:
            labels.append(best.hypothesis.class_id)
    return labels


def objects_text(labels: list[str]) -> str:
    return f"I see: {', '.join(labels)}." if labels else "I see no objects."


def status_text(battery_percent: float | None, state: State) -> str:
    """`battery_percent` is None when no battery reading has arrived."""
    if battery_percent is None:
        battery = "I have no battery reading"
    else:
        battery = f"Battery {round(battery_percent)} percent"
    return f"{battery}. I am {ACTIVITY[state]}."
