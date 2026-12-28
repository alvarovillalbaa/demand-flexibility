# Joint recorded peak floor for the remaining EV comparison

The [first peak study](../ev-hourly-peak-v1/README.md) left one
alternative hour open on the signed net power boundary. That
calculation retained the same opening and retention domain in
each comparison. The recorded hour that can bound the remaining
alternative state changes with the realized history.

Let (A, B) be the two states at the pending hour. The
convex hull of all endpoint trajectories contains the state
pair for every admitted coefficient and common opening.
Conditioned on B, take the smallest admissible next recorded
state and continue with the same rule. Each update is monotone
in the incoming state and affine in the coefficient. The
resulting trajectory gives the minimum attainable state at
every later hour simultaneously. Its largest value, including
B, is a floor for the recorded peak of the whole day.

Each future minimum is a concave piecewise-affine function of
B. On a subinterval where all are affine and their order is
fixed, the recorded floor has one affine expression. Intersect
the reachable polygon with each such interval and maximize
A minus that expression on the clipped polygon. This gives
a ceiling on the alternative hour's contribution to the
daily peak difference. The first study already provides a
ceiling for the other 24 hours on the original opening cover.

The audit checks every polygon halfspace by propagating the
largest possible scalar combination of the two heat paths.
It checks each recorded floor chord from the two endpoints
of its interval. The chord lies below the minimum state at
its assigned recorded hour by concavity. It then independently
checks the ceiling over the clipped halfspaces.

```sh
python3.12 -B -m unittest discover -s tests
python3.12 -B run_floor.py replay --freeze-sha256 <pin>
python3.12 -B audit_floor.py --freeze-sha256 <pin> --study-sha256 <pin>
```

This is an exact enclosure under the inherited thermal proxy
and the same 0.625–0.875 hourly retention sensitivity band.
