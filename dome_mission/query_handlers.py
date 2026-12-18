#!/usr/bin/env python3
# query_handlers.py — ROS side of the intents that only ask for a spoken answer
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-17
# Updated: 2026-12-17
# Open Source Under MIT license

"""The four intents that move nothing: describe_scene, list_objects, get_status, get_help.

Each ends in one spoken sentence, through the owning node's `announce`. The wording
is in `query_replies`; this file holds the subscriptions and the service call.

- `list_objects` reads the latest `/oak/detections`: what the camera sees now, not
  what is on the semantic map.
- `get_status` reads the latest `/telemetry/battery` and the mission state. It
  knows only what `mission_node` started, so a survey begun with `dm explore-start`
  is reported as idle.
- `describe_scene` calls the `/describe_scene` service and speaks its answer when
  it comes; nothing waits for it.
"""

from dome_mission_msgs.msg import Intent
from dome_telemetry_msgs.msg import BatteryStats
from std_srvs.srv import Trigger
from vision_msgs.msg import Detection2DArray

from dome_mission.query_replies import (
    HELP_TEXT,
    SCENE_UNAVAILABLE_TEXT,
    object_labels,
    objects_text,
    status_text,
)


class QueryHandlers:
    """`handlers` maps an intent name to the function that answers it."""

    def __init__(self, node):
        self.node = node
        self.detections = []
        self.battery_percent: float | None = None
        self.detections_sub = node.create_subscription(
            Detection2DArray, "/oak/detections", self.on_detections, 10
        )
        self.battery_sub = node.create_subscription(
            BatteryStats, "/telemetry/battery", self.on_battery, 10
        )
        self.describe_scene_client = node.create_client(Trigger, "/describe_scene")
        self.handlers = {
            Intent.DESCRIBE_SCENE: self.describe_scene,
            Intent.LIST_OBJECTS: self.list_objects,
            Intent.GET_STATUS: self.get_status,
            Intent.GET_HELP: lambda: node.announce(HELP_TEXT),
        }

    def on_detections(self, msg: Detection2DArray):
        self.detections = msg.detections

    def on_battery(self, msg: BatteryStats):
        self.battery_percent = msg.percent

    def list_objects(self):
        self.node.announce(objects_text(object_labels(self.detections)))

    def get_status(self):
        self.node.announce(status_text(self.battery_percent, self.node.fsm.state))

    def describe_scene(self):
        if not self.describe_scene_client.service_is_ready():
            self.node.get_logger().warning("/describe_scene is not running")
            self.node.announce(SCENE_UNAVAILABLE_TEXT)
            return
        answer = self.describe_scene_client.call_async(Trigger.Request())
        answer.add_done_callback(self.on_scene_described)

    def on_scene_described(self, answer):
        response = answer.result()
        if not response.success:
            self.node.get_logger().warning(
                f"/describe_scene failed: {response.message}"
            )
            self.node.announce(SCENE_UNAVAILABLE_TEXT)
            return
        self.node.announce(response.message)
