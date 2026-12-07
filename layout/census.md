# SG13CMOS5L layout placement census

On 2026-12-07, upstream `2AMLogic/sg13g2-stdcells` commit
`b1773cd40f95d546ceae380941e9e4b0b9ff1a46` generated GDS for **6 of 40**
catalog cells on the 3360 nm row (420 nm pitch, one Metal1 channel track).
The other 34 exited with a placement error. T1 item 2 remains `unmet`.

The layout generator in `reuse.lock.json` is at this commit. The netlist
generator is pinned separately at `73c8294be16a063d9c79de6ecd2c9d63b65bed63`.
Using the newer netlist generator would change transistor finger counts
in 24 committed SPICE netlists and invalidate the electrical identities
in the TT, corners and corner-states simulation reports. Both combinations
place exactly the same cells and produce byte-identical GDS for each.
The tables report the full upstream run first, followed by the differences
when reproducing from the vendored files.

## Reproduce the census

Run from the repository root with Python 3 and jq. Each invocation uses
the same process and layout rules and a single cell from the full design
catalog. Separate output directories preserve each successful stream.

```bash
(
set -euo pipefail
probe=$(mktemp -d)
trap 'rm -rf "$probe"' EXIT
git init -q "$probe/upstream"
git -C "$probe/upstream" fetch -q --depth 1 https://github.com/2AMLogic/sg13g2-stdcells.git \
    b1773cd40f95d546ceae380941e9e4b0b9ff1a46
git -C "$probe/upstream" checkout -q --detach FETCH_HEAD

for run in upstream vendored; do
    case "$run" in
        upstream) gen="$probe/upstream/layout/gen_layouts.py" ;;
        vendored) gen=layout/vendor/sg13g2-stdcells/layout/gen_layouts.py ;;
    esac
    jq -r '.cells[].name' design/cells.json | while read -r cell; do
        dir="$probe/$run-results/$cell"
        mkdir -p "$dir"
        jq --arg cell "$cell" --slurpfile catalog design/cells.json \
            '.cells = [$catalog[0].cells[] | select(.name == $cell)]' \
            layout/sg13cmos5l-cells.config.json > "$dir/config.json"
        rc=0
        python3 -I "$gen" --config "$dir/config.json" --out "$dir/gds" \
            > "$dir/stdout" 2> "$dir/stderr" || rc=$?
        echo "$rc" > "$dir/exit"
        printf '%s %s %s %s\n' "$run" "$cell" "$rc" "$(cat "$dir/stderr")"
        if [ "$rc" -eq 0 ]; then
            cmp "$dir/gds/$cell.gds" "layout/gds/$cell.gds"
        elif [ "$rc" -ne 3 ]; then
            exit "$rc"
        fi
    done
done
)
```

## Placed (6)

The generator returned exit 0 for `s5l_buf_1`, `s5l_buf_2`, `s5l_buf_4`, `s5l_inv_1`, `s5l_inv_2`, `s5l_inv_4`.

## Channel track count (25)

| Failed cell | Exit | Generator stderr |
|---|---:|---|
| `s5l_a21o_1` | 3 | `gen_layouts: cannot place: cell 's5l_a21o_1': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1` |
| `s5l_a21o_2` | 3 | `gen_layouts: cannot place: cell 's5l_a21o_2': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1` |
| `s5l_a21oi_1` | 3 | `gen_layouts: cannot place: cell 's5l_a21oi_1': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1` |
| `s5l_a21oi_2` | 3 | `gen_layouts: cannot place: cell 's5l_a21oi_2': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1` |
| `s5l_a22oi_1` | 3 | `gen_layouts: cannot place: cell 's5l_a22oi_1': nets ['Y', 'n1', 'n2', 'n3'] need 4 channel tracks, config allows 1` |
| `s5l_a221oi_1` | 3 | `gen_layouts: cannot place: cell 's5l_a221oi_1': nets ['Y', 'n1', 'n2', 'n3', 'n4'] need 5 channel tracks, config allows 1` |
| `s5l_and2_1` | 3 | `gen_layouts: cannot place: cell 's5l_and2_1': nets ['n1', 'X_i'] need 2 channel tracks, config allows 1` |
| `s5l_and2_2` | 3 | `gen_layouts: cannot place: cell 's5l_and2_2': nets ['n1', 'X_i'] need 2 channel tracks, config allows 1` |
| `s5l_and3_1` | 3 | `gen_layouts: cannot place: cell 's5l_and3_1': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1` |
| `s5l_and3_2` | 3 | `gen_layouts: cannot place: cell 's5l_and3_2': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1` |
| `s5l_nand2_1` | 3 | `gen_layouts: cannot place: cell 's5l_nand2_1': nets ['Y', 'n1'] need 2 channel tracks, config allows 1` |
| `s5l_nand2_2` | 3 | `gen_layouts: cannot place: cell 's5l_nand2_2': nets ['Y', 'n1'] need 2 channel tracks, config allows 1` |
| `s5l_nand2b_1` | 3 | `gen_layouts: cannot place: cell 's5l_nand2b_1': nets ['Y', 'n1', 'A_N_b'] need 3 channel tracks, config allows 1` |
| `s5l_nand3_1` | 3 | `gen_layouts: cannot place: cell 's5l_nand3_1': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1` |
| `s5l_nand3b_1` | 3 | `gen_layouts: cannot place: cell 's5l_nand3b_1': nets ['Y', 'n1', 'n2', 'A_N_b'] need 4 channel tracks, config allows 1` |
| `s5l_nor2_1` | 3 | `gen_layouts: cannot place: cell 's5l_nor2_1': nets ['Y', 'n1'] need 2 channel tracks, config allows 1` |
| `s5l_nor2_2` | 3 | `gen_layouts: cannot place: cell 's5l_nor2_2': nets ['Y', 'n1'] need 2 channel tracks, config allows 1` |
| `s5l_nor2b_1` | 3 | `gen_layouts: cannot place: cell 's5l_nor2b_1': nets ['Y', 'n1', 'B_N_b'] need 3 channel tracks, config allows 1` |
| `s5l_nor3_1` | 3 | `gen_layouts: cannot place: cell 's5l_nor3_1': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1` |
| `s5l_nor3_2` | 3 | `gen_layouts: cannot place: cell 's5l_nor3_2': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1` |
| `s5l_o21ai_1` | 3 | `gen_layouts: cannot place: cell 's5l_o21ai_1': nets ['Y', 'n1', 'n2'] need 3 channel tracks, config allows 1` |
| `s5l_or2_1` | 3 | `gen_layouts: cannot place: cell 's5l_or2_1': nets ['n1', 'X_i'] need 2 channel tracks, config allows 1` |
| `s5l_or2_2` | 3 | `gen_layouts: cannot place: cell 's5l_or2_2': nets ['n1', 'X_i'] need 2 channel tracks, config allows 1` |
| `s5l_or3_1` | 3 | `gen_layouts: cannot place: cell 's5l_or3_1': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1` |
| `s5l_or3_2` | 3 | `gen_layouts: cannot place: cell 's5l_or3_2': nets ['n1', 'n2', 'X_i'] need 3 channel tracks, config allows 1` |

