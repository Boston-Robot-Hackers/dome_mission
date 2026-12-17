#!/usr/bin/env python3
# mission_node.py — ROS node: owns /intent, drives the mission FSM
# Author: Pito Salas and Claude Code
# Version: 2
# Created: 2026-11-22
# Updated: 2026-12-17
# Open Source Under MIT license

"""Mission-sequencing node (F03).

Owns `/intent` (TF03 T04): deserializes each payload, maps it to a mission Intent
(intent_parser), drives the pure MissionFsm, and executes the emitted primitive
commands. The FSM/parser/resolver hold the logic; this node is the ROS seam.

Go-to-target (TF03 T05): subscribes the typed `SemanticTargetArray`, keeps a pure
`SemanticTargetStore`, and on a DRIVE_TO_TARGET command resolves the label to a
map-frame pose (nearest to the robot) and drives there via Nav2 `NavigateToPose`
directly — no dome_nav hop. A missing label fails the behavior cleanly
(on_done(DRIVE_FAILED)) so the FSM returns to IDLE.

Explore (START_EXPLORE / CANCEL_EXPLORE) drives dome_nav's ExploreArea action;
the terminal outcome feeds back into the FSM (on_done). Go-to-target uses Nav2
NavigateToPose directly (above).
"""

import math

import rclpy
from action_msgs.msg import GoalStatus
from dome_common.single_goal import SingleGoal
from dome_nav_msgs.action import ExploreArea
from dome_semantic_msgs.msg import SemanticTargetArray
from geometry_msgs.msg import PoseStamped, PoseWithCovarianceStamped
from nav2_msgs.action import NavigateToPose
from rclpy.action import ActionClient
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import QoSDurabilityPolicy, QoSProfile
from std_msgs.msg import String

from dome_mission.intent_parser import parse_intent
from dome_mission.label_resolver import (
    SemanticTargetStore,
    TargetPose,
    yaw_from_quaternion,
)
from dome_mission.mission_fsm import Command, CommandType, MissionFsm, Outcome

EXPECTED_SCHEMA_VERSION = 1
SEMANTIC_TARGETS_TOPIC = "/semantic/targets"

# ExploreArea result outcome (uint8) -> mission Outcome.
EXPLORE_OUTCOMES = {
    ExploreArea.Result.EXPLORED_DONE: Outcome.EXPLORED_DONE,
    ExploreArea.Result.STOPPED: Outcome.STOPPED,
    ExploreArea.Result.NO_TARGETS_BLOCKED: Outcome.NO_TARGETS_BLOCKED,
}


