read_liberty sg13cmos5l_stdcell_typ_1p20V_25C.lib
read_lef 0_sg13cmos5l_tech.lef
read_lef 1_sg13cmos5l_stdcell.lef
read_verilog mult8x8.v
link_design mult8x8
set_cmd_units -time ns -capacitance pF
create_clock -name clk -period 10.0
set_input_delay 2.0 -clock clk [all_inputs]
set_output_delay 2.0 -clock clk [all_outputs]
set_input_transition 0.0966 [all_inputs]
set_load 0.0234 [all_outputs]
report_checks -path_delay max -group_path_count 1 -endpoint_path_count 1 -format json -digits 9
