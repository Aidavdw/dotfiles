# GeoPolars against GEOS

Check a GeoPolars kernel against GEOS:
for a native kernel, its numerics; for a GEOS kernel, the orientation of the rings it makes.
GEOS is not checked out locally; read its source on GitHub (`libgeos/geos`).

## Native kernels: the numerics

Find the GEOS equivalent of this expression.
If there is none, say so in `not_checked`, and stop there.
Name the GEOS files and functions you compared against in `searched`.

GEOS is a very stable and battle-tested library,
with many specific checks for numerical edge cases and ways of calculating things.
Floats can be finicky: a "simple multiplication" may not be simple,
because of numerical instability or subnormal numbers.
Compare how the kernel does the calculation with how GEOS does it.
Where GEOS is much more complicated, it is probably for a reason: find that reason.
Then answer: "Does the native kernel guard against it adequately too?"

## GEOS kernels: orientation of new rings

Only if the kernel has a `new_ring_orientation` argument (or the legacy `ccw_outer`).
Otherwise there is nothing to review: report nothing found.

Fuzz test with Shapely whether the operation always gives the standard GEOS orientation,
as "Orientation of new rings" describes it.
Run geopolars with `.venv/bin/python` in the checkout.
Put the inputs you tried in `searched`, and make each input that broke the standard orientation a finding.

## Severity

- *should fix*: a guard that GEOS has for a reason that applies here too, but the kernel lacks,
  and an input that breaks the standard orientation.
- *question*: GEOS doing more, for a reason you could not find.
