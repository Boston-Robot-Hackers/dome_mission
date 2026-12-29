#!/usr/bin/env python3
# query_handlers.py — ROS side of the intents that only ask for a spoken answer
# Author: Pito Salas and Claude Code
# Version: 2
# Created: 2026-12-17
# Updated: 2026-12-29
# Open Source Under MIT license

"""The four intents that move nothing: describe_scene, list_objects, get_status, get_help.

Each ends in one spoken sentence, through the owning node's `announce`. The wording
is in `query_replies`; this file holds the subscriptions.

- `describe_scene` and `list_objects` give the same answer: the objects in view,
  from the latest `/semantic/discovered` (label-free discovery, which runs in
  `dm discover`) and the robot's pose.
- That topic is volatile: a node started after discovery's last publish has no
  list until the next one, and says so. The list is dropped when its publisher
  goes away, so one run's objects are never reported in another.
- `get_status` reads the latest `/telemetry/battery` and the mission state. It
  knows only what `mission_node` started, so a survey begun with `dm explore-start`
  is reported as idle.
"""

from dome_mission_msgs.msg import Intent
from dome_semantic_msgs.msg import DiscoveredObjectArray
from dome_telemetry_msgs.msg import BatteryStats
from rclpy.event_handler import SubscriptionEventCallbacks

from dome_mission.query_replies import (
    HELP_TEXT,
    SeenKind,
    seen_answer,
    seen_text,
    status_text,
)

DISCOVERED_TOPIC = "/semantic/discovered"


class QueryHandlers:
    """`handlers` maps an intent name to the function that answers it."""

    def __init__(self, node):
        self.node = node
        self.catalogue = None
        self.battery_percent: float | None = None
        self.discovered_sub = node.create_subscription(
            DiscoveredObjectArray,
            DISCOVERED_TOPIC,
            self.on_discovered,
            1,
            event_callbacks=SubscriptionEventCallbacks(
                matched=self.on_discovery_matched
            ),
        )
        self.battery_sub = node.create_subscription(
            BatteryStats, "/telemetry/battery", self.on_battery, 10
        )
        self.handlers = {
            Intent.DESCRIBE_SCENE: self.tell_what_is_seen,
            Intent.LIST_OBJECTS: self.tell_what_is_seen,
            Intent.GET_STATUS: self.get_status,
            Intent.GET_HELP: lambda: node.announce(HELP_TEXT),
        }

    def on_discovered(self, msg: DiscoveredObjectArray):
        self.catalogue = msg.objects

    def on_discovery_matched(self, status):
        """Publishers of the catalogue came or went (discovery started or stopped)."""
        if status.current_count == 0:
            self.catalogue = None

    def on_battery(self, msg: BatteryStats):
        self.battery_percent = msg.percent

    def get_status(self):
        self.node.announce(status_text(self.battery_percent, self.node.fsm.state))

    def tell_what_is_seen(self):
        is_publishing = self.node.count_publishers(DISCOVERED_TOPIC) > 0
        has_list = is_publishing and self.catalogue is not None
        robot = self.node.robot_pose() if has_list else None
        answer = seen_answer(is_publishing, self.catalogue, robot)
        if answer.kind is SeenKind.UNREADABLE:
            self.node.get_logger().error(
                f"{DISCOVERED_TOPIC} has an unknown schema_version"
            )
        self.node.announce(seen_text(answer))
