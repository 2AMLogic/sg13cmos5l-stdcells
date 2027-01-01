# Work Log

Chronological record of merged PRs and closed issues, newest first.
Maintained by the Guide triage role.

## Archives

- [2026-11](work_log/WORK_LOG_2026-11.md)
- [2026-10](work_log/WORK_LOG_2026-10.md)

## Entries

### 2027-01-01

- **PR #404**: Fill the empty sites of the routed blocks and verify the three blocks (#401)
- **PR #403**: fix(layout): move body ties off shared row rails
- **PR #400**: Verify the clocked routes: equivalence, pin connectivity, LVS and DRC
- **Issue #401** (closed): Decide how to fill empty sites and recheck the three clocked blocks after routing
- **Issue #399** (closed): Committed cells fail curated DRC when flipped rows share a rail
- **Issue #397** (closed): flow/routed: verify as-routed equivalence, GDS pin connectivity, and curated-deck DRC/LVS on the clocked designs

### 2026-12-31

- **PR #394**: feat(routed): publish clocked comparison with redrawn LEF placement areas
- **PR #391**: fix: explain clocked placement growth from missing Liberty buffer areas
- **PR #389**: Share the klt capability check between setup and layout runners
- **PR #388**: Use the shared Liberty parser in the mux-tree functional check
- **PR #387**: Share the rail-based row writer across layout censuses
- **PR #386**: Share mux study request data before rendering
- **PR #385**: Refresh the T1 roadmap for the 39-cell layout and NAND resize
- **Issue #393** (closed): flow/routed: stamp LEF placement areas into staged project Liberty and record clocked redrawn-LEF routed comparison
- **Issue #390** (closed): Find why clocked place-and-route fails placement on the project library (DPL-0038) and record the cause
- **Issue #357** (closed): Share the klt capability check between setup and layout runners
- **Issue #379** (closed): Use the shared Liberty parser in the mux-tree functional check
- **Issue #375** (closed): Share the rail-based row writer across layout censuses
- **Issue #382** (closed): Share mux characterization request data before rendering
- **Issue #384** (closed): Bring ROADMAP.md up to date: 0008 accepted, upstream channel-track issue closed, 39 of 40 cells on main

### 2026-12-30

- **PR #378**: flow/benchmark: add seeded-vector switching energy and record the redrawn-LEF comparison
- **PR #380**: sim/characterize: 2x-output mux-tree study harness (#377, characterization pending)
- **Issue #376** (closed): flow/benchmark: re-pin run_benchmark.py for seeded-vector switching energy and record redrawn-LEF comparison

### 2026-12-29

- **PR #373**: spec: amend decision record 0002 for the three resized cells' output PMOS sizing
- **PR #374**: chore(loom): resync installed Loom to v0.20.203
- **PR #368**: Measure area and delay at smaller unit device widths (#359)
- **PR #372**: Redraw the three NAND cells with the 1680 nm output PMOS and re-run the physical checks
- **PR #369**: Simulate the mux-tree s5l_mux4_1 against the compound gate
- **PR #370**: Widen output PMOS of s5l_nand3_1/nand3b_1/nand4_1 to 1680n ng=2
- **PR #367**: Record maximal-deck DRC for 39 SG13CMOS5L cells and the abutted row
- **PR #366**: chore(loom): resync installed Loom to v0.20.200
- **PR #365**: Preliminary routed comparison of the three benchmark designs
- **Issue #359** (closed): Measure how much area smaller unit devices save, and what they cost in delay
- **Issue #222** (closed): Layout: re-fit s5l_nand3_1/s5l_nand3b_1/s5l_nand4_1 with the wider output PMOS and re-run DRC/LVS
- **Issue #360** (closed): Simulate the smaller mux-tree s5l_mux4_1 before the library adopts it
- **Issue #219** (closed): Generator: widen the output PMOS of s5l_nand3_1/s5l_nand3b_1/s5l_nand4_1 to 1680n ng=2 and regenerate the netlists
- **Issue #361** (closed): Run the PDK's maximal DRC deck on the 39 cells and the test row
- **Issue #362** (closed): Compare the three benchmark designs after routing, not only after synthesis

### 2026-12-28

