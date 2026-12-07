# rtl

Functional Verilog models, one per cell in `design/cells.json` (40 files,
`s5l_<family>_<drive>.v`). Generated, never hand-edited; no timing, no power
pins.

    python3 rtl/gen_models.py            # regenerate rtl/*.v from the catalog
    python3 rtl/gen_models.py --check    # exit 1 if any model is missing, stale or stray

Run the generator unit tests and the exhaustive functional check from the repo root:

    python3 -m unittest rtl/tests/test_gen_models.py
    python3 verification/functional/test_arcs.py

The functional check uses Icarus Verilog (`iverilog` and `vvp` from the distro)
to simulate all models in one testbench. For each output on every input vector,
it checks the simulated value against both the arc evaluator and a Python
evaluation of the raw catalog expression. CI runs this check as part of
`npm run check:design-rtl`.
