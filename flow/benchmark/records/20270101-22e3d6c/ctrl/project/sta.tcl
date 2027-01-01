read_liberty s5l_tt_1p20v_25c.lib
read_lef 0_sg13cmos5l_tech.lef
read_lef 1_sg13cmos5l-stdcells.lef
read_verilog ctrl.v
link_design ctrl
set_cmd_units -time ns -capacitance pF
create_clock -name clk -period 10.0
set_input_delay 2.0 -clock clk [all_inputs]
set_output_delay 2.0 -clock clk [all_outputs]
set_input_transition 0.0966 [all_inputs]
set_load 0.0234 [all_outputs]
report_checks -path_delay max -group_path_count 1 -endpoint_path_count 1 -format json -digits 9
set_power_activity -pins [get_pins {_35_/A}] -activity 0.525 -duty 0.493
set_power_activity -pins [get_pins {_35_/B}] -activity 0.506 -duty 0.509
set_power_activity -pins [get_pins {_35_/C}] -activity 0.514 -duty 0.489
set_power_activity -pins [get_pins {_35_/Y}] -activity 0.216 -duty 0.877
set_power_activity -pins [get_pins {_36_/A_N}] -activity 0.508 -duty 0.501
set_power_activity -pins [get_pins {_36_/B}] -activity 0.506 -duty 0.509
set_power_activity -pins [get_pins {_36_/C}] -activity 0.504 -duty 0.478
set_power_activity -pins [get_pins {_36_/Y}] -activity 0.218 -duty 0.875
set_power_activity -pins [get_pins {_37_/A}] -activity 0.484 -duty 0.473
set_power_activity -pins [get_pins {_37_/B}] -activity 0.531 -duty 0.51
set_power_activity -pins [get_pins {_37_/C}] -activity 0.506 -duty 0.509
set_power_activity -pins [get_pins {_37_/Y}] -activity 0.216 -duty 0.879
set_power_activity -pins [get_pins {_38_/A}] -activity 0.216 -duty 0.877
set_power_activity -pins [get_pins {_38_/B}] -activity 0.218 -duty 0.875
set_power_activity -pins [get_pins {_38_/C}] -activity 0.216 -duty 0.879
set_power_activity -pins [get_pins {_38_/X}] -activity 0.014 -duty 0.993
set_power_activity -pins [get_pins {_39_/A_N}] -activity 0.508 -duty 0.501
set_power_activity -pins [get_pins {_39_/B}] -activity 0.506 -duty 0.509
set_power_activity -pins [get_pins {_39_/C}] -activity 0.485 -duty 0.479
set_power_activity -pins [get_pins {_39_/Y}] -activity 0.222 -duty 0.872
set_power_activity -pins [get_pins {_40_/A_N}] -activity 0.525 -duty 0.493
set_power_activity -pins [get_pins {_40_/B}] -activity 0.506 -duty 0.509
set_power_activity -pins [get_pins {_40_/C}] -activity 0.474 -duty 0.516
set_power_activity -pins [get_pins {_40_/Y}] -activity 0.238 -duty 0.864
set_power_activity -pins [get_pins {_41_/A}] -activity 0.238 -duty 0.864
set_power_activity -pins [get_pins {_41_/Y}] -activity 0.238 -duty 0.136
set_power_activity -pins [get_pins {_42_/A}] -activity 0.523 -duty 0.516
set_power_activity -pins [get_pins {_42_/B}] -activity 0.222 -duty 0.872
set_power_activity -pins [get_pins {_42_/Y}] -activity 0.523 -duty 0.5
set_power_activity -pins [get_pins {_43_/A1}] -activity 0.525 -duty 0.493
set_power_activity -pins [get_pins {_43_/A2}] -activity 0.014 -duty 0.993
set_power_activity -pins [get_pins {_43_/B1}] -activity 0.238 -duty 0.136
set_power_activity -pins [get_pins {_43_/B2}] -activity 0.453 -duty 0.513
set_power_activity -pins [get_pins {_43_/C1}] -activity 0.523 -duty 0.5
set_power_activity -pins [get_pins {_43_/Y}] -activity 0.334 -duty 0.212
set_power_activity -pins [get_pins {_44_/A}] -activity 0.334 -duty 0.212
set_power_activity -pins [get_pins {_44_/Y}] -activity 0.334 -duty 0.788
set_power_activity -pins [get_pins {_45_/A}] -activity 0.525 -duty 0.493
set_power_activity -pins [get_pins {_45_/B}] -activity 0.506 -duty 0.509
set_power_activity -pins [get_pins {_45_/C}] -activity 0.494 -duty 0.486
set_power_activity -pins [get_pins {_45_/Y}] -activity 0.224 -duty 0.876
set_power_activity -pins [get_pins {_46_/A}] -activity 0.222 -duty 0.872
set_power_activity -pins [get_pins {_46_/B}] -activity 0.224 -duty 0.876
set_power_activity -pins [get_pins {_46_/Y}] -activity 0.346 -duty 0.218
set_power_activity -pins [get_pins {_47_/A}] -activity 0.508 -duty 0.501
set_power_activity -pins [get_pins {_47_/B}] -activity 0.499 -duty 0.474
set_power_activity -pins [get_pins {_47_/X}] -activity 0.365 -duty 0.246
set_power_activity -pins [get_pins {_48_/A}] -activity 0.508 -duty 0.501
set_power_activity -pins [get_pins {_48_/B}] -activity 0.506 -duty 0.509
set_power_activity -pins [get_pins {_48_/C}] -activity 0.499 -duty 0.474
set_power_activity -pins [get_pins {_48_/Y}] -activity 0.23 -duty 0.87
set_power_activity -pins [get_pins {_49_/A_N}] -activity 0.484 -duty 0.473
set_power_activity -pins [get_pins {_49_/B}] -activity 0.506 -duty 0.509
set_power_activity -pins [get_pins {_49_/C}] -activity 0.497 -duty 0.512
set_power_activity -pins [get_pins {_49_/Y}] -activity 0.246 -duty 0.865
set_power_activity -pins [get_pins {_50_/A}] -activity 0.23 -duty 0.87
set_power_activity -pins [get_pins {_50_/B}] -activity 0.246 -duty 0.865
set_power_activity -pins [get_pins {_50_/Y}] -activity 0.382 -duty 0.234
set_power_activity -pins [get_pins {_51_/A}] -activity 0.346 -duty 0.218
set_power_activity -pins [get_pins {_51_/B}] -activity 0.382 -duty 0.234
set_power_activity -pins [get_pins {_51_/Y}] -activity 0.48 -duty 0.627
set_power_activity -pins [get_pins {_52_/A}] -activity 0.216 -duty 0.877
set_power_activity -pins [get_pins {_52_/B}] -activity 0.218 -duty 0.875
set_power_activity -pins [get_pins {_52_/Y}] -activity 0.352 -duty 0.224
set_power_activity -pins [get_pins {_53_/A}] -activity 0.216 -duty 0.879
set_power_activity -pins [get_pins {_53_/B}] -activity 0.238 -duty 0.864
set_power_activity -pins [get_pins {_53_/Y}] -activity 0.364 -duty 0.231
set_power_activity -pins [get_pins {_54_/A}] -activity 0.352 -duty 0.224
set_power_activity -pins [get_pins {_54_/B}] -activity 0.364 -duty 0.231
set_power_activity -pins [get_pins {_54_/Y}] -activity 0.478 -duty 0.623
set_power_activity -pins [get_pins {_55_/A}] -activity 0.346 -duty 0.218
set_power_activity -pins [get_pins {_55_/B}] -activity 0.382 -duty 0.234
set_power_activity -pins [get_pins {_55_/C}] -activity 0.478 -duty 0.623
set_power_activity -pins [get_pins {_55_/Y}] -activity 0.186 -duty 0.1
set_power_activity -pins [get_pins {_56_/A}] -activity 0.216 -duty 0.877
set_power_activity -pins [get_pins {_56_/B}] -activity 0.218 -duty 0.875
set_power_activity -pins [get_pins {_56_/C}] -activity 0.364 -duty 0.231
set_power_activity -pins [get_pins {_56_/Y}] -activity 0.264 -duty 0.847
set_power_activity -pins [get_pins {_57_/A}] -activity 0.23 -duty 0.87
set_power_activity -pins [get_pins {_57_/B}] -activity 0.246 -duty 0.865
set_power_activity -pins [get_pins {_57_/C}] -activity 0.264 -duty 0.847
set_power_activity -pins [get_pins {_57_/Y}] -activity 0.446 -duty 0.313
set_power_activity -pins [get_pins {_58_/A}] -activity 0.346 -duty 0.218
set_power_activity -pins [get_pins {_58_/B_N}] -activity 0.446 -duty 0.313
set_power_activity -pins [get_pins {_58_/Y}] -activity 0.34 -duty 0.203
set_power_activity -pins [get_pins {_59_/A1}] -activity 0.365 -duty 0.246
set_power_activity -pins [get_pins {_59_/A2}] -activity 0.246 -duty 0.865
set_power_activity -pins [get_pins {_59_/B1}] -activity 0.224 -duty 0.876
set_power_activity -pins [get_pins {_59_/Y}] -activity 0.344 -duty 0.204
set_power_activity -pins [get_pins {_60_/A}] -activity 0.222 -duty 0.872
set_power_activity -pins [get_pins {_60_/B}] -activity 0.344 -duty 0.204
set_power_activity -pins [get_pins {_60_/Y}] -activity 0.254 -duty 0.855
set_power_activity -pins [get_pins {_61_/A_N}] -activity 0.238 -duty 0.864
set_power_activity -pins [get_pins {_61_/B}] -activity 0.216 -duty 0.879
set_power_activity -pins [get_pins {_61_/Y}] -activity 0.192 -duty 0.89
set_power_activity -pins [get_pins {_62_/A}] -activity 0.218 -duty 0.875
set_power_activity -pins [get_pins {_62_/B}] -activity 0.192 -duty 0.89
set_power_activity -pins [get_pins {_62_/Y}] -activity 0.326 -duty 0.212
set_power_activity -pins [get_pins {_63_/A}] -activity 0.216 -duty 0.877
set_power_activity -pins [get_pins {_63_/B}] -activity 0.48 -duty 0.627
set_power_activity -pins [get_pins {_63_/C}] -activity 0.326 -duty 0.212
set_power_activity -pins [get_pins {_63_/Y}] -activity 0.092 -duty 0.949
set_power_activity -pins [get_pins {_64_/A}] -activity 0.254 -duty 0.855
set_power_activity -pins [get_pins {_64_/B}] -activity 0.092 -duty 0.949
set_power_activity -pins [get_pins {_64_/Y}] -activity 0.312 -duty 0.196
set_power_activity -pins [get_pins {_65_/A}] -activity 0.48 -duty 0.627
set_power_activity -pins [get_pins {_65_/B}] -activity 0.478 -duty 0.623
set_power_activity -pins [get_pins {_65_/Y}] -activity 0.5 -duty 0.473
set_power_activity -pins [get_pins {_66_/A}] -activity 0.222 -duty 0.872
set_power_activity -pins [get_pins {_66_/B}] -activity 0.224 -duty 0.876
set_power_activity -pins [get_pins {_66_/Y}] -activity 0.308 -duty 0.816
set_power_activity -pins [get_pins {_67_/A0}] -activity 0.365 -duty 0.246
set_power_activity -pins [get_pins {_67_/A1}] -activity 0.23 -duty 0.87
set_power_activity -pins [get_pins {_67_/S}] -activity 0.246 -duty 0.865
set_power_activity -pins [get_pins {_67_/X}] -activity 0.344 -duty 0.797
set_power_activity -pins [get_pins {_68_/A}] -activity 0.308 -duty 0.816
set_power_activity -pins [get_pins {_68_/B}] -activity 0.344 -duty 0.797
set_power_activity -pins [get_pins {_68_/Y}] -activity 0.38 -duty 0.731
set_power_activity -pins [get_pins {_69_/A}] -activity 0.216 -duty 0.877
set_power_activity -pins [get_pins {_69_/B}] -activity 0.218 -duty 0.875
set_power_activity -pins [get_pins {_69_/Y}] -activity 0.324 -duty 0.8
set_power_activity -pins [get_pins {_70_/A}] -activity 0.216 -duty 0.879
set_power_activity -pins [get_pins {_70_/B}] -activity 0.238 -duty 0.864
set_power_activity -pins [get_pins {_70_/Y}] -activity 0.328 -duty 0.795
set_power_activity -pins [get_pins {_71_/A}] -activity 0.324 -duty 0.8
set_power_activity -pins [get_pins {_71_/B}] -activity 0.328 -duty 0.795
set_power_activity -pins [get_pins {_71_/Y}] -activity 0.394 -duty 0.727
set_power_activity -pins [get_pins {_72_/A_N}] -activity 0.523 -duty 0.516
set_power_activity -pins [get_pins {_72_/B}] -activity 0.453 -duty 0.513
set_power_activity -pins [get_pins {_72_/Y}] -activity 0.373 -duty 0.745
set_power_activity -pins [get_pins {_73_/A}] -activity 0.38 -duty 0.731
set_power_activity -pins [get_pins {_73_/B}] -activity 0.394 -duty 0.727
set_power_activity -pins [get_pins {_73_/Y}] -activity 0.406 -duty 0.746
set_power_activity -pins [get_pins {_74_/A_N}] -activity 0.48 -duty 0.627
set_power_activity -pins [get_pins {_74_/B}] -activity 0.478 -duty 0.623
set_power_activity -pins [get_pins {_74_/C}] -activity 0.373 -duty 0.745
set_power_activity -pins [get_pins {_74_/Y}] -activity 0.13 -duty 0.93
set_power_activity -pins [get_pins {_75_/A1}] -activity 0.373 -duty 0.745
set_power_activity -pins [get_pins {_75_/A2}] -activity 0.406 -duty 0.746
set_power_activity -pins [get_pins {_75_/B1}] -activity 0.13 -duty 0.93
set_power_activity -pins [get_pins {_75_/Y}] -activity 0.232 -duty 0.128
report_activity_annotation
puts "===POWER==="
report_power -format json -digits 9