- **PR #363**: chore(loom): resync installed Loom to v0.20.199
- **PR #358**: feat(flow): record the first synthesis-stage benchmark against sg13cmos5l_stdcell
- **PR #354**: fix(signoff): check functional reports against their archived netlists so #219 can land
- **PR #355**: feat(layout): first supply and body-tie ERC on the 39 cells and a row
- **PR #356**: chore(loom): resync installed Loom to v0.20.196
- **PR #353**: test(layout): record DRC and LVS for the four added cells and a 39-cell row
- **Issue #352** (closed): Build the synthesis benchmark flow and get a first area and delay comparison with the PDK library
- **Issue #349** (closed): Let signoff check old timing reports against the netlists they used, so the three resized cells can land
- **Issue #351** (closed): First supply and body-tie check on the 39 placed cells and an abutted row
- **Issue #350** (closed): Extend the DRC and LVS census to the four new cells and a 39-cell row

### 2026-12-27

- **PR #348**: chore(loom): resync installed Loom to v0.20.192
- **PR #346**: feat: generate four more SG13CMOS5L cell layouts

### 2026-12-26

- **PR #345**: chore(loom): resync installed Loom to v0.20.187
- **PR #344**: chore(loom): resync installed Loom to v0.20.186

### 2026-12-25

- **PR #343**: fix(ci): retry a transient download and name the remedy for a failed re-check
- **PR #342**: chore(loom): resync installed Loom to v0.20.184
- **Issue #341** (closed): test flake: cold_start fails on signoff via un-retried curl 503 fetching the pinned klayout-tools script
- **PR #339**: spec: mark decision record 0008 accepted (operator ruling 2026-12-25)
- **Issue #223** (closed): Amend decision record 0002 for the three resized cells' sizing departure from the PDK counterparts
- **PR #337**: test(layout): record DRC and LVS for 35 cells and an abutted row
- **PR #336**: feat(layout): generate LEF from GDS and check Metal1 pin access
- **PR #335**: Take check_signoff.sh's netlist-identity verdict from klt sim --check
- **Issue #331** (closed): Run a first DRC and LVS census over the 35 committed cell layouts
- **Issue #332** (closed): Generate LEF views for the placed cells and check the pin-access row on their drawn pins
- **Issue #327** (closed): Replace check_signoff.sh's copy of klt's netlist-identity code with klt sim --check

### 2026-12-24

- **PR #329**: chore(loom): resync installed Loom to v0.20.176

### 2026-12-23

- **PR #326**: feat(signoff): pin klt 0.10.9 and attest ci.yml by parsed YAML
- **Issue #190** (closed): "The signoff gate only re-hashes it" undersells the gate by one notch: it also derives the item-1 check list from the inventory
- **Issue #187** (closed): Any ci.yml edit stales the item-10 attestation envelope, costing a re-attestation commit per comment-only change

### 2026-12-22

- **PR #325**: docs: bring the roadmap's item-2 statements to the 35-of-40 census
- **Issue #324** (closed): ROADMAP item-2 row still reports 6 of 40 placed at the superseded b1773cd pin
- **PR #323**: docs: report the 35-of-40 layout census in the README status
- **Issue #322** (closed): Update the README layout count to match the 35-cell census and refresh item-10 evidence
- **PR #320**: chore(loom): resync installed Loom to v0.20.165
- **PR #318**: test(layout): remove two duplicate full-library GDS checks
- **Issue #317** (closed): Remove two redundant full-library GDS freshness tests
- **PR #316**: feat(layout): bump the generator pin and commit 35 placed cells
- **Issue #315** (closed): layout: bump the pinned generator, re-run the 40-cell census and commit the cells that now place
- **PR #314**: chore(loom): resync installed Loom to v0.20.164

### 2026-12-21

- **PR #313**: docs: refresh the roadmap to 2026-12-21
- **Issue #87** (closed): T1 item 5f: cite the three-corner report as item-5 evidence and regenerate the verdict of record

### 2026-12-17

- **PR #310**: Bump Repo Skills 0.26.1 -> 0.29.20

### 2026-12-16

- **PR #309**: chore(loom): resync installed Loom to v0.20.144

### 2026-12-13

- **PR #307**: chore(loom): resync installed Loom to v0.20.125

### 2026-12-08

- **PR #305**: chore(loom): resync installed Loom to v0.20.112

### 2026-12-07

