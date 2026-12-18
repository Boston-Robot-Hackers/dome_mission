---
version: "1.0"
generated: "2026-12-17"
covers:
  - launch/robot.launch.py
---

# Appendix: the launch file

`launch/robot.launch.py` starts one node, `mission_node`, with no parameters and
no arguments:

```python
@launch_this(ui=True)
def robot_launch():
    """Start `mission_node`."""
    bl = BetterLaunch()
    bl.node("dome_mission", "mission_node", name="mission_node")
```

It is a `better_launch` file, run with `bl dome_mission robot.launch.py`.

## Why it starts so little

**A package's launch file starts only that package's own nodes.** The explorer,
Nav2, the camera and the voice nodes each belong to another package, and the
robot's top-level package composes them. If this file also started Nav2, two
launch files would each believe they owned it.

The top-level package includes this file wherever it includes the voice nodes.
Voice and the gamepad are what publish `/intent`, so a run without them has
nothing for `mission_node` to hear.

## Starting it moves nothing

`mission_node` sends a goal only when an intent asks for one, and a goal moves
the robot only when the explorer or Nav2 is running to accept it. Started by
itself, the node answers questions and refuses turns aloud.

`ui=True` gives the launcher's terminal interface, which needs a real terminal.
From a script or a pipe the launcher aborts before the node has started.
