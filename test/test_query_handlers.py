#!/usr/bin/env python3
# test_query_handlers.py — TF10: "what do you see" answers from /semantic/discovered
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-29
# Updated: 2026-12-29
# Open Source Under MIT license

import math
import time

import pytest
import rclpy
from dome_mission_msgs.msg import Intent
from dome_semantic_msgs.msg import DiscoveredObject, DiscoveredObjectArray
from geometry_msgs.msg import TransformStamped

from dome_mission.mission_node import MissionNode
from dome_mission.query_handlers import DISCOVERED_TOPIC
from dome_mission.query_replies import (
    RobotPose,
    SeenAnswer,
    SeenKind,
    seen_text,
)

SPIN_LIMIT_S = 5.0


@pytest.fixture(scope="module", autouse=True)
def ros():
    rclpy.init()
    yield
    rclpy.shutdown()


@pytest.fixture
def node():
    mission = MissionNode()
    mission.said = []
    mission.announce = mission.said.append
    yield mission
    mission.destroy_node()


def catalogue(*names):
    found = DiscoveredObjectArray()
    for name in names:
        item = DiscoveredObject(
            schema_version=1, status=DiscoveredObject.STATUS_PROMOTED, name=name
        )
        item.center.x = 1.0
        found.objects.append(item)
    return found


def set_pose(node, yaw_rad=0.0):
    transform = TransformStamped()
    transform.header.frame_id = "map"
    transform.child_frame_id = "base_footprint"
    transform.transform.rotation.z = math.sin(yaw_rad / 2.0)
    transform.transform.rotation.w = math.cos(yaw_rad / 2.0)
    node.tf_buffer.set_transform_static(transform, "test")


def ask(node, name=Intent.DESCRIBE_SCENE):
    node.on_intent(Intent(name=name, source="test"))
    return node.said[-1]


def publishing(node, count=1):
    node.count_publishers = lambda topic: count


SHOE = seen_text(SeenAnswer(SeenKind.OBJECTS, (("shoe", 1),)))


def test_robot_pose_has_the_heading(node):
    set_pose(node, yaw_rad=math.pi / 2)
    assert node.robot_pose() == RobotPose(0.0, 0.0, pytest.approx(math.pi / 2))


@pytest.mark.parametrize("name", [Intent.DESCRIBE_SCENE, Intent.LIST_OBJECTS])
def test_both_intents_answer_from_the_catalogue(node, name):
    publishing(node)
    set_pose(node)
    node.queries.on_discovered(catalogue("shoe"))
    assert ask(node, name) == SHOE


def test_no_publisher_wins_over_a_kept_list(node):
    publishing(node, 0)
    set_pose(node)
    node.queries.on_discovered(catalogue("shoe"))
    assert ask(node) == seen_text(SeenAnswer(SeenKind.NOT_LOOKING))


def test_no_pose_is_said(node):
    publishing(node)
    node.queries.on_discovered(catalogue("shoe"))
    assert ask(node) == seen_text(SeenAnswer(SeenKind.NO_POSE))


def spin_until(node, is_done):
    deadline_s = time.monotonic() + SPIN_LIMIT_S
    while not is_done():
        assert time.monotonic() < deadline_s, "timed out"
        rclpy.spin_once(node, timeout_sec=0.05)


def test_list_is_dropped_when_discovery_stops(node):
    # A real publisher in this process; conftest keeps it off the live graph.
    discovery = rclpy.create_node("fake_discovery")
    publisher = discovery.create_publisher(DiscoveredObjectArray, DISCOVERED_TOPIC, 1)
    try:
        spin_until(node, lambda: publisher.get_subscription_count() == 1)
        publisher.publish(catalogue("shoe"))
        spin_until(node, lambda: node.queries.catalogue is not None)
        discovery.destroy_publisher(publisher)
        spin_until(node, lambda: node.queries.catalogue is None)
    finally:
        discovery.destroy_node()