## Diffusion height for a contact (5)

| Failed cell | Exit | Generator stderr |
|---|---:|---|
| `s5l_and4_1` | 3 | `gen_layouts: cannot place: cell 's5l_and4_1': diffusion 280 nm tall is too short for a contact: PMOS on gate A (4 fingers of 280 nm)` |
| `s5l_mux4_1` | 3 | `gen_layouts: cannot place: cell 's5l_mux4_1': diffusion 185 nm tall is too short for a contact: NMOS on gate S0 (4 fingers of 185 nm)` |
| `s5l_nand4_1` | 3 | `gen_layouts: cannot place: cell 's5l_nand4_1': diffusion 280 nm tall is too short for a contact: PMOS on gate A (4 fingers of 280 nm)` |
| `s5l_nor4_1` | 3 | `gen_layouts: cannot place: cell 's5l_nor4_1': diffusion 185 nm tall is too short for a contact: NMOS on gate A (4 fingers of 185 nm)` |
| `s5l_or4_1` | 3 | `gen_layouts: cannot place: cell 's5l_or4_1': diffusion 185 nm tall is too short for a contact: NMOS on gate A (4 fingers of 185 nm)` |

## Routing a gate shared by two devices (3)

| Failed cell | Exit | Generator stderr |
|---|---:|---|
| `s5l_mux2_2` | 3 | `gen_layouts: cannot place: cell 's5l_mux2_2': gate net S drives the columns of two different devices; joining them needs more routing than one track model` |
| `s5l_xnor2_1` | 3 | `gen_layouts: cannot place: cell 's5l_xnor2_1': gate net A drives the columns of two different devices; joining them needs more routing than one track model` |
| `s5l_xor2_1` | 3 | `gen_layouts: cannot place: cell 's5l_xor2_1': gate net A drives the columns of two different devices; joining them needs more routing than one track model` |

## N-well notch spacing (1)

| Failed cell | Exit | Generator stderr |
|---|---:|---|
| `s5l_mux2_1` | 3 | `gen_layouts: cannot place: cell 's5l_mux2_1': PMOS strip height profile [1120, 1120, 1120, 1120, 1120, 1120, 560, 560, 1120, 1120, 1120] nm notches over columns 6..7, leaving an opening of 550 nm in nwell between the taller runs, under the 620 nm nwell.space minimum (space-or-notch rule); the short device is PMOS on gate S (2 fingers of 560 nm)` |

## Vendored pair

With the netlist generator at `73c8294b`, 29 cells exceed the channel
track count and five need routing for a gate shared by multiple devices.
The following seven diagnostics change. All other rows above reproduce
verbatim, including their exit codes.

| Failed cell | Exit | Gap | Generator stderr |
|---|---:|---|---|
| `s5l_and4_1` | 3 | Channel track count | `gen_layouts: cannot place: cell 's5l_and4_1': nets ['n1', 'n2', 'n3', 'X_i'] need 4 channel tracks, config allows 1` |
| `s5l_mux2_1` | 3 | Shared gate routing | `gen_layouts: cannot place: cell 's5l_mux2_1': gate net S drives the columns of two different devices; joining them needs more routing than one track model` |
| `s5l_mux4_1` | 3 | Shared gate routing | `gen_layouts: cannot place: cell 's5l_mux4_1': gate net S0 drives the columns of two different devices; joining them needs more routing than one track model` |
| `s5l_nand4_1` | 3 | Channel track count | `gen_layouts: cannot place: cell 's5l_nand4_1': nets ['Y', 'n1', 'n2', 'n3'] need 4 channel tracks, config allows 1` |
| `s5l_nor4_1` | 3 | Channel track count | `gen_layouts: cannot place: cell 's5l_nor4_1': nets ['Y', 'n1', 'n2', 'n3'] need 4 channel tracks, config allows 1` |
| `s5l_or4_1` | 3 | Channel track count | `gen_layouts: cannot place: cell 's5l_or4_1': nets ['n1', 'n2', 'n3', 'X_i'] need 4 channel tracks, config allows 1` |
| `s5l_xnor2_1` | 3 | Shared gate routing | `gen_layouts: cannot place: cell 's5l_xnor2_1': gate net B drives the columns of two different devices; joining them needs more routing than one track model` |
