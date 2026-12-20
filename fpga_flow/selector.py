"""Flexible selection and DAG topological sorting for pipeline steps."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass

from .registry import PROFILES, STAGES, TOOLS, ToolSpec


@dataclass(frozen=True)
class SelectionSpec:
    profile: str | None = None
    select: list[str] | None = None
    exclude: list[str] | None = None
    from_ref: str | None = None
    to_ref: str | None = None
    with_deps: bool = False


def parse_csv(value: str | None) -> list[str]:
    if not value:
        return []
    return [item.strip() for item in value.split(",") if item.strip()]


def _expand_token(token: str, registry: dict[str, ToolSpec]) -> list[str]:
    if token.startswith("@"):
        tag = token[1:].lower()
        matches = [name for name, spec in registry.items() if tag in spec.tags or spec.tier == tag]
        if not matches:
            raise ValueError(f"Unknown tag selector: {token!r}")
        return matches
    if token in PROFILES:
        return list(PROFILES[token])
    if token not in registry:
        raise ValueError(f"Unknown tool selector: {token!r}")
    return [token]


def _resolve_stage_bound(ref: str, registry: dict[str, ToolSpec], *, is_end: bool) -> int:
    s = ref.strip().lower()
    if s.startswith("s") and s[1:].isdigit():
        stage = int(s[1:])
        if stage not in STAGES:
            raise ValueError(f"Unknown stage {stage}; expected 0..{max(STAGES)}")
        return stage
    if s.isdigit():
        stage = int(s)
        if stage not in STAGES:
            raise ValueError(f"Unknown stage {stage}; expected 0..{max(STAGES)}")
        return stage
    if s in registry:
        return registry[s].stage
    raise ValueError(f"Cannot resolve boundary reference {ref!r} (use tool name or stage 0..{max(STAGES)})")


def select_steps(
    available_steps: list[str],
    deps_map: dict[str, list[str]],
    spec: SelectionSpec,
    registry: dict[str, ToolSpec] | None = None,
) -> list[str]:
    """Select an ordered list of steps using profile, explicit picks, tags, excludes, and slice bounds."""
    reg = registry or TOOLS

    if spec.select:
        chosen: list[str] = []
        for tok in spec.select:
            if tok in available_steps:
                chosen.append(tok)
            else:
                chosen.extend(_expand_token(tok, reg))
        selected = set(chosen)
    elif spec.profile:
        if spec.profile not in PROFILES:
            raise ValueError(f"Unknown profile {spec.profile!r}. Choose from: {', '.join(PROFILES)}")
        if spec.profile == "custom":
            selected = set(available_steps)
        else:
            selected = set(PROFILES[spec.profile])
    else:
        selected = set(available_steps)

    if spec.from_ref is not None or spec.to_ref is not None:
        lo = _resolve_stage_bound(spec.from_ref, reg, is_end=False) if spec.from_ref else 0
        hi = _resolve_stage_bound(spec.to_ref, reg, is_end=True) if spec.to_ref else max(STAGES)
        if lo > hi:
            raise ValueError(f"Invalid slice: --from ({lo}) is after --to ({hi})")
        selected = {
            name
            for name in selected
            if name in reg and lo <= reg[name].stage <= hi
        }
        # If explicit tool boundary names were given, ensure fine-grained slice order too
        if spec.from_ref in reg:
            from_stage = reg[spec.from_ref].stage
            selected = {n for n in selected if reg[n].stage > from_stage or n == spec.from_ref or (n in available_steps and available_steps.index(n) >= available_steps.index(spec.from_ref))} if spec.from_ref in available_steps else selected
        if spec.to_ref in reg:
            to_stage = reg[spec.to_ref].stage
            selected = {n for n in selected if reg[n].stage < to_stage or n == spec.to_ref or (n in available_steps and available_steps.index(n) <= available_steps.index(spec.to_ref))} if spec.to_ref in available_steps else selected

    if spec.with_deps:
        changed = True
        while changed:
            changed = False
            for name in list(selected):
                for dep in deps_map.get(name, []):
                    if dep not in selected:
                        selected.add(dep)
                        changed = True

    if spec.exclude:
        excluded: set[str] = set()
        for tok in spec.exclude:
            if tok in available_steps:
                excluded.add(tok)
            else:
                excluded.update(_expand_token(tok, reg))
        selected -= excluded

    return topo_sort(sorted(selected), deps_map, reg)


def topo_sort(
    nodes: list[str],
    deps_map: dict[str, list[str]],
    registry: dict[str, ToolSpec] | None = None,
) -> list[str]:
    """Deterministic Kahn topological sort ordered by stage then original name."""
    reg = registry or TOOLS
    node_set = set(nodes)
    indeg: dict[str, int] = {n: 0 for n in nodes}
    children: dict[str, list[str]] = {n: [] for n in nodes}

    for n in nodes:
        for d in deps_map.get(n, []):
            if d in node_set:
                indeg[n] += 1
                children[d].append(n)

    def sort_key(n: str) -> tuple[int, str]:
        return (reg[n].stage if n in reg else 50, n)

    ready = deque(sorted((n for n, deg in indeg.items() if deg == 0), key=sort_key))
    result: list[str] = []

    while ready:
        cur = ready.popleft()
        result.append(cur)
        next_ready: list[str] = []
        for ch in children[cur]:
            indeg[ch] -= 1
            if indeg[ch] == 0:
                next_ready.append(ch)
        if next_ready:
            combined = sorted(list(ready) + next_ready, key=sort_key)
            ready = deque(combined)

    if len(result) != len(node_set):
        remaining = sorted(node_set - set(result))
        raise ValueError(f"Dependency cycle detected among steps: {', '.join(remaining)}")
    return result
