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
 wire _34_;

 s5l_nand3_1 _35_ (.A(mask[2]),
    .B(en),
    .C(req[4]),
    .Y(_00_));
 s5l_nand3b_1 _36_ (.A_N(mask[0]),
    .B(en),
    .C(req[5]),
    .Y(_01_));
 s5l_nand3_1 _37_ (.A(mask[1]),
    .B(req[6]),
    .C(en),
    .Y(_02_));
 s5l_or3_1 _38_ (.A(_00_),
    .B(_01_),
    .C(_02_),
    .X(_03_));
 s5l_nand3b_1 _39_ (.A_N(mask[0]),
    .B(en),
    .C(req[0]),
    .Y(_04_));
 s5l_nand3b_1 _40_ (.A_N(mask[2]),
    .B(en),
    .C(req[7]),
    .Y(_05_));
 s5l_inv_1 _41_ (.A(_05_),
    .Y(_06_));
 s5l_xnor2_1 _42_ (.A(mode[0]),
    .B(_04_),
    .Y(_07_));
 s5l_a221oi_1 _43_ (.A1(mask[2]),
    .A2(_03_),
    .B1(_06_),
    .B2(mode[1]),
    .C1(_07_),
    .Y(_08_));
 s5l_inv_1 _44_ (.A(_08_),
    .Y(flags[0]));
 s5l_nand3_1 _45_ (.A(mask[2]),
    .B(en),
    .C(req[1]),
    .Y(_09_));
 s5l_nand2_1 _46_ (.A(_04_),
    .B(_09_),
    .Y(_10_));
 s5l_and2_1 _47_ (.A(mask[0]),
    .B(req[2]),
    .X(_11_));
 s5l_nand3_1 _48_ (.A(mask[0]),
    .B(en),
    .C(req[2]),
    .Y(_12_));
 s5l_nand3b_1 _49_ (.A_N(mask[1]),
    .B(en),
    .C(req[3]),
    .Y(_13_));
 s5l_nand2_1 _50_ (.A(_12_),
    .B(_13_),
    .Y(_14_));
 s5l_nor2_1 _51_ (.A(_10_),
    .B(_14_),
    .Y(_15_));
 s5l_nand2_1 _52_ (.A(_00_),
    .B(_01_),
    .Y(_16_));
 s5l_nand2_1 _53_ (.A(_02_),
    .B(_05_),
    .Y(_17_));
 s5l_nor2_1 _54_ (.A(_16_),
    .B(_17_),
    .Y(_18_));
 s5l_nor3_1 _55_ (.A(_10_),
    .B(_14_),
    .C(_18_),
    .Y(grant[2]));
 s5l_nand3_1 _56_ (.A(_00_),
    .B(_01_),
    .C(_17_),
    .Y(_19_));
 s5l_nand3_1 _57_ (.A(_12_),
    .B(_13_),
    .C(_19_),
    .Y(_20_));
 s5l_nor2b_1 _58_ (.A(_10_),
    .B_N(_20_),
    .Y(grant[1]));
 s5l_o21ai_1 _59_ (.A1(_11_),
    .A2(_13_),
    .B1(_09_),
    .Y(_21_));
 s5l_nand2_1 _60_ (.A(_04_),
    .B(_21_),
    .Y(_22_));
 s5l_nand2b_1 _61_ (.A_N(_05_),
    .B(_02_),
    .Y(_23_));
 s5l_nand2_1 _62_ (.A(_01_),
    .B(_23_),
    .Y(_24_));
 s5l_nand3_1 _63_ (.A(_00_),
    .B(_15_),
    .C(_24_),
    .Y(_25_));
 s5l_nand2_1 _64_ (.A(_22_),
    .B(_25_),
    .Y(grant[0]));
 s5l_nand2_1 _65_ (.A(_15_),
    .B(_18_),
    .Y(valid));
 s5l_xnor2_1 _66_ (.A(_04_),
    .B(_09_),
    .Y(_26_));
 s5l_mux2_1 _67_ (.A0(_11_),
    .A1(_12_),
    .S(_13_),
    .X(_27_));
 s5l_xnor2_1 _68_ (.A(_26_),
    .B(_27_),
    .Y(_28_));
 s5l_xnor2_1 _69_ (.A(_00_),
    .B(_01_),
    .Y(_29_));
 s5l_xnor2_1 _70_ (.A(_02_),
    .B(_05_),
    .Y(_30_));
 s5l_xnor2_1 _71_ (.A(_29_),
    .B(_30_),
    .Y(_31_));
 s5l_nand2b_1 _72_ (.A_N(mode[0]),
    .B(mode[1]),
    .Y(_32_));
 s5l_xnor2_1 _73_ (.A(_28_),
    .B(_31_),
    .Y(_33_));
 s5l_nand3b_1 _74_ (.A_N(_15_),
    .B(_18_),
    .C(_32_),
    .Y(_34_));
 s5l_o21ai_1 _75_ (.A1(_32_),
    .A2(_33_),
    .B1(_34_),
    .Y(flags[1]));
endmodule
