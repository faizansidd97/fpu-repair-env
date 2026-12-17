"""fpu-repair: four Harbor RTL repair tasks on the dawsonjon/fpu floating-point library.

The task directories ship with this package (they are the same Harbor 0.24.0 tasks that
`harbor run -p tasks/<name>` runs). Each task has an agent image (environment/Dockerfile) and a
separate verifier image (tests/Dockerfile, which bundles /tests); verifiers needs both as
pullable images, so `registry` must name where they were pushed (see tools/push_images.sh in
the source repository). Images are named <registry>/<task>:<tag> and
<registry>/<task>-verifier:<tag>.
"""
import tomllib
from pathlib import Path

import verifiers.v1 as vf
from verifiers.v1.tasksets.harbor import HarborConfig, HarborTask, HarborTaskset
from verifiers.v1.tasksets.harbor.taskset import parse_task

TASKS = ("fpu-mul-round", "fpu-add-cancel", "fpu-convert", "fpu-release")


def tasks_root() -> Path:
    """The bundled task directories: inside the wheel, or the repo's tasks/ in a checkout."""
    here = Path(__file__).resolve().parent
    for root in (here / "tasks", here.parent.parent / "tasks"):
        if all((root / name / "task.toml").is_file() for name in TASKS):
            return root
    raise FileNotFoundError("fpu-repair task directories not found")


class FpuRepairConfig(HarborConfig):
    registry: str | None = None
    """Image registry prefix the task images were pushed to, e.g. "ghcr.io/<owner>/fpu-repair"."""
    tag: str = "v1"
    """Image tag (or pin a digest per run by pushing a new tag)."""
    # The tasks only ship Dockerfiles; their pre-built images are set in load().
    ignore_dockerfile: bool = True


class FpuRepairTaskset(HarborTaskset, vf.Taskset[HarborTask, FpuRepairConfig]):
    def load(self) -> list[HarborTask]:
        if not self.config.registry:
            raise ValueError(
                "set env.taskset.registry to the registry holding the fpu-repair images "
                "(built and pushed with tools/push_images.sh)"
            )
        root = tasks_root()
        names = [n for n in TASKS if self.config.tasks is None or n in self.config.tasks]
        if not names:
            raise ValueError(f"no fpu-repair tasks match {self.config.tasks}")
        out = []
        for idx, name in enumerate(names):
            data = parse_task(root / name, idx, self.config)
            timeout = data.timeout
            if timeout.scoring is None:
                # keep the grader's own bound even when agent timeouts are ignored
                toml = tomllib.loads((root / name / "task.toml").read_text())
                limit = toml["verifier"]["timeout_sec"] * self.config.timeout_multiplier
                timeout = timeout.model_copy(update={"scoring": limit})
            task = HarborTask(data, self.config.task)
            out.append(task.with_data(
                timeout=timeout,
                image=f"{self.config.registry}/{name}:{self.config.tag}",
                verifier_image=f"{self.config.registry}/{name}-verifier:{self.config.tag}",
                # the workspace is baked into the image; do not copy environment/ over it
                upload_environment=False,
            ))
        return out
