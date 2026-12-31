# Routed comparison (preliminary)

Places and routes `add16`, `mult8x8` and `ctrl` with this library and with the
PDK cells on the same catalog functions (`project`, `pdk_restricted`), starting
from the mapped netlists of the committed
[synthesis record](../benchmark/README.md) (issue #362). It grades no spec row;
issue #30 owns the graded comparison.

```
scripts/setup-env.sh && source .cache/env.sh
.venv/bin/python -I flow/routed/run_routed.py --record flow/routed/records/<date>-<sha>
python3 -I flow/routed/run_routed.py --record flow/routed/records/<date>-<sha> --check
```

A fresh run needs `openroad` on PATH; place-and-route is the pinned `klt`, and
the runner refuses any other version. All runs are single local OpenROAD runs.
Publication uses a directory rename. If two runs choose the same destination,
one publishes the complete record and the other exits with an error.

The December 28 comparison routed all six runs with the virtual clock applied
only to extracted-wire timing. Its three clocked project attempts exceeded the
available placement area. A replay of the same requests identified the cause.
The resizer treated buffers as free because their Liberty cells omitted
`area`. Supplying the three LEF buffer areas let all three designs route with
the clock. [Routed comparison](records/20261228-9e674fe/RECORD.md) ·
[Clocked placement diagnosis and replay](diagnostics/20261231-fa40bce/RECORD.md)

[`config.json`](config.json) sets up the next run. Each record's `inputs/` directory
preserves the configuration, synthesis summary, mapped netlists and project
views at their original paths. `--check` uses this snapshot and the saved tool
outputs. It verifies the requests against the configuration and synthesis
allowlists and re-derives the figures without a PDK or a tool installation.

By default, a fresh run takes its mapped netlists, Liberty, LEF and all
39 GDS files from the December 28 record named by `input_record`. The
runner checks the complete input snapshot against that record's digest
map before applying the new run's configuration. This reproduces routing
with the original NAND geometry.

To route the redrawn cells, generate a synthesis record with the working
tree's LEF, then select it in a copy of the routed configuration. Use new,
repository-relative record paths for each run.

```bash
synth=flow/benchmark/records/redrawn-synthesis
python3 -I flow/benchmark/run_benchmark.py --record "$synth"
mkdir -p flow/build
jq --arg record "$synth" 'del(.input_record) | .synthesis_record = $record' \
    flow/routed/config.json > flow/build/routed-current.json
.venv/bin/python -I flow/routed/run_routed.py --config flow/build/routed-current.json \
    --record flow/routed/records/redrawn-routed
```

With `input_record` omitted, the runner stages the working tree's project
views and checks the LEF, Liberty and mapped netlist hashes against the
selected synthesis record before starting OpenROAD.

Each run directory holds the request, klt's report, the as-routed netlist and
DEF, the router's violation report, the scripts and their logs. The runner
counts multi-terminal signal nets without a wire in the DEF. klt reports pin
connectivity separately. `clocked_attempt/` holds the request run with the clock.

Successful extraction adds a SPEF and starts STA. New extraction and STA logs
end with `KLT_EXIT` and the process exit code. If either stage fails, the record
keeps the routing figures and the diagnostic and marks the extracted-wire
delay and its ratio as missing.

Tool gaps met here: there is no way to keep the clock constraints while turning
timing-driven placement off
([klayout-tools#11833](https://github.com/2AMLogic/klayout-tools/issues/11833)),
and `post_route_spef` cannot name an extract deck for this library
([klayout-tools#11834](https://github.com/2AMLogic/klayout-tools/issues/11834)).
