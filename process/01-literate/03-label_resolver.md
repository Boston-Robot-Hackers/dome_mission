---
version: "3.0"
generated: "2026-12-17"
covers:
  - dome_mission/label_resolver.py
---

# From a label to a pose

## The problem

"Go to the chair" names a kind of thing, and Nav2 needs a pose. The semantic
map supplies confirmed targets, each with a label and a pose on the map. There
may be no chair, one, or several. `label_resolver.py` answers **which one**.

It is ROS-free. The node converts each incoming message to a `TargetPose`
before this module sees it, so the rule can be tested with plain values.

## The data

```python
@dataclass(frozen=True)
class TargetPose:
    """One confirmed target, map frame. x_m/y_m in meters, yaw_rad in radians."""

    label: str
    target_id: str
    x_m: float
    y_m: float
    yaw_rad: float
```

`SemanticTargetStore` holds a list of these. **Each update replaces the whole
list**: the semantic map publishes its complete set every time, so there is
nothing to merge and a target that has disappeared from the map disappears
here too.

## The rule

```python
# In:  label      the label asked for; matched exactly
#      robot_xy   the robot's position on the map in meters, or None when unknown
# Out: the matching target nearest the robot; the first match when robot_xy is
#      None; None when no target has this label
matches = [target for target in self.targets if target.label == label]
if not matches:
    return None
if robot_xy is None:
    return matches[0]
robot_x, robot_y = robot_xy

def distance(target: TargetPose) -> float:
    return math.hypot(target.x_m - robot_x, target.y_m - robot_y)

return min(matches, key=distance)
```

**Nearest wins.** With two chairs on the map, the robot goes to the closer one,
measured in a straight line. That is not always the shorter drive, since a wall
may lie between, but it is cheap, needs no planner, and is what a person
standing beside the robot would expect.

**No pose is not a refusal.** Early in a run the robot may not yet know where it
is on the map. The resolver then takes the first match so that the drive can
still be tried. The two "nothing" cases stay distinct: `None` back means *no
such label*, never *no pose*.

## Yaw

A target's heading arrives as a quaternion and leaves, in the drive goal, as a
quaternion again. In between it is one number:

```python
def yaw_from_quaternion(z: float, w: float) -> float:
    ...
    return 2.0 * math.atan2(z, w)
```

This reads only `z` and `w`, which is the whole of a rotation about the
vertical axis. It is the inverse of the encoding the node uses when it builds
the goal (`z = sin(yaw/2)`, `w = cos(yaw/2)`), so a target's heading survives
the round trip. A target tilted out of the plane would be read wrongly; targets
on a floor map are not.

## Observations

- **The goal is the target's own pose.** The robot is sent onto the object, and
  Nav2 stops where the costmap lets it. A pose a short way in front of the
  target, facing it, would end the drive somewhere useful.
- **Labels match exactly.** "Chair" or "chairs" finds nothing. Normalising case
  at the store would cost one line.
- **Straight-line distance ignores walls.** Asking the planner for the path
  length to each candidate would choose better when there are several, at the
  cost of a round trip per candidate.