- **PR #304**: chore(loom): resync installed Loom to v0.20.108
- **PR #302**: feat(signoff): cite item 6 as not_applicable via a spec Status line
- **PR #301**: refactor: delegate gen_models and gen_requests tails to the pinned engine's sync_outputs
- **PR #300**: fix(layout): resolve the selected layout cells from design/cells.json
- **PR #298**: chore(loom): resync installed Loom to v0.20.103
- **PR #297**: feat(layout): generate six inverter and buffer layouts and record placement gaps
- **PR #296**: docs: correct two stale item-5 status statements under sim/
- **PR #295**: fix: run the layout GDS freshness gate in CI via check_design_rtl.sh
- **PR #294**: ci: run the validate gates through one npm chain instead of restating their bodies
- **PR #290**: refactor: drop the all-state arc checker's hidden single-state read
- **PR #289**: chore(loom): resync installed Loom to v0.20.101
- **PR #286**: ci: share the design-rtl command list between GitHub Actions and npm
- **PR #284**: refactor(setup-env): read the OSDI model list from sim/pdk.json
- **Issue #299** (closed): Resolve layout cell definitions from design/cells.json
- **Issue #293** (closed): rtl/gen_models.py and sim/characterize/gen_requests.py hand-copy the pinned engine's generator tail: delegate to sync_outputs as the netlist adapter does
- **Issue #292** (closed): The validate CI job restates six package.json gate bodies: run one npm chain so each body has one owner
- **Issue #291** (closed): CI never runs check:layout: fold the GDS freshness gate into scripts/check_design_rtl.sh and drop the npm-only entry
- **Issue #288** (closed): Remove the second single-state report read from the all-state checker
- **Issue #287** (closed): Remove two stale item-5 citation statements under sim/: the functional check against rtl/ exists and the manifest cites corners.report.json
- **Issue #283** (closed): Share the design-rtl command list between GitHub Actions and npm
- **Issue #282** (closed): Read the OSDI model list in setup-env.sh from sim/pdk.json instead of the hand copy (osdi.models is read by nothing)
- **Issue #28** (closed): T1 item 6 (Monte Carlo): bound not_applicable statement accounting for every ratified row

### 2026-12-06

- **Issue #280** (closed): Track the Loom release containing the installed migration test fix for #279

### 2026-12-05

- **PR #277**: chore(loom): resync installed Loom to v0.20.92
- **PR #275**: chore(loom): resync installed Loom to v0.20.87

### 2026-12-04

- **PR #274**: refactor: retire cocotb and check the catalog against Icarus directly
- **PR #272**: refactor: remove the unused vendored sim/harness, keep its pin
- **PR #268**: chore(loom): resync installed Loom to v0.20.84
- **Issue #134** (closed): Remove the cocotb RTL truth-table harness: test_arcs.py already checks every rtl model against the catalog through iverilog (356 checks, one build, no venv)
- **Issue #105** (closed): Remove or wire up the vendored sim/harness: 2,155 lines of Python with no experiment, no CI step, and no record

### 2026-12-03

- **PR #260**: chore(loom): resync installed Loom to v0.20.79
- **PR #265**: fix: decouple TT truth-table comparison from timing generation
- **PR #264**: test: run the stale-record control on a temporary copy of the record
- **PR #257**: chore(loom): resync installed Loom to v0.20.75
- **Issue #262** (closed): Remove the Liberty timing dependency from the standalone truth-table comparison
- **Issue #261** (closed): Use a temporary copy for the stale truth-table record control

### 2026-12-02

- **PR #249**: refactor: split the negative-control harness out of test_arcs.py into arc_controls.py
- **Issue #248** (closed): Split negative controls out of test_arcs.py and deduplicate the paired report controls

### 2026-12-01

- **PR #245**: test: add negative controls for check_report's single-state record
- **PR #243**: test: add a negative control for the rollup name-set assertion
- **PR #242**: refactor: share one report-shape check between both arc-sweep validators in test_arcs.py
- **PR #237**: chore(loom): resync installed Loom to v0.20.59
- **Issue #244** (closed): test_arcs.py: check_report (single-state record) has no negative controls at all — gutting its assertions leaves the suite green
- **Issue #241** (closed): test_arcs.py: the rollup name-set assertion has no negative control (gutting it leaves --negative-control at 0)
- **Issue #239** (closed): Deduplicate report-shape validation in test_arcs.py: check_report and check_state_report copy the same 4 checks, leaving corners.report.json outside --negative-control

