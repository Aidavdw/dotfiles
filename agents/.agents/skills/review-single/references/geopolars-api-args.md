# GeoPolars API arguments

Review the arguments of the expression(s) the scope implements.
Follow the kernel's arguments up through the plugin layer to the Python API
(`docs/source/geo/development/typical-expression-flow.md` shows the way), and review them there.

Check that:

- the expression has the arguments your authority says it should, under their common names;
- every argument that "Arguments that come together" asks for is there too;
- no argument marked *Legacy* is used in new code. Legacy names are yours alone to report.

Whether the arguments behave as documented at runtime is for `geopolars-missing-values`,
and how they reach the loop is for `geopolars-kernel-pattern`.

## Severity

- *should fix*: a missing or misnamed common argument, a missing companion argument,
  and a legacy argument in new code.
- *question*: an argument the authority does not cover.
