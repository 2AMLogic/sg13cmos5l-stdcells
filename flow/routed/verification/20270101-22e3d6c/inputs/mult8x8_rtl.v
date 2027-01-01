// Benchmark design: a multiplier (flow/benchmark/README.md). 64 partial-product
// AND terms feed a triangular array of adders: wide and shallow, so area rather
// than logic depth dominates. Purely combinational.
module mult8x8(input [7:0] a, input [7:0] b, output [15:0] p);
  assign p = a * b;
endmodule
