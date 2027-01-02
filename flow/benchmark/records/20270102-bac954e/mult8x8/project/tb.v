`timescale 1ns/1ns
module tb;
  reg [15:0] stim;
  mult8x8 dut (.a(stim[15:8]), .b(stim[7:0]));
  integer fd, n;
  initial begin
    fd = $fopen("vectors.txt", "r");
    $dumpfile("tb.vcd");
    $dumpvars(0, tb);
    repeat (1000) begin
      n = $fscanf(fd, "%h\n", stim);
      if (n != 1) begin $display("vector read failed"); $finish; end
      #1 ;
    end
    $display("VECTORS_APPLIED %0d", 1000);
    $finish;
  end
endmodule
