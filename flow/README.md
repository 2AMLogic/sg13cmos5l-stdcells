# flow

Synthesis-stage benchmark against the PDK's `sg13cmos5l_stdcell`: Yosys + ABC
mapping, Yosys equivalence proofs and OpenROAD (OpenSTA) timing, with
append-only records under `flow/benchmark/records/`. See
[`benchmark/README.md`](benchmark/README.md). `flow/build/` is scratch and is
gitignored.

A preliminary routed comparison of the same designs through the pinned
`klt place-and-route` is in [`routed/`](routed/README.md) (issue #362). The
graded routed comparison (item 8, issue #30) will live here too.
