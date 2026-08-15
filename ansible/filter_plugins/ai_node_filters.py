"""Custom, dependency-free filters for Local AI Node playbooks."""

from __future__ import annotations

import math
import re
from typing import Any


def memory_plan(visible_gib: Any, profile: Any) -> dict[str, int | str | None]:
    """Return a conservative TTM plan based on visible and nominal RAM."""
    visible = float(visible_gib)
    selected = str(profile)
    if visible <= 0:
        raise ValueError("visible memory must be greater than zero")

    nominal = int(math.ceil(visible / 8) * 8)
    if selected == "balanced":
        target = math.floor(nominal * 0.75)
    elif selected == "large":
        target = math.floor(nominal * 0.90)
    elif selected == "maximum":
        target = nominal - max(8, math.ceil(nominal * 0.10))
    elif selected == "system":
        target = None
    elif re.fullmatch(r"[1-9][0-9]*", selected):
        target = int(selected)
        if target > math.floor(visible):
            raise ValueError(
                f"custom TTM target {target} GiB exceeds {visible:.1f} GiB visible to Ubuntu"
            )
    else:
        raise ValueError(f"unsupported memory profile: {selected}")

    return {"profile": selected, "nominalGiB": nominal, "targetGiB": target}


class FilterModule:
    def filters(self) -> dict[str, Any]:
        return {"ai_node_memory_plan": memory_plan}
