#!/usr/bin/env python3
# test_query_replies.py — TF10: which objects "what do you see" reports
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-29
# Updated: 2026-12-29
# Open Source Under MIT license

import math

import pytest
from dome_semantic_msgs.msg import DiscoveredObject

from dome_mission.query_replies import (
    VIEW_FOV_DEG,
    VIEW_RANGE_M,
    RobotPose,
    SeenAnswer,
    SeenKind,
    plural,
    seen_answer,
    seen_text,
)

AT_ORIGIN = RobotPose(0.0, 0.0, 0.0)


def found(name="", x=1.0, y=0.0, status=DiscoveredObject.STATUS_PROMOTED, version=1):
    message = DiscoveredObject(schema_version=version, status=status, name=name)
    message.center.x, message.center.y = x, y
    return message


def at(range_m, bearing_deg, name="shoe"):
    bearing_rad = math.radians(bearing_deg)
    return found(name, range_m * math.cos(bearing_rad), range_m * math.sin(bearing_rad))


def kind_of(objects, robot=AT_ORIGIN):
    return seen_answer(True, objects, robot).kind


@pytest.mark.parametrize(
    "range_m, bearing_deg, is_seen",
    [
        (VIEW_RANGE_M - 0.01, 0.0, True),
        (VIEW_RANGE_M + 0.01, 0.0, False),
        (1.0, VIEW_FOV_DEG / 2 - 1, True),
        (1.0, -(VIEW_FOV_DEG / 2 - 1), True),
        (1.0, VIEW_FOV_DEG / 2 + 1, False),
        (1.0, -(VIEW_FOV_DEG / 2 + 1), False),
        (1.0, 180.0, False),
    ],
)
def test_in_view_is_near_and_ahead(range_m, bearing_deg, is_seen):
    expected = SeenKind.OBJECTS if is_seen else SeenKind.NOTHING
    assert kind_of([at(range_m, bearing_deg)]) is expected


def test_view_follows_the_robot_across_the_wrap_of_heading():
    robot = RobotPose(5.0, 5.0, math.radians(175))
    ahead = found("shoe", x=4.0, y=4.95)  # bearing about -177 degrees
    assert kind_of([ahead], robot) is SeenKind.OBJECTS


@pytest.mark.parametrize(
    "status",
    [
        DiscoveredObject.STATUS_CANDIDATE,
        DiscoveredObject.STATUS_DROPPED,
        DiscoveredObject.STATUS_WALL,
        DiscoveredObject.STATUS_UNKNOWN,
    ],
)
def test_only_promoted_objects_are_reported(status):
    assert kind_of([found("shoe", status=status)]) is SeenKind.NOTHING


def test_names_are_counted_and_unnamed_objects_too():
    objects = [found(name) for name in ("bottle", "shoe", "Bottle ", "", "")]
    answer = seen_answer(True, objects, AT_ORIGIN)
    assert answer == SeenAnswer(SeenKind.OBJECTS, (("bottle", 2), ("shoe", 1)), 2)


def test_only_unnamed_objects_are_still_reported():
    answer = seen_answer(True, [found()], AT_ORIGIN)
    assert answer == SeenAnswer(SeenKind.OBJECTS, (), 1)


@pytest.mark.parametrize(
    "is_publishing, catalogue, robot, kind",
    [
        (False, [found("shoe")], AT_ORIGIN, SeenKind.NOT_LOOKING),
        (True, None, AT_ORIGIN, SeenKind.NO_LIST),
        (True, [found("shoe", version=2)], AT_ORIGIN, SeenKind.UNREADABLE),
        (True, [found("shoe")], None, SeenKind.NO_POSE),
        (True, [], AT_ORIGIN, SeenKind.NOTHING),
    ],
)
def test_why_no_objects_are_reported(is_publishing, catalogue, robot, kind):
    assert seen_answer(is_publishing, catalogue, robot).kind is kind


def test_every_kind_has_its_own_sentence():
    sentences = {
        seen_text(SeenAnswer(kind, (("shoe", 1),) if kind is SeenKind.OBJECTS else ()))
        for kind in SeenKind
    }
    assert len(sentences) == len(SeenKind)


def test_the_sentence_carries_the_names():
    answer = SeenAnswer(SeenKind.OBJECTS, (("bottle", 2), ("shoe", 1)), 1)
    sentence = seen_text(answer)
    assert "bottles" in sentence
    assert "shoe" in sentence


@pytest.mark.parametrize(
    "name, many",
    [
        ("shoe", "shoes"),
        ("box", "boxes"),
        ("glass", "glasses"),
        ("battery", "batteries"),
        ("toy", "toys"),
        ("scissors", "scissors"),
        ("book shelf", "book shelves"),
    ],
)
def test_plural(name, many):
    assert plural(name) == many
