#!/usr/bin/env python3
# mission_node.py — ROS node: owns /intent, drives the mission FSM
# Author: Pito Salas and Claude Code
# Version: 4
# Created: 2026-11-22
# Updated: 2026-12-29
# Open Source Under MIT license

"""Mission-sequencing node: the one handler of `/intent`.

Each `dome_mission_msgs/Intent` is one of two kinds:

- **A question** (describe_scene, list_objects, get_status, get_help) is answered
  aloud by `QueryHandlers` and changes nothing.
- **Anything else** goes to the pure `MissionFsm`, and this node carries out the
  commands it returns: dome_nav's `ExploreArea` action to explore, Nav2's
  `NavigateToPose` to drive to a labelled target, Nav2's `Spin` to turn.

Design:

- **One thread, and no handler waits.** A handler sends its goal and returns; the
  answer comes to a callback. So a stop is heard while anything else is under way.
- **A stop cancels every goal, whoever sent it**: this node's own, and any on the
  explorer and Nav2 action servers, with an empty cancel request to each. A goal
  from rviz2 or `dm explore-start` ends too. It does not latch the master stop.
- **Motion needs its action server.** With none (Nav2 is not running), a turn is
  refused aloud and a drive or an exploration fails back to IDLE.
- **A drive goes to the target nearest the robot**, whose pose is read from TF
  (`map` to `base_footprint`). With no pose yet, it goes to the first match.
- **"What do you see" uses the same pose**, to pick the discovered objects that
  are in front of the robot (`query_replies`).
- **`/mission/state` follows every change**, including the end of the work.
"""

import functools
import math

import rclpy
from action_msgs.msg import GoalStatus
from action_msgs.srv import CancelGoal
from dome_common.single_goal import SingleGoal
from dome_mission_msgs.msg import Intent as IntentMsg
from dome_nav_msgs.action import ExploreArea
from dome_semantic_msgs.msg import SemanticTargetArray
from dome_voice_msgs.msg import Announcement
from geometry_msgs.msg import PoseStamped
from nav2_msgs.action import NavigateToPose, Spin
from rclpy.action import ActionClient
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import QoSDurabilityPolicy, QoSProfile
from std_msgs.msg import String
from tf2_ros import Buffer, TransformException, TransformListener

from dome_mission.label_resolver import (
    SemanticTargetStore,
    TargetPose,
    yaw_from_quaternion,
)
from dome_mission.mission_fsm import (
    Command,
    CommandType,
    Intent,
    MissionFsm,
    Outcome,
)
from dome_mission.query_handlers import QueryHandlers
from dome_mission.query_replies import TURN_REFUSED_TEXT, RobotPose

EXPECTED_SCHEMA_VERSION = 1
SEMANTIC_TARGETS_TOPIC = "/semantic/targets"

ANNOUNCEMENT_SOURCE = "mission_node"
TURN_TIME_ALLOWANCE_S = 15

MISSION_INTENTS = {
    IntentMsg.STOP: Intent.STOP,
    IntentMsg.TURN_LEFT: Intent.TURN_LEFT,
    IntentMsg.TURN_RIGHT: Intent.TURN_RIGHT,
    IntentMsg.EXPLORATION_START: Intent.EXPLORE_START,
    IntentMsg.EXPLORATION_STOP: Intent.EXPLORE_STOP,
    IntentMsg.NAVIGATION_GO: Intent.GO_TO_TARGET,
    IntentMsg.NAVIGATION_CANCEL: Intent.CANCEL,
}

