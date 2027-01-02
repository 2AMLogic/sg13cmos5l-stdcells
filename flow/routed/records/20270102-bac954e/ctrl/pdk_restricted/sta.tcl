read_liberty $SCRATCH/ihp-sg13cmos5l/files/pdk_restricted.lib
read_lef $SCRATCH/ihp-sg13cmos5l/files/tech.lef
read_lef $SCRATCH/ihp-sg13cmos5l/files/pdk_restricted.lef
read_verilog $SCRATCH/ctrl-pdk_restricted/out/ctrl.v
link_design ctrl
set_cmd_units -time ns -capacitance pF
create_clock -name clk -period 10.0
set_input_delay 2.0 -clock clk [all_inputs]
set_output_delay 2.0 -clock clk [all_outputs]
set_input_transition 0.0966 [all_inputs]
set_load 0.0234 [all_outputs]
puts "===STA_NOWIRE==="
report_checks -path_delay max -group_path_count 1 -endpoint_path_count 1 -format json -digits 9
read_spef $SCRATCH/ctrl-pdk_restricted/ctrl.spef
report_parasitic_annotation
puts "===STA_SPEF==="
report_checks -path_delay max -group_path_count 1 -endpoint_path_count 1 -format json -digits 9
