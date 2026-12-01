from __future__ import annotations

from .. import sysmon
from .registry import ActionResult, Param, action


@action("system_status", "Sistem durumu", "CPU, RAM, GPU ve disk kullanımını gösterir.",
        [Param("what", "str", False, "all", "all|cpu|ram|gpu|disk", ("all", "cpu", "ram", "gpu", "disk"))])
def system_status(ctx, what="all"):
    s = sysmon.snapshot(include_gpu=what in ("all", "gpu"))
    return ActionResult(True, sysmon.format_status(s, what), s)
