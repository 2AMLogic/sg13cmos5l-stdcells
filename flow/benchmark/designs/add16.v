// Benchmark design: arithmetic carry logic (flow/benchmark/README.md). A 16-bit
// adder whose carry ripple is a long, mostly linear chain, so per-stage delay
// dominates. Purely combinational.
module add16(input [15:0] a, input [15:0] b, input cin, output [15:0] sum, output cout);
  assign {cout, sum} = a + b + cin;
endmodule
