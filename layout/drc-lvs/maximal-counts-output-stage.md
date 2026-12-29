# Maximal-deck violation counts

PDK commit `f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`, deck `sha256:e793b434ff6a2fc0fd44a3bbad3688ca6019aa89bdb8367632a848d1b6586bf9`. klt 0.10.9, KLayout application 0.30.12. The deck declared 271 rule categories. Every category omitted from the tables had zero markers on all inputs. [Output-stage redraw and reproduction](maximal.md#output-stage-redraw)

Command from the repository root for each input and top cell below.

```bash
stem=$(basename "$input" .gds)
klt drc --engine klayout --deck-file pdks/ihp-open-pdk/ihp-sg13cmos5l/libs.tech/klayout/tech/drc/rule_decks/sg13cmos5l_maximal.drc --deck-var threads=2 --expect-deck-hash sha256:e793b434ff6a2fc0fd44a3bbad3688ca6019aa89bdb8367632a848d1b6586bf9 --expect-rule-categories 271 --max-violations 0 --keep-deck-artifacts "layout/drc-lvs/.cache/maximal/$stem" --top "$top" "$input" --format json
```

## 39 standalone cells

Each top cell is the filename stem of `layout/gds/<cell>.gds`.

| Input | Total | Cnt.f | M1.c1 | M1.d | pSD.b | pSD.i | pSD.j |
|---|---|---|---|---|---|---|---|
| s5l_a21o_1 | 75 | 30 | 21 | 3 | 0 | 14 | 7 |
| s5l_a21o_2 | 81 | 31 | 23 | 3 | 0 | 16 | 8 |
| s5l_a21oi_1 | 60 | 23 | 16 | 3 | 0 | 12 | 6 |
| s5l_a21oi_2 | 106 | 47 | 20 | 3 | 0 | 24 | 12 |
| s5l_a221oi_1 | 112 | 43 | 25 | 5 | 0 | 30 | 9 |
| s5l_a22oi_1 | 78 | 30 | 20 | 4 | 0 | 16 | 8 |
| s5l_and2_1 | 58 | 24 | 17 | 2 | 0 | 10 | 5 |
| s5l_and2_2 | 62 | 23 | 19 | 2 | 0 | 12 | 6 |
| s5l_and3_1 | 69 | 28 | 20 | 3 | 0 | 8 | 10 |
| s5l_and3_2 | 75 | 29 | 22 | 3 | 0 | 10 | 11 |
| s5l_and4_1 | 99 | 43 | 25 | 4 | 0 | 10 | 17 |
| s5l_buf_1 | 38 | 20 | 11 | 1 | 0 | 4 | 2 |
| s5l_buf_2 | 48 | 27 | 11 | 1 | 0 | 6 | 3 |
| s5l_buf_4 | 95 | 58 | 18 | 1 | 0 | 12 | 6 |
| s5l_inv_1 | 19 | 10 | 5 | 1 | 0 | 2 | 1 |
| s5l_inv_2 | 34 | 20 | 7 | 1 | 0 | 4 | 2 |
| s5l_inv_4 | 64 | 40 | 11 | 1 | 0 | 8 | 4 |
| s5l_mux2_1 | 113 | 45 | 32 | 3 | 0 | 22 | 11 |
| s5l_mux2_2 | 119 | 46 | 34 | 3 | 0 | 24 | 12 |
| s5l_nand2_1 | 39 | 15 | 12 | 0 | 0 | 8 | 4 |
| s5l_nand2_2 | 72 | 31 | 17 | 0 | 0 | 16 | 8 |
| s5l_nand2b_1 | 57 | 24 | 17 | 1 | 0 | 10 | 5 |
| s5l_nand3_1 | 67 | 27 | 16 | 3 | 0 | 12 | 9 |
| s5l_nand3b_1 | 79 | 34 | 21 | 0 | 0 | 14 | 10 |
| s5l_nand4_1 | 97 | 41 | 20 | 4 | 0 | 16 | 16 |
| s5l_nor2_1 | 41 | 15 | 12 | 2 | 0 | 8 | 4 |
| s5l_nor2_2 | 74 | 31 | 17 | 2 | 0 | 16 | 8 |
| s5l_nor2b_1 | 57 | 23 | 17 | 2 | 0 | 10 | 5 |
| s5l_nor3_1 | 60 | 21 | 15 | 3 | 0 | 18 | 3 |
| s5l_nor3_2 | 105 | 43 | 17 | 3 | 0 | 36 | 6 |
| s5l_nor4_1 | 96 | 36 | 20 | 4 | 0 | 32 | 4 |
| s5l_o21ai_1 | 60 | 23 | 16 | 3 | 0 | 12 | 6 |
| s5l_or2_1 | 57 | 23 | 17 | 2 | 0 | 10 | 5 |
| s5l_or2_2 | 62 | 23 | 19 | 2 | 0 | 12 | 6 |
| s5l_or3_1 | 75 | 28 | 20 | 3 | 0 | 20 | 4 |
| s5l_or3_2 | 81 | 29 | 22 | 3 | 0 | 22 | 5 |
| s5l_or4_1 | 111 | 43 | 25 | 4 | 0 | 34 | 5 |
| s5l_xnor2_1 | 115 | 46 | 32 | 1 | 0 | 24 | 12 |
| s5l_xor2_1 | 130 | 53 | 37 | 1 | 0 | 26 | 13 |
| Standalone sum | 2940 | 1226 | 746 | 90 | 0 | 600 | 278 |

## Abutted row

Input `layout/drc-lvs/.cache/maximal/row39.gds`, top `row`, `sha256:fb1912b04a31c7a0ef6bf116131fc36afa751a7268a7adbbf18c319e972f5e5a`.

| Input | Total | Cnt.f | M1.c1 | M1.d | pSD.b | pSD.i | pSD.j |
|---|---|---|---|---|---|---|---|
| row39 | 3588 | 1416 | 881 | 98 | 171 | 696 | 326 |

## Broken inverter

Input `layout/drc-lvs/.cache/maximal/broken.gds`, top `s5l_inv_1`, `sha256:706d9e76aca5faee51e246e6f4488a9a43fc244cdce141e666d5d5d9e9942541`.

| Input | Total | Cnt.f | M1.c1 | M1.d | pSD.b | pSD.i | pSD.j |
|---|---|---|---|---|---|---|---|
| broken | 23 | 10 | 7 | 3 | 0 | 2 | 1 |

The curated `sg13cmos5l` deck reports `clean` (0 violations) on the same broken GDS.
