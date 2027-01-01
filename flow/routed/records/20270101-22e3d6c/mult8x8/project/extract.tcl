read_liberty $SCRATCH/ihp-sg13cmos5l/files/project.lib
read_db $SCRATCH/mult8x8-project/out/mult8x8_route.odb
define_process_corner -ext_model_index 0 X
extract_parasitics -ext_model_file $SCRATCH/ihp-sg13cmos5l/files/rcx.rules
write_spef $SCRATCH/mult8x8-project/mult8x8.spef