# A stop cancels every goal on these, the explorer first so that it sends no new one.
STOPPED_ACTIONS = ("explore_area", "navigate_to_pose", "navigate_through_poses", "spin")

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
        self.tf_buffer = Buffer()
        self.tf_listener = TransformListener(self.tf_buffer, self)
        self.nav_client = ActionClient(self, NavigateToPose, "navigate_to_pose")
        self.explore_client = ActionClient(self, ExploreArea, "explore_area")
        self.spin_client = ActionClient(self, Spin, "spin")
        self.drive_goal = SingleGoal(self.nav_client)
        self.explore_goal = SingleGoal(self.explore_client)
        self.turn_goal = SingleGoal(self.spin_client)
        self.cancellers = [
            self.create_client(CancelGoal, f"{action}/_action/cancel_goal")
            for action in STOPPED_ACTIONS
        ]
        self.announcement_pub = self.create_publisher(Announcement, "/announcement", 10)
        self.queries = QueryHandlers(self)
        self.intent_sub = self.create_subscription(
            IntentMsg, "/intent", self.on_intent, 10
        )
        self.targets_sub = self.create_subscription(
            SemanticTargetArray, SEMANTIC_TARGETS_TOPIC, self.on_semantic_targets, 10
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

    def announce(self, text: str):
        """Say `text`, as the answer to whoever asked."""
        self.announcement_pub.publish(
            Announcement(
                text=text,
                priority=Announcement.PRIORITY_QUERY_REPLY,
                stamp=self.get_clock().now().to_msg(),
                source=ANNOUNCEMENT_SOURCE,
            )
        )
        self.get_logger().info(f"Said: {text}")

    # Called on each /intent message (intent_sub).
    def on_intent(self, msg: IntentMsg):
        answer = self.queries.handlers.get(msg.name)
        if answer is not None:
            self.get_logger().info(f"intent {msg.name} from {msg.source}")
            answer()
            return
        intent = MISSION_INTENTS.get(msg.name)
        if intent is None:
            self.get_logger().warning(f"Unknown intent {msg.name!r} from {msg.source}")
            return
        commands = self.fsm.on_intent(intent, label=msg.label, map_name=msg.map_name)
        self.get_logger().info(
            f"intent {msg.name} from {msg.source} -> state {self.fsm.state.name}"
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

    def robot_pose(self) -> RobotPose | None:
        """Where the robot is on the map, or None while TF has no answer."""
        try:
            pose = self.tf_buffer.lookup_transform(
                "map", "base_footprint", rclpy.time.Time()
            )
        except TransformException as error:
            self.get_logger().warning(f"No pose on the map yet: {error}")
            return None
        position, turn = pose.transform.translation, pose.transform.rotation
        return RobotPose(position.x, position.y, yaw_from_quaternion(turn.z, turn.w))

    def execute(self, command: Command):
        handlers = {
            CommandType.DRIVE_TO_TARGET: lambda: self.drive_to_label(command.label),
            CommandType.CANCEL_DRIVE: self.drive_goal.cancel,
            CommandType.START_EXPLORE: lambda: self.start_explore(command.map_name),
            CommandType.CANCEL_EXPLORE: self.explore_goal.cancel,
            CommandType.TURN: lambda: self.turn(command.turn_rad),
            CommandType.CANCEL_EVERY_GOAL: self.cancel_every_goal,
        }
        handlers[command.type]()

    def cancel_every_goal(self):
        """Give up this node's goals, then cancel every goal on each action server."""
        for goal in (self.explore_goal, self.drive_goal, self.turn_goal):
            goal.cancel()
        for canceller in self.cancellers:
            if canceller.service_is_ready():
                canceller.call_async(CancelGoal.Request())

    def on_rejected(self, outcome: Outcome):
        self.get_logger().warning(f"Goal rejected: {outcome.name}")
        self.finish(outcome)

    def on_nav2_result(self, good: Outcome, bad: Outcome, response):
        is_done = response.status == GoalStatus.STATUS_SUCCEEDED
        self.finish(good if is_done else bad)

    def start_explore(self, map_name: str):
        if not self.explore_client.server_is_ready():
            self.get_logger().error("ExploreArea server unavailable")
            self.finish(Outcome.STOPPED)
            return
        goal = ExploreArea.Goal()
        goal.map_name = map_name
        self.explore_goal.send(
            goal,
            functools.partial(self.on_rejected, Outcome.STOPPED),
            self.on_explore_result,
        )
        self.get_logger().info(f"Exploring (map_name={map_name!r})")

    def on_explore_result(self, response):
        self.finish(EXPLORE_OUTCOMES.get(response.result.outcome, Outcome.STOPPED))

    def drive_to_label(self, label: str):
        pose = self.robot_pose()
        robot_xy = None if pose is None else (pose.x_m, pose.y_m)
        target = self.store.resolve(label, robot_xy)
        if target is None:
            self.get_logger().warning(f"No confirmed target for label {label!r}")
            self.finish(Outcome.DRIVE_FAILED)
            return
        if not self.nav_client.server_is_ready():
            self.get_logger().error("NavigateToPose server unavailable")
            self.finish(Outcome.DRIVE_FAILED)
            return
        goal = NavigateToPose.Goal()
        goal.pose = self.goal_pose(target)
        self.drive_goal.send(
            goal,
            functools.partial(self.on_rejected, Outcome.DRIVE_FAILED),
            functools.partial(
                self.on_nav2_result, Outcome.ARRIVED, Outcome.DRIVE_FAILED
            ),
        )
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

    def turn(self, turn_rad: float):
        """Turn in place by `turn_rad`, positive to the left."""
        if not self.spin_client.server_is_ready():
            self.get_logger().warning("Spin server unavailable; turn refused")
            self.announce(TURN_REFUSED_TEXT)
            self.finish(Outcome.TURN_FAILED)
            return
        goal = Spin.Goal()
        goal.target_yaw = turn_rad
        goal.time_allowance.sec = TURN_TIME_ALLOWANCE_S
        self.turn_goal.send(
            goal,
            functools.partial(self.on_rejected, Outcome.TURN_FAILED),
            functools.partial(self.on_nav2_result, Outcome.TURNED, Outcome.TURN_FAILED),
        )
        self.get_logger().info(f"Turning {math.degrees(turn_rad):.0f} degrees")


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
