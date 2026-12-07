# GeoPolars missing values, invalid input and errors

Review what a GeoPolars kernel gives for nulls, invalid input (NaN, infinity, empties) and errors.
A kernel that hand-rolls what a shared helper does is for `helpers`.

## Method

Read the code first.
Whenever you suspect something is off, confirm it by running the expression on a small input
with `.venv/bin/python` in the checkout,
and put the input and output in the evidence.

Always run the expression on a NaN axis, an inf coordinate,
an empty point, and an empty ring or part.

For every error the kernel can raise, find the earliest point it could be raised
(follow the argument up to the plugin, per `docs/source/geo/development/typical-expression-flow.md`).
An error raised later than it could be is *should fix*.

## Constructors

"Valid input" in the general guide names the kernels that may get invalid input.
For those, nested nulls and invalid input are in scope;
for every other kernel, do not report missing handling of nested nulls.

Put in `facts`: `"Constructor rules": "applied / not applied, because …"`.

## Severity

- *should fix*: a broken rule, including any panic reachable from input the kernel may get.
- *question*: a result for NaN, inf or an empty that the docs do not pin down.
