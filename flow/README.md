# flow

Synthesis-stage benchmark against the PDK's `sg13cmos5l_stdcell`: Yosys + ABC
mapping, Yosys equivalence proofs and OpenROAD (OpenSTA) timing, with
append-only records under `flow/benchmark/records/`. See
[`benchmark/README.md`](benchmark/README.md). `flow/build/` is scratch and is
gitignored.

The routed comparison through the PDK's LibreLane configuration (item 8,
issue #30) will live here too.
