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
An existing record is never overwritten. `--check` needs no tools.

The record to read is [`records/20261228-9e674fe/`](records/20261228-9e674fe/RECORD.md):
all six runs route, with the clock applied to extracted-wire timing but not
given to place-and-route (with it, the three `project` runs fail in placement).

[`config.json`](config.json) holds every setting. Each run directory holds the
request, klt's report, the as-routed netlist and DEF, the router's violation
report, the extracted SPEF, the scripts and their logs; `clocked_attempt/`
holds the same request run with the clock.

Tool gaps met here: there is no way to keep the clock constraints while turning
timing-driven placement off
([klayout-tools#11833](https://github.com/2AMLogic/klayout-tools/issues/11833)),
and `post_route_spef` cannot name an extract deck for this library
([klayout-tools#11834](https://github.com/2AMLogic/klayout-tools/issues/11834)).