### 2026-11-30

- **PR #232**: chore: resync installed Loom surfaces

### 2026-11-23

- **PR #228**: chore(signoff): drop vendored tiers doc and grade against pinned klt
- **Issue #117** (closed): Remove the vendored manifests/design-evidence-tiers.md: a second tiers-doc pin that has drifted from the copy the pinned klt ships (1,053 lines)

### 2026-11-22

- **PR #224**: spec: propose record 0008 closing the item-5 margin gap by widening the failing cells' PMOS pull-up
- **Issue #129** (closed): T1 item 5h: decide how item 5 reaches met (5 SS rise arcs exceed the ratified grid-validity bound)

### 2026-11-18

- **PR #216**: ci: add the merge_group trigger to the required-check workflow
- **Issue #215** (closed): Merge queue: add the merge_group trigger to the required-check workflow(s)

### 2026-11-17

- **PR #212**: chore(loom): resync installed Loom to v0.19.1306

### 2026-11-16

- **PR #206**: chore(loom): resync installed Loom to v0.19.1302
- **PR #203**: docs(layout): record klt 0.9.2 LVS match beside the 0.7.1.dev mismatch evidence
- **PR #199**: feat(sim): pin klt 0.9.2 with a decision record; regenerate the attest chain
- **Issue #201** (closed): layout/smoke LVS evidence records mismatch; LVS now matches at the 0.9.2 pin and klayout-tools#3831 is closed
- **Issue #109** (closed): Characterization records were produced with an unpinned host klt; align the klt pin via a decision record
- **PR #202**: docs: date-stamp the two present-tense pin claims in functional verification
- **Issue #200** (closed): verification/functional/README.md still calls klt 0.9.1 "the layout/toolchain.json pin"

### 2026-11-15

- **PR #197**: docs(spec): append addendum to record 0006 — row-fit rule is raised, not asserted
- **Issue #189** (closed): Decision record 0006 still describes the row-fit rule as an `assert` after #185 raised it
- **PR #195**: docs: describe roadmap gate as rejecting numbered or bulleted rows
- **Issue #194** (closed): ROADMAP.md's `## Now` prose says the gate rejects only numbered rows; it now rejects any list row
- **PR #193**: fix: make the ROADMAP ## Now gate reject bulleted rows; FAIL text matches
- **PR #191**: docs: make ROADMAP ## Now a WORK_PLAN.md pointer; gate rejects numbered rows
- **PR #185**: fix(design): raise the row-fit rule instead of asserting it, and pin it with tests
- **PR #184**: fix: keep work-item issue numbers out of ROADMAP.md ## Now
- **PR #181**: docs: narrow the item-1 inventory gate rationale to the inventory's uniqueness
- **Issue #192** (closed): check_roadmap_now.py says "no hand-written rows" but only rejects numbered ones
- **Issue #186** (closed): ROADMAP.md `## Now` rows describe work that is already merged
- **Issue #180** (closed): No gate catches a ROADMAP.md "Now" row that cites a closed issue
- **Issue #179** (closed): Row-fit invariant in design/gen_netlists.py is a bare assert: no test pins it, and python -O strips it silently
- **Issue #175** (closed): docs: "passes every other check" overstates the item-1 gate in two sites — gen_requests.py --check also catches a rename
- **PR #182**: test(signoff): make the netlist-identity self-test assertions able to fail
- **Issue #176** (closed): test_check_signoff.sh: three new netlist-identity assertions cannot fail (vacuous grep + cumulative clone state)
- **PR #168**: refactor(design): generate netlists with the pinned upstream generator
- **PR #178**: fix: anchor reuse-lock self-test oracle's lock read to repo root
- **PR #150**: docs: roadmap as of 2026-11-13
- **PR #171**: docs: update README status and repo layout to the committed records
- **PR #173**: gate: re-check functional records' netlist identities from the tree
- **Issue #165** (closed): Replace local design/gen_netlists.py with the pinned upstream generator (0003 follow-up): 40/40 netlist bodies already identical
- **Issue #172** (closed): test_check_reuse_lock.sh's lock-coverage assertion is cwd-dependent: a misplaced `cd $ROOT` sends the oracle's read to the caller's directory
- **Issue #152** (closed): README status and repo-layout block no longer match the committed records
- **Issue #170** (closed): Item-5 functional records' netlist_closure hashes no longer resolve to the tree (120 entries), and no gate notices
- **PR #174**: docs(design): motivate the item-1 inventory gate with the rename scenario
- **PR #164**: gate: verify reuse.lock.json sha256s, wire into check:ci and CI
- **PR #169**: package.json: remove dead worktree:return npm alias
- **PR #158**: test: add --negative-control to test_arcs.py and share gen_functional.trig_edge
- **PR #160**: build: point npm test at the full check:ci gate list; drop check:all and lint aliases
- **PR #161**: refactor: single-source the request PDK models/options block from sim/pdk.json
- **PR #163**: refactor: derive arcs() from arc_states() in gen_functional
- **PR #147**: feat(design): generate the item-1 attestation inventory from the cell catalog
- **Issue #149** (closed): design/gen_item1_inventory.py docstring states the added-cell premise PR #147 itself corrected
- **Issue #159** (closed): No gate verifies reuse.lock.json's vendored-file sha256s, so a local edit to a pinned file passes CI
- **Issue #166** (closed): package.json: `worktree:return` points at a script that does not exist
- **Issue #148** (closed): Commit the arc-state negative controls, and share one trigger-edge helper between the deck and its test
- **Issue #141** (closed): Realign the package.json entry points: npm test runs 1 of the 4 gates check:ci runs, and check:all is a bare alias
- **Issue #145** (closed): Deduplicate the PDK model/OSDI literals in the klt request generators
- **Issue #157** (closed): Derive arcs() from arc_states() in gen_functional.py: two enumerations of the same arc list, kept in step by assertion
- **Issue #144** (closed): Generate design/item1-inventory.json from design/cells.json: 960 of its 973 lines are two entries repeated 40x each
- **PR #162**: docs: correct test_setup_env.sh header's network claim
- **Issue #156** (closed): scripts/test_setup_env.sh's header says "No network", but its last two checks require one — and it is now a gated CI step

