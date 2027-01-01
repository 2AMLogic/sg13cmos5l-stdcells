# Maximal-deck violation counts

PDK commit `f7bca32694fe3d58be0cc7d9df4b9f5db7161a14`, deck `sha256:e793b434ff6a2fc0fd44a3bbad3688ca6019aa89bdb8367632a848d1b6586bf9`. klt 0.10.9, KLayout application 0.30.12. The deck declared 271 rule categories. Every category omitted from the tables had zero markers on all inputs. [Tap columns and reproduction](maximal.md#tap-columns)

Command from the repository root for each input and top cell below.

```bash
stem=$(basename "$input" .gds)
klt drc --engine klayout --deck-file pdks/ihp-open-pdk/ihp-sg13cmos5l/libs.tech/klayout/tech/drc/rule_decks/sg13cmos5l_maximal.drc --deck-var threads=2 --expect-deck-hash sha256:e793b434ff6a2fc0fd44a3bbad3688ca6019aa89bdb8367632a848d1b6586bf9 --expect-rule-categories 271 --max-violations 0 --keep-deck-artifacts "layout/drc-lvs/.cache/maximal/$stem" --top "$top" "$input" --format json
```

## 39 standalone cells

Each top cell is the filename stem of `layout/gds/<cell>.gds`.

| Input | Total | Act.d | Cnt.f | M1.c1 | M1.d | NW.d | pSD.b | pSD.i |
|---|---|---|---|---|---|---|---|---|
| s5l_a21o_1 | 63 | 0 | 30 | 23 | 3 | 0 | 0 | 7 |
| s5l_a21o_2 | 67 | 0 | 31 | 25 | 3 | 0 | 0 | 8 |
| s5l_a21oi_1 | 50 | 0 | 23 | 18 | 3 | 0 | 0 | 6 |
| s5l_a21oi_2 | 84 | 0 | 47 | 22 | 3 | 0 | 0 | 12 |
| s5l_a221oi_1 | 90 | 0 | 43 | 27 | 5 | 0 | 0 | 15 |
| s5l_a22oi_1 | 64 | 0 | 30 | 22 | 4 | 0 | 0 | 8 |
| s5l_and2_1 | 50 | 0 | 24 | 19 | 2 | 0 | 0 | 5 |
| s5l_and2_2 | 52 | 0 | 23 | 21 | 2 | 0 | 0 | 6 |
| s5l_and3_1 | 57 | 0 | 28 | 22 | 3 | 0 | 0 | 4 |
| s5l_and3_2 | 61 | 0 | 29 | 24 | 3 | 0 | 0 | 5 |
| s5l_and4_1 | 79 | 0 | 43 | 27 | 4 | 0 | 0 | 5 |
| s5l_buf_1 | 36 | 0 | 20 | 13 | 1 | 0 | 0 | 2 |
| s5l_buf_2 | 44 | 0 | 27 | 13 | 1 | 0 | 0 | 3 |
| s5l_buf_4 | 83 | 0 | 57 | 19 | 1 | 0 | 0 | 6 |
| s5l_inv_1 | 19 | 0 | 10 | 7 | 1 | 0 | 0 | 1 |
| s5l_inv_2 | 32 | 0 | 20 | 9 | 1 | 0 | 0 | 2 |
| s5l_inv_4 | 58 | 0 | 40 | 13 | 1 | 0 | 0 | 4 |
| s5l_mux2_1 | 93 | 0 | 45 | 34 | 3 | 0 | 0 | 11 |
| s5l_mux2_2 | 97 | 0 | 46 | 36 | 3 | 0 | 0 | 12 |
| s5l_nand2_1 | 33 | 0 | 15 | 14 | 0 | 0 | 0 | 4 |
| s5l_nand2_2 | 58 | 0 | 31 | 19 | 0 | 0 | 0 | 8 |
| s5l_nand2b_1 | 49 | 0 | 24 | 19 | 1 | 0 | 0 | 5 |
| s5l_nand3_1 | 54 | 0 | 27 | 18 | 3 | 0 | 0 | 6 |
| s5l_nand3b_1 | 64 | 0 | 34 | 23 | 0 | 0 | 0 | 7 |
| s5l_nand4_1 | 75 | 0 | 41 | 22 | 4 | 0 | 0 | 8 |
| s5l_nor2_1 | 36 | 1 | 15 | 14 | 2 | 0 | 0 | 4 |
| s5l_nor2_2 | 61 | 1 | 31 | 19 | 2 | 0 | 0 | 8 |
| s5l_nor2b_1 | 49 | 0 | 23 | 19 | 2 | 0 | 0 | 5 |
| s5l_nor3_1 | 50 | 0 | 21 | 17 | 3 | 0 | 0 | 9 |
| s5l_nor3_2 | 83 | 0 | 43 | 19 | 3 | 0 | 0 | 18 |
| s5l_nor4_1 | 78 | 0 | 36 | 22 | 4 | 0 | 0 | 16 |
| s5l_o21ai_1 | 50 | 0 | 23 | 18 | 3 | 0 | 0 | 6 |
| s5l_or2_1 | 49 | 0 | 23 | 19 | 2 | 0 | 0 | 5 |
| s5l_or2_2 | 52 | 0 | 23 | 21 | 2 | 0 | 0 | 6 |
| s5l_or3_1 | 63 | 0 | 28 | 22 | 3 | 0 | 0 | 10 |
| s5l_or3_2 | 67 | 0 | 29 | 24 | 3 | 0 | 0 | 11 |
| s5l_or4_1 | 91 | 0 | 43 | 27 | 4 | 0 | 0 | 17 |
| s5l_xnor2_1 | 93 | 0 | 46 | 34 | 1 | 0 | 0 | 12 |
| s5l_xor2_1 | 106 | 0 | 53 | 39 | 1 | 0 | 0 | 13 |
| Standalone sum | 2440 | 2 | 1225 | 823 | 90 | 0 | 0 | 300 |

## Abutted row

Input `layout/drc-lvs/.cache/maximal/row39.gds`, top `row`, `sha256:3d8df65583761847f63d3fc7b1ff1fe311fe8d5b359a99f2aaa2dee498241a5f`.

| Input | Total | Act.d | Cnt.f | M1.c1 | M1.d | NW.d | pSD.b | pSD.i |
|---|---|---|---|---|---|---|---|---|
| row39 | 2836 | 2 | 1415 | 966 | 98 | 7 | 0 | 348 |

## Three occupied rows

Input `layout/drc-lvs/.cache/maximal/flipped.gds`, top `flipped`, `sha256:a2fc0d07de0b1201e36ffaef08775a60229925feddac21465e1e7d5a4fb00a1f`.

| Input | Total | Act.d | Cnt.f | M1.c1 | M1.d | NW.d | pSD.b | pSD.i |
|---|---|---|---|---|---|---|---|---|
| flipped | 9988 | 8 | 4900 | 3292 | 360 | 4 | 224 | 1200 |

## Broken inverter

Input `layout/drc-lvs/.cache/maximal/broken.gds`, top `s5l_inv_1`, `sha256:e8c10df7340202ed915bf8f94f8ff44c7d303e29c4b41114b8adb5db70566864`.

| Input | Total | Act.d | Cnt.f | M1.c1 | M1.d | NW.d | pSD.b | pSD.i |
|---|---|---|---|---|---|---|---|---|
| broken | 23 | 0 | 10 | 9 | 3 | 0 | 0 | 1 |

The curated `sg13cmos5l` deck reports `clean` (0 violations) on the same broken GDS.
