`timescale 1ns/1ns
module tb;
  reg [32:0] stim;
  add16 dut (.a(stim[32:17]), .b(stim[16:1]), .cin(stim[0:0]));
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