### 2026-11-14

- **PR #154**: feat: pin the origin layout generator and place s5l_inv_1 on the 3.36 um row
- **Issue #151** (closed): Pin the sg13g2-stdcells generators in reuse.lock.json and record a one-cell SG13CMOS5L layout probe
- **PR #136**: evidence: cite the three-corner report for T1 item 5 and regenerate the verdict
- **PR #130**: ci: gate the characterization self-tests, request freshness and the functional compare
- **Issue #116** (closed): Wire up or remove the self-tests and --check freshness modes that no gate runs (4 test files, 240 lines, absent from CI and check:ci)
- **PR #153**: docs: quote the evidence rows key in the item-5 grading recipe
- **Issue #142** (closed): verification/functional/README.md: the item-5 grading note's reproduction recipe is incomplete
- **PR #146**: feat: measure every propagating side-input state of every timing arc
- **Issue #124** (closed): Corner arc sweep measures one side-input state per arc; 30 of 106 arcs have more than one
- **PR #139**: feat: verify the functional record with compare.py --check instead of rewriting it
- **Issue #138** (closed): verification/functional: the gate rewrites the committed functional.tt.json instead of checking it
- **PR #140**: fix: derive the signoff gate's attestation re-checks from the manifest
- **Issue #133** (closed): Re-check the item-1 attestation envelope in check_signoff.sh: the one cited envelope no gate runs reports drifted at the klt pin
- **PR #127**: docs: state the five-corner batch run as recorded, not blocked
- **Issue #122** (closed): Remove the stale 'five-corner run blocked / batch not verified' statements that contradict the committed five-corner records

### 2026-11-13

