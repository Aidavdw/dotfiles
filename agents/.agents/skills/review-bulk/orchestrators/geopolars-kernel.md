# geopolars-kernel

Review one kernel of `geopolars-compute`.
The scope the user names is a module in `geopolars-compute/src`, or an expression.

## Steps

1. **Find the checkout.** It is the root of the repository you are in.
   The user has several checkouts, so never assume a fixed path.
   Start `make test` there in the background now. The reviewers run code, so they wait for it.

2. **Find the kernel.** For an expression, find the kernel module(s) it calls.
   Ask when it is ambiguous.
   Done when you have the path of every kernel module in scope: that is the `Scope` of every reviewer.

3. **Classify each kernel by its path**, without reading it:
   - **Native**: in `geopolars-compute/src/native`.
   - **GEOS**: in `geopolars-compute/src/geos`.
   - **PROJ**: `proj.rs`.

   Leave `rsgeo` alone: it is not in use, and not reviewed.
   An expression with both a native and a GEOS kernel gets the reviewers and authority of both kinds.
   Add the fact `"Kind": "<kind> (<path>)"` to the merged report, one per kernel.

4. **Wait for the build.** If `make test` fails, stop: tell the user why, and send no reviewers.

5. **Pick the reviewers** for the kinds in scope:

   | Reviewer | Native | GEOS | PROJ |
   |---|---|---|---|
   | `geopolars-kernel-pattern` | yes | yes | yes |
   | `helpers` | yes | yes | yes |
   | `performance` | yes | yes | yes |
   | `geopolars-api-args` | yes | yes | yes |
   | `geopolars-missing-values` | yes | yes | yes |
   | `geopolars-geos` | yes | yes | no |

   Brief each with its `Authority` and `Context` below.

## Authority

The guides are in `docs/source/geo/development/`:
`kernel-implementation-guide.md` (*general*), `native-kernel-implementation-guide.md` (*native*),
and `geos-kernel-implementation-guide.md` (*GEOS*).
Give a reviewer the sections of the native or GEOS guide only for kernels of that kind.
PROJ kernels get the native guide's sections.

Every reviewer gets the general guide's "The target, and legacy names" first, with this `Context`:
"The code may still use the legacy names. They are not findings in themselves, except for `geopolars-api-args`."

| Reviewer | Authority |
|---|---|
| `geopolars-kernel-pattern` | general: "The entry point" (with "Work on the arrays, not on single items"), "Dispatch" (with "Const or runtime branching"), "Trimmed and untrimmed views", "Backends". native: "Shapes", "Points and nested kinds". GEOS: "Shapes", "One container for GEOS geometries". |
| `helpers` | general: "Helpers". |
| `performance` | general: "Passes and allocation". native: "Vectorising simple kernels". |
| `geopolars-api-args` | `geopolars/docs/source/reference/common_arguments.rst`, all of it. |
| `geopolars-missing-values` | general: "Valid input" (with "NaN, infinity and empties"), "Nulls", "Errors", "MaskedParts". native: "`early_coord_check`". GEOS: "Trivial rows never reach GEOS", "Coordinate checks and GEOS errors". Also `geopolars/docs/source/reference/common_arguments.rst`, `docs/source/geo/concepts/validity.md` and `docs/source/geo/development/tier-per-expression.md`, all of them. |
| `geopolars-geos` | GEOS: "Orientation of new rings". |

## Context

- `helpers`:
  - Search `geopolars-compute` and `geopolars-views`.
  - Shared helpers go in `geopolars-compute/src/utils`.
  - Known shared helpers: `per_row.rs`, `row_or_null` in `error.rs`, `native/coordinate_selection.rs`, and `GeosRow` in `geos/mod.rs`.
  - The siblings are the kernel modules.
    An import of another kernel's main thing, as "Helpers" in the general guide defines it, is fine: do not report it.
    Calling another kernel as a whole (e.g. `add_parts` using the `is_empty` kernels) is fine too,
    unless it pays for a whole pass to get a small piece of it.
- `performance`: whether a computation is harmless under a null is for `geopolars-missing-values`.
