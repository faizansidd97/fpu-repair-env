# fpu-repair (verifiers taskset)

Four Harbor RTL repair tasks on the dawsonjon/fpu IEEE 754 library (Verilog), as a verifiers v1
taskset. Each task is graded in a separate verifier box that simulates the agent's RTL against
an exact reference; the reward is 1.0 only if every graded module is right on every vector.

| Task | Modules | Bugs |
| --- | --- | --- |
| fpu-mul-round | double_multiplier | 1 real |
| fpu-add-cancel | double_adder | 1 real, 1 synthetic |
| fpu-convert | double_to_float, int_to_float | 3 real (one module), 1 synthetic |
| fpu-release | all 12 modules | 3 real, 4 synthetic, in 7 modules |

The tasks need pre-built images. Build and push them once from the source repository:

    bash tools/push_images.sh ghcr.io/<owner>/fpu-repair v1

then point the taskset at that registry:

    [env.taskset]
    registry = "ghcr.io/<owner>/fpu-repair"
    tag = "v1"
    tasks = ["fpu-release"]        # optional subset

The reward is `reward`; the other keys of reward.json (lint, ports, synth, sim_complete,
vectors, mismatches and fail_<module>_<class> counts) are metrics.
