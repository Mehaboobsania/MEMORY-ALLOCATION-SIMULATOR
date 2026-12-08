"""Core memory-allocation simulator.

Simulates a single contiguous memory region and classic contiguous-allocation
strategies. No original project details existed in the repository; this is a
clean, standard implementation (see README).
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Optional

STRATEGIES = ("first-fit", "best-fit", "worst-fit", "next-fit")


@dataclass
class Block:
    """One contiguous region of memory."""

    start: int
    size: int
    allocated: bool = False
    name: Optional[str] = None

    @property
    def end(self) -> int:
        return self.start + self.size


class MemorySimulator:
    """Simulate contiguous memory allocation with pluggable strategies."""

    def __init__(self, memory_size: int = 100, strategy: str = "first-fit") -> None:
        if not isinstance(memory_size, int) or memory_size <= 0:
            raise ValueError("memory_size must be a positive integer")
        if strategy not in STRATEGIES:
            raise ValueError(f"unknown strategy {strategy!r}; choose one of {STRATEGIES}")
        self.memory_size = memory_size
        self.strategy = strategy
        self.blocks: list[Block] = [Block(0, memory_size, False, None)]
        self.events: list[dict] = []
        self._next_fit_start = 0

    # ------------------------------------------------------------------ utils
    def _ordered_indices(self) -> list[int]:
        return sorted(range(len(self.blocks)), key=lambda i: self.blocks[i].start)

    def _names_in_use(self) -> set[str]:
        return {b.name for b in self.blocks if b.allocated and b.name is not None}

    def _find_free_index(self, size: int, strategy: str) -> Optional[int]:
        candidates = [
            i for i, b in enumerate(self.blocks) if not b.allocated and b.size >= size
        ]
        if not candidates:
            return None

        if strategy == "first-fit":
            return min(candidates, key=lambda i: self.blocks[i].start)

        if strategy == "best-fit":
            return min(
                candidates,
                key=lambda i: (self.blocks[i].size - size, self.blocks[i].start),
            )

        if strategy == "worst-fit":
            return max(
                candidates,
                key=lambda i: (self.blocks[i].size - size, -self.blocks[i].start),
            )

        if strategy == "next-fit":
            ordered = self._ordered_indices()
            ahead = [i for i in ordered if self.blocks[i].start >= self._next_fit_start]
            behind = [i for i in ordered if self.blocks[i].start < self._next_fit_start]
            for i in ahead + behind:
                if i in candidates:
                    return i
            return None

        raise ValueError(f"unknown strategy {strategy!r}")

    def _merge_free_blocks(self) -> None:
        merged: list[Block] = []
        for block in sorted(self.blocks, key=lambda b: b.start):
            if (
                merged
                and not merged[-1].allocated
                and not block.allocated
                and merged[-1].end == block.start
            ):
                merged[-1].size += block.size
            else:
                merged.append(replace(block))
        self.blocks = merged

    def _record(self, action: str, name: str, size: int, success: bool, **extra) -> None:
        event = {
            "action": action,
            "name": name,
            "size": size,
            "success": success,
            **extra,
        }
        self.events.append(event)

    # ------------------------------------------------------------------- core
    def allocate(
        self, name: str, size: int, strategy: Optional[str] = None
    ) -> bool:
        """Allocate ``size`` units to ``name``; return success.

        ``strategy`` overrides the simulator default for this call.
        """
        if not name or not name.strip():
            raise ValueError("name must be a non-empty string")
        if not isinstance(size, int) or size <= 0:
            raise ValueError("size must be a positive integer")
        if name in self._names_in_use():
            raise ValueError(f"name {name!r} is already allocated")

        strat = strategy or self.strategy
        if strat not in STRATEGIES:
            raise ValueError(f"unknown strategy {strat!r}; choose one of {STRATEGIES}")

        i = self._find_free_index(size, strat)
        if i is None:
            self._record(
                "allocate", name, size, False, strategy=strat, reason="insufficient contiguous memory"
            )
            return False

        block = self.blocks[i]
        original_start = block.start
        remainder = block.size - size
        if remainder > 0:
            self.blocks[i] = Block(original_start, size, True, name)
            self.blocks.insert(i + 1, Block(original_start + size, remainder, False, None))
        else:
            block.allocated = True
            block.name = name

        if strat == "next-fit":
            self._next_fit_start = original_start

        self._record("allocate", name, size, True, strategy=strat, start=original_start)
        return True

    def free(self, name: str) -> bool:
        """Release the allocation called ``name``; return whether it existed."""
        for block in self.blocks:
            if block.allocated and block.name == name:
                size = block.size
                block.allocated = False
                block.name = None
                self._merge_free_blocks()
                self._record("free", name, size, True)
                return True
        self._record("free", name, 0, False, reason="no such allocation")
        return False

    def compact(self) -> int:
        """Move allocated blocks down to eliminate external fragmentation.

        Returns the number of allocated blocks that moved. Contents are not
        modelled; only block placement changes.
        """
        allocated = sorted(
            (b for b in self.blocks if b.allocated), key=lambda b: b.start
        )
        moved = 0
        new_blocks: list[Block] = []
        offset = 0
        for block in allocated:
            if block.start != offset:
                moved += 1
            new_blocks.append(Block(offset, block.size, True, block.name))
            offset += block.size
        if offset < self.memory_size:
            new_blocks.append(Block(offset, self.memory_size - offset, False, None))
        self.blocks = new_blocks or [Block(0, self.memory_size, False, None)]
        self._record("compact", "*", 0, True, moved=moved)
        return moved

    # ----------------------------------------------------------------- output
    def render_map(self) -> str:
        parts = []
        for b in sorted(self.blocks, key=lambda b: b.start):
            if b.allocated:
                parts.append(f"[{b.name}@{b.start}:+{b.size}]")
            else:
                parts.append(f"[FREE@{b.start}:+{b.size}]")
        return "".join(parts)

    def stats(self) -> dict:
        allocated = sum(b.size for b in self.blocks if b.allocated)
        free = self.memory_size - allocated
        free_sizes = [b.size for b in self.blocks if not b.allocated]
        largest_free = max(free_sizes) if free_sizes else 0
        external_fragmentation = (
            round(1.0 - (largest_free / free), 4) if free else 0.0
        )
        return {
            "memory_size": self.memory_size,
            "allocated": allocated,
            "free": free,
            "allocated_blocks": sum(1 for b in self.blocks if b.allocated),
            "free_blocks": len(free_sizes),
            "largest_free_block": largest_free,
            "external_fragmentation": external_fragmentation,
            "utilization": round(allocated / self.memory_size, 4),
        }

    def snapshot(self) -> dict:
        return {
            "memory_size": self.memory_size,
            "strategy": self.strategy,
            "blocks": [
                {
                    "start": b.start,
                    "size": b.size,
                    "allocated": b.allocated,
                    "name": b.name,
                }
                for b in sorted(self.blocks, key=lambda b: b.start)
            ],
            "stats": self.stats(),
            "map": self.render_map(),
        }
