#!/usr/bin/env python3
"""Launch the 2x mux-tree study's parallel batch legs with pinned klt."""
import argparse
import fcntl
import hashlib
import json
import runpy
import sys
from importlib import metadata
from pathlib import Path

HERE = Path(__file__).resolve().parent
KLT_VERSION = "0.10.9"
SPLIT_GRID = {"mos_tt": 2, "mos_ff": 2, "mos_ss": 4}


def input_fingerprint(request_path, request, request_bytes, split_grid):
    """Hash the study request and the circuit and model files klt will stage."""
    from klayout_tools import sim_staging as staging

    if not staging.stage_model_inputs_requested(request):
        raise ValueError("the study requires options.stage_model_inputs: true")
    request_dir = request_path.parent
    netlist = request_dir / request["cells"][0]["netlist"]
    job = staging.stage_sim_job(
        request, str(netlist), request_dir=str(request_dir), backend="batch",
        netlist_staged_name="netlist.cir", reserved_names=("request.json",),
    )
    if job.netlist.host_resolved or staging.runner_resolved_osdi(job.request, str(request_dir)):
        raise ValueError("the study requires batch staging of all circuit and model inputs")
    circuit = [
        (file.staged_name, hashlib.sha256(Path(file.source_path).read_bytes()).hexdigest())
        for file in job.netlist.files
    ]
    inputs = {
        "request": hashlib.sha256(request_bytes).hexdigest(),
        "circuit": circuit,
        "models": [asset.to_json() for asset in job.model_assets],
        "klt": KLT_VERSION,
        "split_grid": split_grid,
    }
    return hashlib.sha256(json.dumps(inputs, sort_keys=True).encode()).hexdigest()


def run(request_path, scratch, *, timeout_s=3000):
    if metadata.version("klayout-tools") != KLT_VERSION:
        raise ValueError(f"use the study's pinned klayout-tools {KLT_VERSION} interpreter")

    from klayout_tools import characterize

    request_path = request_path.resolve()
    request_bytes = request_path.read_bytes()
    request = json.loads(request_bytes)
    split_grid = SPLIT_GRID[request["corner"]["process"]]
    fingerprint = input_fingerprint(request_path, request, request_bytes, split_grid)
    outdir = scratch.resolve() / fingerprint
    outdir.mkdir(parents=True, exist_ok=True)
    original_builder = characterize._build_sim_request
    original_runner = characterize.run_cell_legs

    def build_sim_request(**kwargs):
        leg = original_builder(**kwargs)
        # 0.10.9 resolves the PDK-relative preload but drops the staging flag.
        leg["options"]["stage_model_inputs"] = kwargs["request"]["options"]["stage_model_inputs"]
        return leg

    # Both the parallel launch and klt's collect pass use the same leg files.
    # Serialize invocations for this fingerprint to keep those files consistent.
    with (outdir / ".lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as exc:
            raise ValueError(f"characterization is already using {outdir}") from exc
        print(f"Characterization scratch: {outdir}", file=sys.stderr, flush=True)
        try:
            runpy.run_path(str(HERE.parent / "mux_tree_360" / "parallel_legs.py"))
            characterize._build_sim_request = build_sim_request
            return characterize.run_characterize(
                str(request_path), outdir=str(outdir), lib_path=str(outdir / "characterized.lib"),
                backend="batch", resume=True, capacity_wait_s=600, timeout_s=timeout_s,
                split_grid=split_grid,
            )
        finally:
            characterize._build_sim_request = original_builder
            characterize.run_cell_legs = original_runner


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("request", type=Path)
    parser.add_argument("--scratch", type=Path, required=True)
    parser.add_argument("--timeout-s", type=float, default=3000)
    args = parser.parse_args()
    try:
        from klayout_tools.characterize import CharacterizeError
        from klayout_tools.sim_errors import SimError
    except ImportError:
        parser.exit(1, f"use the study's pinned klayout-tools {KLT_VERSION} interpreter\n")
    try:
        report = run(args.request, args.scratch, timeout_s=args.timeout_s)
    except (OSError, ValueError, CharacterizeError, SimError) as exc:
        parser.exit(1, f"{exc}\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