class MissionNode(Node):
    def __init__(self):
        super().__init__("mission_node")
        self.fsm = MissionFsm()
        self.store = SemanticTargetStore()
        self.robot_xy = None
        self.nav_client = ActionClient(self, NavigateToPose, "navigate_to_pose")
        self.explore_client = ActionClient(self, ExploreArea, "explore_area")
        self.drive_goal = SingleGoal(self.nav_client)
        self.explore_goal = SingleGoal(self.explore_client)
        self.intent_sub = self.create_subscription(
            String, "/intent", self.on_intent, 10
        )
        self.targets_sub = self.create_subscription(
            SemanticTargetArray, SEMANTIC_TARGETS_TOPIC, self.on_semantic_targets, 10
        )
        self.amcl_sub = self.create_subscription(
            PoseWithCovarianceStamped, "/amcl_pose", self.on_amcl_pose, 10
        )
        state_qos = QoSProfile(depth=1, durability=QoSDurabilityPolicy.TRANSIENT_LOCAL)
        self.state_pub = self.create_publisher(String, "/mission/state", state_qos)
        self.publish_mission_state()
        self.get_logger().info("dome_mission mission_node up; owns /intent")

    def publish_mission_state(self):
        """Publish the FSM's current state on /mission/state (transient-local
        QoS) so a late subscriber sees it without waiting for the next
        transition."""
        msg = String()
        msg.data = self.fsm.state.name
        self.state_pub.publish(msg)

    def finish(self, outcome: Outcome):
        """The work under way has ended: tell the FSM, and publish its new state."""
        self.fsm.on_done(outcome)
        self.publish_mission_state()

    # Called on each /intent message (intent_sub).
    def on_intent(self, msg: String):
        parsed = parse_intent(msg.data)
        if parsed is None:
            self.get_logger().warning(f"Malformed or unknown intent: {msg.data!r}")
            return
        commands = self.fsm.on_intent(
            parsed.intent, label=parsed.label, map_name=parsed.map_name
        )
        self.get_logger().info(
            f"intent {parsed.intent.name} -> state {self.fsm.state.name}"
        )
        self.publish_mission_state()
        for command in commands:
            self.execute(command)

    # Called on each /semantic/targets message (targets_sub).
    def on_semantic_targets(self, msg: SemanticTargetArray):
        """Ingest the typed semantic map: gate schema_version, convert each Pose
        to a pure TargetPose (yaw from the planar quaternion), refresh the store."""
        kept = []
        dropped = 0
        for target in msg.targets:
            if target.schema_version != EXPECTED_SCHEMA_VERSION:
                dropped += 1
                continue
            yaw_rad = yaw_from_quaternion(
                target.pose.orientation.z, target.pose.orientation.w
            )
            kept.append(
                TargetPose(
                    label=target.label,
                    target_id=target.target_id,
                    x_m=target.pose.position.x,
                    y_m=target.pose.position.y,
                    yaw_rad=yaw_rad,
                )
            )
        if dropped:
            self.get_logger().warning(
                f"Dropped {dropped} target(s) with schema_version != "
                f"{EXPECTED_SCHEMA_VERSION}"
            )
        self.store.update(kept)

    # Called on each /amcl_pose message (amcl_sub).
    def on_amcl_pose(self, msg: PoseWithCovarianceStamped):
        position = msg.pose.pose.position
        self.robot_xy = (position.x, position.y)

    def execute(self, command: Command):
        handlers = {
            CommandType.DRIVE_TO_TARGET: lambda: self.drive_to_label(command.label),
            CommandType.CANCEL_DRIVE: self.drive_goal.cancel,
            CommandType.START_EXPLORE: lambda: self.start_explore(command.map_name),
            CommandType.CANCEL_EXPLORE: self.explore_goal.cancel,
        }
        handlers[command.type]()

    def start_explore(self, map_name: str):
        if not self.explore_client.server_is_ready():
            self.get_logger().error("ExploreArea server unavailable")
            self.finish(Outcome.STOPPED)
            return
        goal = ExploreArea.Goal()
        goal.map_name = map_name
        self.explore_goal.send(goal, self.on_explore_rejected, self.on_explore_result)
        self.get_logger().info(f"Exploring (map_name={map_name!r})")

    def on_explore_rejected(self):
        self.get_logger().warning("Explore goal rejected")
        self.finish(Outcome.STOPPED)

    def on_explore_result(self, response):
        self.finish(EXPLORE_OUTCOMES.get(response.result.outcome, Outcome.STOPPED))

    def drive_to_label(self, label: str):
        target = self.store.resolve(label, self.robot_xy)
        if target is None:
            self.get_logger().warning(f"No confirmed target for label {label!r}")
            self.finish(Outcome.DRIVE_FAILED)
            return
        if not self.nav_client.wait_for_server(timeout_sec=1.0):
            self.get_logger().error("NavigateToPose server unavailable")
            self.finish(Outcome.DRIVE_FAILED)
            return
        goal = NavigateToPose.Goal()
        goal.pose = self.goal_pose(target)
        self.drive_goal.send(goal, self.on_drive_rejected, self.on_drive_result)
        self.get_logger().info(f"Driving to {label!r} at ({target.x_m}, {target.y_m})")

    def goal_pose(self, target: TargetPose) -> PoseStamped:
        pose = PoseStamped()
        pose.header.frame_id = "map"
        pose.header.stamp = self.get_clock().now().to_msg()
        pose.pose.position.x = target.x_m
        pose.pose.position.y = target.y_m
        pose.pose.orientation.z = math.sin(target.yaw_rad / 2.0)
        pose.pose.orientation.w = math.cos(target.yaw_rad / 2.0)
        return pose

    def on_drive_rejected(self):
        self.get_logger().warning("Drive goal rejected")
        self.finish(Outcome.DRIVE_FAILED)

    def on_drive_result(self, response):
        is_there = response.status == GoalStatus.STATUS_SUCCEEDED
        self.finish(Outcome.ARRIVED if is_there else Outcome.DRIVE_FAILED)


def main(args=None):
    rclpy.init(args=args)
    node = MissionNode()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass  # Ctrl-C or the launcher's SIGTERM: a normal stop
    finally:
        node.destroy_node()
        rclpy.try_shutdown()


if __name__ == "__main__":
    main()
