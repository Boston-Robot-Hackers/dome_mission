# TF09 results: go and look closer at uncertain candidates

## TF09.0 — Do close views settle it? From the recordings (2026-12-28)

**Data:** the user's labels of dome_semantic TF43.2: 344 views of 121
tracked candidates in `room2` and `hard01`, three views each (nearest,
middle, farthest that the colour picture shows), each labelled *object* or
*not* by eye. Nobody planned these routes: the robot was exploring.

### By view: the nearer, the more often an object

| Range of the view | Called an object |
|---|---|
| under 0.75 m | 14 of 27 |
| 0.75 to 1 m | 5 of 26 |
| 1 to 1.25 m | 8 of 43 |
| 1.25 to 1.5 m | 7 of 57 |
| 1.5 to 2 m | 8 of 181 |
| beyond 2 m | 0 of 10 |

### By tracked candidate, on its nearest view

| Nearest view | Tracked | With any *object* view | Nearest view is *object* |
|---|---|---|---|
| within 1 m | 36 | 14 | 12 |
| 1 to 1.5 m | 54 | 7 | 3 |
| only beyond 1.5 m | 31 | 1 | 1 |

Of the 22 tracked candidates with an *object* view, the nearest view is
one in 16, the farthest in 9.

### By what the thing is

For the 42 tracked candidates whose identity was written down earlier
(dome_semantic `process/07-runs/tf42-field/key.csv`):

| | Seen within 1 m | Nearest view called an object |
|---|---|---|
| Things the user placed | 10 | **8** |
| Furniture and fragments (rug edge, metal chair, brass leg, column, desk) | 5 | **0** |

- **The two placed things not passed up close:** the white box of `room2`
  at 0.68 m (tile 107, which may be a slip in the clicking; asked), and
  the tape dispenser at 0.72 m, called an object in its two farther
  views.
- **Placed things never seen within 1 m:** two. A can (nearest 1.34 m,
  called an object there) and a white box (nearest 1.62 m, never called
  one).
- **Furniture and fragments seen only from farther off:** 25, of which 2
  have a stray *object* view (a track that mixed two things).

### What it says

- **A close view separates.** Within 1 m, 8 of 10 placed things pass and
  none of 5 pieces of furniture does.
- **Most candidates never got one:** 85 of 121 were never seen within
  1 m. That is the gap the feature would close.
- **"Under 0.75 m" is better than "about 1 m":** half the views there are
  objects, against a fifth between 0.75 and 1 m. The standing distance
  should be nearer than the feature guessed.

### Limits

- **Small numbers:** 10 and 5.
- **Three views a candidate,** not every view.
- **These are the user's eye,** not the classifier. The classifier finds
  two thirds of what the eye does (dome_semantic TF43.3).
- A track mixes views of different things; identity is known for 42 of
  the 121.
