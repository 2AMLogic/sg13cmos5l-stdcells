read_liberty $SCRATCH/ihp-sg13cmos5l/files/pdk_restricted.lib
read_db $SCRATCH/mult8x8-pdk_restricted/out/mult8x8_route.odb
define_process_corner -ext_model_index 0 X
extract_parasitics -ext_model_file $SCRATCH/ihp-sg13cmos5l/files/rcx.rules
write_spef $SCRATCH/mult8x8-pdk_restricted/mult8x8.spef
set n 0
set u 0
foreach net [[ord::get_db_block] getNets] {
  if {[$net getSigType] in {POWER GROUND}} continue
  if {[llength [$net getITerms]] + [llength [$net getBTerms]] < 2} continue
  incr n
  if {[$net getWire] eq "NULL"} { incr u; puts "KLT_UNROUTED [$net getName]" }
}
puts "KLT_NETS $n UNROUTED $u INSTANCES [llength [[ord::get_db_block] getInsts]]"
