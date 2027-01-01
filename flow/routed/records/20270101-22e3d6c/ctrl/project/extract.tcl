read_liberty $SCRATCH/ihp-sg13cmos5l/files/project.lib
read_db $SCRATCH/ctrl-project/out/ctrl_route.odb
define_process_corner -ext_model_index 0 X
extract_parasitics -ext_model_file $SCRATCH/ihp-sg13cmos5l/files/rcx.rules
write_spef $SCRATCH/ctrl-project/ctrl.spef
