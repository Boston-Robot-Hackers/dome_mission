#!/usr/bin/env python3
# conftest.py — keeps dome_mission's node tests off the live ROS graph
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-17
# Updated: 2026-12-17
# Open Source Under MIT license
"""Turns ROS discovery off for the whole test run, before any test starts rclpy.

The node tests build a real `MissionNode` and send it intents. With discovery on
they find a running explorer or Nav2 and send it real goals: on 2026-12-17 a test
run started an exploration on the robot. With discovery off the node sees no
other process, so every "no server" test means what it says.
"""

import os

os.environ["ROS_AUTOMATIC_DISCOVERY_RANGE"] = "OFF"
