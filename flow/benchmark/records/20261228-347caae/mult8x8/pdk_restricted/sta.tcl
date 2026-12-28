read_lef pdks/ihp-open-pdk/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_tech.lef
read_lef pdks/ihp-open-pdk/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lef/sg13cmos5l_stdcell.lef
read_liberty pdks/ihp-open-pdk/ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib
read_verilog flow/build/benchmark/mult8x8/pdk_restricted/mult8x8.v
link_design mult8x8
create_clock -name vclk -period 10.0
set_input_transition 0.0966 [all_inputs]
set_load 0.0234 [all_outputs]
set_input_delay 0.0 -clock vclk [all_inputs]
set_output_delay 0.0 -clock vclk [all_outputs]
report_checks -path_delay max -format json
