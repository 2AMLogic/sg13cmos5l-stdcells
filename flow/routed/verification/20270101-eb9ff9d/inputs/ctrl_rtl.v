// Benchmark design: irregular Boolean logic (flow/benchmark/README.md). A masked
// priority encoder with shared product terms (the n* chain), mixed-polarity
// inputs and XOR/parity-like flags. Hand-written equations with no arithmetic
// operator, so the mapper faces irregular AND-OR-INVERT trees. Purely
// combinational.
module ctrl(input [7:0] req, input [2:0] mask, input en, input [1:0] mode,
            output [2:0] grant, output valid, output [1:0] flags);
  wire [7:0] m = req & {8{en}} & {~mask[2], mask[1], ~mask[0], mask[2], ~mask[1], mask[0], mask[2], ~mask[0]};
  wire n0 = ~m[0];
  wire n1 = n0 & ~m[1];
  wire n2 = n1 & ~m[2];
  wire n3 = n2 & ~m[3];
  wire n4 = n3 & ~m[4];
  wire n5 = n4 & ~m[5];
  wire n6 = n5 & ~m[6];
  assign valid = |m;
  assign grant[0] = (m[1] & n0) | (m[3] & n2) | (m[5] & n4) | (m[7] & n6);
  assign grant[1] = (m[2] & n1) | (m[3] & n1) | (m[6] & n5) | (m[7] & n5);
  assign grant[2] = (m[4] & n3) | (m[5] & n3) | (m[6] & n3) | (m[7] & n3);
  assign flags[0] = (mode[0] ^ m[0]) | (mode[1] & m[7]) | (mask[2] ^ &m[6:4]);
  assign flags[1] = (mode == 2'b10) ? (^m) : (|m[3:0] & ~|m[7:4]);
endmodule
