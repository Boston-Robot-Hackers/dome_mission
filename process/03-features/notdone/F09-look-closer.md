# F09 — Go and look closer at uncertain candidates

**Priority**: Medium

**Date Created:** 2026-12-28

**Done:** no

**Tasks File Created:** yes

**Tests Written:** no

**Test Passing:** no

**Description**: The robot drives to get a good view of each thing
discovery has found but not seen well. The quality of the view so far
decides where the robot goes next; a close look settles whether the thing
is an object, and gives the picture that names it.

## The user's words (2026-12-28)

"What if the robot navigates in order to discover and identify objects?
In other words, feed back the quality of the image into the navigation so
that the robot seeks out good views of all the objects."

## Where it comes from

dome_semantic F43 has a person, and then a classifier, judge one view of
a candidate: *object* or *not*. On 344 views the user labelled from two
recordings (`dome_semantic/process/04-tasks/results/TF43-results.md`):

- **Good views are close.** 34 of the user's 42 *object* views were
  within 1.5 m.
- **Most tracked things never get one.** Only 22 of 121 tracked objects
  had any view the user called an object.
- **Whether a thing is seen well is luck of the route.** Exploration
  drives to map the room, not to look at things.

## The idea

1. Exploration and discovery run as now.
2. Each candidate carries **its best view score so far**.
3. For a candidate with no good view, the robot picks a spot about 1 m
   away on open floor, facing it, drives there and looks.
4. **A good view confirms it,** and that picture goes to naming. **A few
   close looks with none good drops it.**

A thing is then kept because the robot went up to it and saw a whole
object, in place of a count of sightings.

## It depends on

- **A view score worth trusting: dome_semantic F43.** Today's finds two
  thirds of the user's objects. This feature does not start building
  until F43 is kept.
- **A pose next to a target, facing it: F07** (this package). The same
  step, written for go-to.

## Who does what

- **dome_semantic** publishes each candidate's position and best view
  score. It knows nothing of driving.
- **dome_mission** chooses which candidate to visit, drives, and says
  when it has looked. It does not judge pictures.

The two stay independent of dome_nav, as now.

## The first check needs no driving

From the recordings already labelled: of the candidates the robot
happened to see from within 1 m, how many got a view the user called an
object, against those only seen from farther off. **If a close look
nearly always settles it, the feature is worth building. If close views
are no better, it is not.**

## Decided (the user, 2026-12-28)

"The discovery, which finds the edges of the room, and the object
identification navigation should be separate. However, they should be
able to be run simultaneously as well."

- **Two behaviours, each able to run alone:** mapping the room (explore,
  as now) and going to look at candidates (this feature).
- **Both at once is also a mode:** while the room is being mapped, the
  robot may break off to look at a candidate and then go on mapping.
- Read here as: "discovery, which finds the edges of the room" is the
  exploration that makes the map. To confirm with the user.

Running both at once needs a rule for which gets the robot next, since
only one can drive. TF09.1 settles it.

## Open questions, for the user

- **How many looks** before a candidate is dropped, and from how many
  sides.
- **A budget:** a room gives 30 to 80 candidates. Nearest first, and a
  limit on time or count.

## Known risks

- **More driving** for every run.
- **Close to furniture,** a spot 1 m away on open floor may not exist.
- **The colour picture is narrow** (43 degrees): a thing must be near the
  middle of the view, so the robot has to face it well.
- **The measure in the first check comes from routes nobody planned;**
  a planned close look may do better or worse.

## The spec

`spec.md` has explore and go-to, and names the Discovery phase as later.
This feature adds a behaviour; a task step updates the spec if it is
built.

## Out of scope

- The view score itself (dome_semantic F43).
- Naming (dome_semantic TF39.13).
- Changing frontier exploration (dome_nav).

## How to Demo

**Setup**: base and exploration up on the robot with discovery running;
a room with six placed objects and its usual furniture.

**Steps**:
1. Start a discovery run with close looks on.
2. Watch the robot, after or while exploring, drive up to candidates and
   face each.
3. Open the run's catalogue and its record of looks.

**Expected output**: each placed object was visited or already well seen,
is kept, and is named from a close view; chair legs and fragments the
robot looked at closely are dropped; the record lists each look and what
it decided.

## Process Gate

After creating this feature file and the corresponding task file, **stop and present the plan to the user**. Do not write any code or content until the user gives explicit approval to proceed.
