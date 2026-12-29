module ctrl (en,
    valid,
    flags,
    grant,
    mask,
    mode,
    req);
 input en;
 output valid;
 output [1:0] flags;
 output [2:0] grant;
 input [2:0] mask;
 input [1:0] mode;
 input [7:0] req;

 wire _00_;
 wire _01_;
 wire _02_;
 wire _03_;
 wire _04_;
 wire _05_;
 wire _06_;
 wire _07_;
 wire _08_;
 wire _09_;
 wire _10_;
 wire _11_;
 wire _12_;
 wire _13_;
 wire _14_;
 wire _15_;
 wire _16_;
 wire _17_;
 wire _18_;
 wire _19_;
 wire _20_;
 wire _21_;
 wire _22_;
 wire _23_;
 wire _24_;
 wire _25_;
 wire _26_;
 wire _27_;
 wire _28_;
 wire _29_;
 wire _30_;
 wire _31_;
 wire _32_;
 wire _33_;

 sg13cmos5l_nand3_1 _34_ (.B(en),
    .C(req[4]),
    .A(mask[2]),
    .Y(_00_));
 sg13cmos5l_nand3b_1 _35_ (.B(en),
    .C(req[5]),
    .Y(_01_),
    .A_N(mask[0]));
 sg13cmos5l_nand3_1 _36_ (.B(req[6]),
    .C(en),
    .A(mask[1]),
    .Y(_02_));
 sg13cmos5l_or3_1 _37_ (.A(_00_),
    .B(_01_),
    .C(_02_),
    .X(_03_));
 sg13cmos5l_nand3b_1 _38_ (.B(en),
    .C(req[0]),
    .Y(_04_),
    .A_N(mask[0]));
 sg13cmos5l_nand3b_1 _39_ (.B(en),
    .C(req[7]),
    .Y(_05_),
    .A_N(mask[2]));
 sg13cmos5l_inv_1 _40_ (.Y(_06_),
    .A(_05_));
 sg13cmos5l_xor2_1 _41_ (.B(_04_),
    .A(mode[0]),
    .X(_07_));
 sg13cmos5l_a22oi_1 _42_ (.Y(_08_),
    .B1(_06_),
    .B2(mode[1]),
    .A2(_03_),
    .A1(mask[2]));
 sg13cmos5l_nand2_1 _43_ (.Y(flags[0]),
    .A(_07_),
    .B(_08_));
 sg13cmos5l_nand3_1 _44_ (.B(en),
    .C(req[1]),
    .A(mask[2]),
    .Y(_09_));
 sg13cmos5l_nand2_1 _45_ (.Y(_10_),
    .A(_04_),
    .B(_09_));
 sg13cmos5l_and2_1 _46_ (.A(mask[0]),
    .B(req[2]),
    .X(_11_));
 sg13cmos5l_nand3_1 _47_ (.B(en),
    .C(req[2]),
    .A(mask[0]),
    .Y(_12_));
 sg13cmos5l_nand3b_1 _48_ (.B(en),
    .C(req[3]),
    .Y(_13_),
    .A_N(mask[1]));
 sg13cmos5l_and2_1 _49_ (.A(_12_),
    .B(_13_),
    .X(_14_));
 sg13cmos5l_nor2b_1 _50_ (.A(_10_),
    .B_N(_14_),
    .Y(_15_));
 sg13cmos5l_nand2_1 _51_ (.Y(_16_),
    .A(_00_),
    .B(_01_));
 sg13cmos5l_nand2_1 _52_ (.Y(_17_),
    .A(_02_),
    .B(_05_));
 sg13cmos5l_nor2_1 _53_ (.A(_16_),
    .B(_17_),
    .Y(_18_));
 sg13cmos5l_nor2b_1 _54_ (.A(_18_),
    .B_N(_15_),
    .Y(grant[2]));
 sg13cmos5l_nand2b_1 _55_ (.Y(_19_),
    .B(_17_),
    .A_N(_16_));
 sg13cmos5l_a21oi_1 _56_ (.A1(_14_),
    .A2(_19_),
    .Y(grant[1]),
    .B1(_10_));
 sg13cmos5l_o21ai_1 _57_ (.B1(_09_),
    .Y(_20_),
    .A1(_11_),
    .A2(_13_));
 sg13cmos5l_nand2_1 _58_ (.Y(_21_),
    .A(_04_),
    .B(_20_));
 sg13cmos5l_nand2b_1 _59_ (.Y(_22_),
    .B(_02_),
    .A_N(_05_));
 sg13cmos5l_nand2_1 _60_ (.Y(_23_),
    .A(_01_),
    .B(_22_));
 sg13cmos5l_nand3_1 _61_ (.B(_15_),
    .C(_23_),
    .A(_00_),
    .Y(_24_));
 sg13cmos5l_nand2_1 _62_ (.Y(grant[0]),
    .A(_21_),
    .B(_24_));
 sg13cmos5l_nand2_1 _63_ (.Y(valid),
    .A(_15_),
    .B(_18_));
 sg13cmos5l_xor2_1 _64_ (.B(_09_),
    .A(_04_),
    .X(_25_));
 sg13cmos5l_mux2_1 _65_ (.A0(_11_),
    .A1(_12_),
    .S(_13_),
    .X(_26_));
 sg13cmos5l_xnor2_1 _66_ (.Y(_27_),
    .A(_25_),
    .B(_26_));
 sg13cmos5l_xor2_1 _67_ (.B(_01_),
    .A(_00_),
    .X(_28_));
 sg13cmos5l_xnor2_1 _68_ (.Y(_29_),
    .A(_02_),
    .B(_05_));
 sg13cmos5l_xnor2_1 _69_ (.Y(_30_),
    .A(_28_),
    .B(_29_));
 sg13cmos5l_nand2b_1 _70_ (.Y(_31_),
    .B(mode[1]),
    .A_N(mode[0]));
 sg13cmos5l_xnor2_1 _71_ (.Y(_32_),
    .A(_27_),
    .B(_30_));
 sg13cmos5l_nand3b_1 _72_ (.B(_18_),
    .C(_31_),
    .Y(_33_),
    .A_N(_15_));
 sg13cmos5l_o21ai_1 _73_ (.B1(_33_),
    .Y(flags[1]),
    .A1(_31_),
    .A2(_32_));
endmodule
