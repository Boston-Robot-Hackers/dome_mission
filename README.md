# dome_mission

Mission-sequencing layer for the DOME robot. Owns `/intent` and drives a pure
mission FSM that composes dome_nav primitives (`ExploreArea` action) and Nav2
`NavigateToPose` — keeping dome_nav free of mission and semantic knowledge (F03).

## Architecture

Pure/ROS split (dome_nav L0/L1 convention):

- **`mission_fsm.py`** — pure, ROS-free FSM. States `IDLE / EXPLORING /
  GOING_TO_TARGET / TURNING`; intent + behavior-completion driven; emits
  primitive `Command`s.

- **`query_replies.py`** and **`query_handlers.py`** — the spoken answers to
  `describe_scene`, `list_objects`, `get_status` and `get_help`: the wording
  (pure) and the ROS side. "What do you see" names the objects in view that
  label-free discovery holds (`/semantic/discovered`, F10); discovery runs only
  in `dm discover`. A `mission_node` started after discovery's last publish has
  no list until the next one.

- **`mission_node.py`** — thin ROS seam: subscribes `/intent`
  (`dome_mission_msgs/Intent`), drives the FSM, executes commands (ExploreArea,
  NavigateToPose and Spin action clients). A stop cancels every goal.

## Build

```bash
colcon build --packages-select dome_nav_msgs dome_mission
```

## Test

```bash
/usr/bin/python3 -m pytest test/
```

## Run

```bash
ros2 run dome_mission mission_node
```

## License

MIT — see [LICENSE](LICENSE)
