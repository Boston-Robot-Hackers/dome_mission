#!/usr/bin/env python3
# robot.launch.py — mission_node, the one handler of /intent
# Author: Pito Salas and Claude Code
# Version: 1
# Created: 2026-12-17
# Updated: 2026-12-17
# Open Source Under MIT license
#
# Usage:
#   bl dome_mission robot.launch.py
#   bl dome2 pad.launch.py                               # via dome2, with voice
"""Start `mission_node`, which acts on every `/intent` and answers aloud.

dome2 includes this file wherever it includes dome_voice's, since voice and the
pad are what publish `/intent`. Starting it moves nothing: the robot moves only
when an intent asks for it, and then only with Nav2 running.

Per stack/launch_conventions.md this file starts only dome_mission's own node.
"""

from better_launch import BetterLaunch, launch_this


@launch_this(ui=True)
def robot_launch():
    """Start `mission_node`."""
    bl = BetterLaunch()
    bl.node("dome_mission", "mission_node", name="mission_node")
