# Thermal recovery during two missing stock readings

The [one-loss calculation](../thermal-recovery-unannounced-reading-v1/README.md)
leaves each fresh command viable if the next reading is
absent. Extend that rule to two possible absences. Compare a
single burst of length one or two with losses that may be
separated by restored readings. In both cases the first
absence is learned at the time of the expected sample.

Once stock is known, plan up to three successive commands.
The prefixes correspond to all possible times of the next
available sample. That sample may be on time, after one
absent reading, or after two. In the separated-loss case,
a sample after one absence returns to the one-loss reserve
policy. In the burst case a resumed sample ends the only
allowed burst.

Let retention be `r`, opening stock `x` and command
increment at offset `j` be `u_j`. In the normalized
coordinates `a_j=u_j/r^(j+1)`, the no-clip prefix stock
after `d` hours is `r^d*(x + sum(a_j))`. The no-clip
path sets the upper constraint. Clipping weakly reduces stock
and uses a restriction, leaving a wider continuation band.

For each subset of clipped hours, replace the corresponding
command terms by their baseline-limited increments. Enforce
the lower continuation bound with a restriction deducted
for every replaced term. These linear rows are sufficient
because the physical clipped result is the minimum over the
possible replacements. They are necessary by choosing a
restriction at each replaced hour. Any additional restrictions
that did not saturate a request leave the same stock and a
weaker continuation requirement. All prefix constraints apply
to the same blind commands. Eliminate those commands to find
the exact opening-stock interval. Recover a feasible command
vector by back substitution.

When observations resume, enumerate the clip histories within
the small blind block. Use the largest remaining count among
histories consistent with the new stock. The audit derives the
prefix constraints through explicit branches of every local
minimum, changes the command elimination order, and checks
the retained commands and original thermal plant independently.
