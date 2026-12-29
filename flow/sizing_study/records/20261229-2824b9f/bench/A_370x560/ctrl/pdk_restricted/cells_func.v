/* Zero-delay models generated from the Liberty `function` of each cell. */
module sg13cmos5l_and2_1 (A, B, X);
  input A;
  input B;
  output X;
  assign X = (A&B);
endmodule
module sg13cmos5l_and2_2 (A, B, X);
  input A;
  input B;
  output X;
  assign X = (A&B);
endmodule
module sg13cmos5l_buf_1 (A, X);
  input A;
  output X;
  assign X = A;
endmodule
module sg13cmos5l_buf_2 (A, X);
  input A;
  output X;
  assign X = A;
endmodule
module sg13cmos5l_buf_4 (A, X);
  input A;
  output X;
  assign X = A;
endmodule
module sg13cmos5l_inv_2 (A, Y);
  input A;
  output Y;
  assign Y = ~(A);
endmodule
module sg13cmos5l_inv_4 (A, Y);
  input A;
  output Y;
  assign Y = ~(A);
endmodule
