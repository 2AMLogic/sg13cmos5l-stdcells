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
 wire _35_;
 wire _36_;
 wire _37_;
 wire _38_;

 s5l_inv_1 _39_ (.A(mode[1]),
    .Y(_00_));
 s5l_inv_1 _40_ (.A(mask[2]),
    .Y(_01_));
 s5l_nand3_1 _41_ (.A(mask[2]),
    .B(en),
    .C(req[4]),
    .Y(_02_));
 s5l_nand3b_1 _42_ (.A_N(mask[0]),
    .B(en),
    .C(req[5]),
    .Y(_03_));
 s5l_nand3_1 _43_ (.A(mask[1]),
    .B(req[6]),
    .C(en),
    .Y(_04_));
 s5l_nor3_1 _44_ (.A(_02_),
    .B(_03_),
    .C(_04_),
    .Y(_05_));
 s5l_nor2_1 _45_ (.A(_01_),
    .B(_05_),
    .Y(_06_));
 s5l_nand3b_1 _46_ (.A_N(mask[0]),
    .B(en),
    .C(req[0]),
    .Y(_07_));
 s5l_nor2_1 _47_ (.A(mode[0]),
    .B(_07_),
    .Y(_08_));
 s5l_nand3b_1 _48_ (.A_N(mask[2]),
    .B(en),
    .C(req[7]),
    .Y(_09_));
 s5l_nand2_1 _49_ (.A(mode[0]),
    .B(_07_),
    .Y(_10_));
 s5l_o21ai_1 _50_ (.A1(_00_),
    .A2(_09_),
    .B1(_10_),
    .Y(_11_));
 s5l_nor3_1 _51_ (.A(_06_),
    .B(_08_),
    .C(_11_),
    .Y(_12_));
 s5l_buf_1 _52_ (.A(_12_),
    .X(flags[0]));
 s5l_nand3_1 _53_ (.A(mask[2]),
    .B(en),
    .C(req[1]),
    .Y(_13_));
 s5l_nand2_1 _54_ (.A(_07_),
    .B(_13_),
    .Y(_14_));
 s5l_and2_1 _55_ (.A(mask[0]),
    .B(req[2]),
    .X(_15_));
 s5l_nand3_1 _56_ (.A(mask[0]),
    .B(en),
    .C(req[2]),
    .Y(_16_));
 s5l_nand3b_1 _57_ (.A_N(mask[1]),
    .B(en),
    .C(req[3]),
    .Y(_17_));
 s5l_nand2_1 _58_ (.A(_16_),
    .B(_17_),
    .Y(_18_));
 s5l_nor2_1 _59_ (.A(_14_),
    .B(_18_),
    .Y(_19_));
 s5l_nand2_1 _60_ (.A(_02_),
    .B(_03_),
    .Y(_20_));
 s5l_inv_1 _61_ (.A(_20_),
    .Y(_21_));
 s5l_nand2_1 _62_ (.A(_04_),
    .B(_09_),
    .Y(_22_));
 s5l_nor2_1 _63_ (.A(_20_),
    .B(_22_),
    .Y(_23_));
 s5l_nor3_1 _64_ (.A(_14_),
    .B(_18_),
    .C(_23_),
    .Y(grant[2]));
 s5l_a21oi_1 _65_ (.A1(_21_),
    .A2(_22_),
    .B1(_18_),
    .Y(_24_));
 s5l_nor2_1 _66_ (.A(_14_),
    .B(_24_),
    .Y(grant[1]));
 s5l_o21ai_1 _67_ (.A1(_15_),
    .A2(_17_),
    .B1(_13_),
    .Y(_25_));
 s5l_nand2_1 _68_ (.A(_07_),
    .B(_25_),
    .Y(_26_));
 s5l_nand2b_1 _69_ (.A_N(_09_),
    .B(_04_),
    .Y(_27_));
 s5l_nand2_1 _70_ (.A(_03_),
    .B(_27_),
    .Y(_28_));
 s5l_nand3_1 _71_ (.A(_02_),
    .B(_19_),
    .C(_28_),
    .Y(_29_));
 s5l_nand2_1 _72_ (.A(_26_),
    .B(_29_),
    .Y(grant[0]));
 s5l_nand2_1 _73_ (.A(_19_),
    .B(_23_),
    .Y(valid));
 s5l_xnor2_1 _74_ (.A(_07_),
    .B(_13_),
    .Y(_30_));
 s5l_mux2_1 _75_ (.A0(_15_),
    .A1(_16_),
    .S(_17_),
    .X(_31_));
 s5l_xnor2_1 _76_ (.A(_30_),
    .B(_31_),
    .Y(_32_));
 s5l_xor2_1 _77_ (.A(_02_),
    .B(_03_),
    .X(_33_));
 s5l_xnor2_1 _78_ (.A(_04_),
    .B(_09_),
    .Y(_34_));
 s5l_xnor2_1 _79_ (.A(_33_),
    .B(_34_),
    .Y(_35_));
 s5l_nor2_1 _80_ (.A(mode[0]),
    .B(_00_),
    .Y(_36_));
 s5l_nor3_1 _81_ (.A(_19_),
    .B(_20_),
    .C(_22_),
    .Y(_37_));
 s5l_xnor2_1 _82_ (.A(_32_),
    .B(_35_),
    .Y(_38_));
 s5l_mux2_1 _83_ (.A0(_37_),
    .A1(_38_),
    .S(_36_),
    .X(flags[1]));
endmodule