- **PR #135**: fix: re-sync the item-9 attestation pins and gate the copy
- **Issue #131** (closed): Remove the drifted klt pin copy and stale 'blocked on the batch fleet' text from the item-9 attestation inventory
- **PR #132**: build: give cocotb one pin of record and install it in the bring-up venv
- **Issue #119** (closed): Unify the three .venv recipes and give cocotb one pin of record (npm run check:ci fails on a setup-env.sh checkout)
- **PR #128**: refactor: derive timing arcs with the shared Liberty-function parser
- **Issue #125** (closed): Remove the second cell-expression parser in gen_functional.py: use the shared gen_netlists parser (77 lines)
- **PR #123**: verify: record a limit-checked three-corner arc-delay sweep for T1 item 5
- **Issue #120** (closed): T1 item 5g: record a limit-checked corner-matrix klt sim report with a per-corner timing-margin measurement
- **PR #118**: feat(characterize): record the SS/1.08 V/125 C corner, all 40 cells
- **Issue #86** (closed): T1 item 5e: run klt characterize at SS/1.08 V/125 C (stretch) and commit the Liberty
- **PR #115**: fix(ci): validate every tracked JSON file, not five stale globs
- **Issue #114** (closed): Simplify check_json.py: replace the stale glob list with tracked files (gate parses 8 of 39 JSON evidence files)
- **PR #113**: build: read the signoff klt pin from layout/toolchain.json
- **Issue #112** (closed): Collapse the second klt pin: signoff tooling hardcodes klayout-tools 0.8.0 in four places while layout/toolchain.json pins 0.9.1
- **PR #111**: refactor(sim): retire test_pdk_models.py, point records at the klt flow
- **Issue #108** (closed): Remove design/tests/test_pdk_models.py: real-model truth tables are duplicated by the klt flow in verification/functional
- **PR #107**: feat(characterize): complete the FF corner with a split-grid s5l_mux4_1 record
- **Issue #85** (closed): T1 item 5d: run klt characterize at FF/1.32 V/-40 C (stretch) and commit the Liberty
- **PR #101**: docs(manifest): cite TT functional report as item-5 evidence, disclose FF/SS gaps
- **PR #100**: feat(characterize): record TT/1.20V/25C Liberty for all 40 cells
- **Issue #84** (closed): T1 item 5c: run klt characterize at TT/1.20 V/25 C for all 40 cells and commit the Liberty
- **PR #98**: feat(characterize): FF/1.32V/-40C Liberty for 39 of 40 cells, with coverage check

### 2026-11-12

- **PR #96**: Bump Repo Skills 0.25.10 -> 0.26.1
- **Issue #91** (closed): verification/functional README states ngspice 47 but record reports ngspice 46
- **PR #93**: docs(verification): state ngspice 46 for the TT functional record
- **PR #90**: feat(verification): bit-exact netlist-vs-RTL truth-table check for all 40 cells at TT
- **PR #89**: feat(sim): add per-point timing-margin metric computed from characterized .lib files
- **Issue #83** (closed): T1 item 5b: define and compute the per-point timing-margin metric
- **Issue #82** (closed): T1 item 5a: bit-exact functional check of the 40 cells against rtl/ models
- **PR #81**: feat(sim): generate per-corner klt characterize requests and record an nand2 TT probe
- **PR #78**: feat(sim): record five-corner DC batch run of the reference inverter
- **Issue #4** (closed): PDK and toolchain bring-up: pin SG13CMOS5L, commit an ngspice smoke run and a klt DRC/LVS smoke on a reference cell

### 2026-11-11

- **PR #76**: feat(sim): pin klt 0.9.1 and record five-corner batch transient run

### 2026-11-10

- **Issue #21** (closed): Remove placeholder package.json scripts that always succeed

### 2026-11-07

- **PR #72**: Bump Repo Skills 0.25.1 -> 0.25.10

### 2026-11-06

- **PR #70**: ci: run PDK-free design and RTL checks in a design-rtl job
- **Issue #69** (closed): Run the PDK-free design and RTL checks in CI (netlist/model freshness, truth tables)

### 2026-11-05

- **PR #67**: feat: add JSON form of item 6 statement with drift check
- **PR #66**: feat: attest T1 item 10 repo hygiene and refresh README status
- **Issue #65** (closed): T1 item 10 (repo hygiene): current README status, hygiene inventory, klt signoff --attest 10

### 2026-11-02

- **PR #62**: ci: cite item-9 attestation in manifest and re-check it in CI
- **Issue #31** (closed): T1 item 9 (testbenches shipped): testbench inventory over the smoke and characterization benches, attested with klt signoff --attest 9
- **PR #61**: fix(verification): re-record item 6 spec hash and run its check in CI

