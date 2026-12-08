# MEMORY-ALLOCATION-SIMULATOR

A complete, self-contained **memory-allocation simulator** for contiguous memory.

> **Provenance / honesty:** the original repository contained **no source code,
> detailed documentation, specification, or examples** — only an empty title
> `README.md`. Nothing original is being restored. This is a clean, standard
> implementation with my own scope + defaults. If you have a specific original
> spec (algorithms, memory model, input/output format, language, UI,
> visualization, fragmentation metrics, workloads), share it and it can be
> matched or replaced.

---

## What it does

Models a single contiguous memory region of `N` units. Allocations have a name
and a size; allocated/free regions are tracked as contiguous blocks. Supported
classic **allocation strategies**:

| Strategy   | Picks the…                                             |
|------------|---------------------------------------------------------|
| `first-fit`| first free block that is large enough                   |
| `best-fit` | smallest free block that still fits (least leftover)    |
| `worst-fit`| largest free block that fits (most leftover)            |
| `next-fit` | first fit scanning from where the last allocation left  |

Operations:

- `allocate(name, size, strategy=None)` — split a free block if larger; returns success; rejects duplicate names / non-positive sizes / unknown strategy.
- `free(name)` — release; **coalesce** adjacent free blocks on both sides.
- `compact()` — relocate allocated blocks to the start to remove external fragmentation.
- `render_map()`, `stats()`, `snapshot()`, `events` — inspection.
- **Stats:** total, allocated, free, block counts, largest free block, **external fragmentation** (`1 - largest_free / total_free`), utilization.

---

## Requirements

- Python **3.9+** (standard library only; no third-party runtime deps).
- `pytest` for tests.

## Install / run

```sh
# from repo root
pip install -e .            # optional; console script 'memory-allocation-simulator'

# run built-in scenario
python -m memory_allocation_simulator --memory 100 --strategy first-fit
python -m memory_allocation_simulator --memory 100 --strategy best-fit --json

# run a trace file
python -m memory_allocation_simulator trace examples/trace.txt
cat examples/trace.txt | python -m memory_allocation_simulator trace -

# interactive shell
python -m memory_allocation_simulator shell
```

### CLI options

```
--memory N      total memory units (default 100)
--strategy      first-fit | best-fit | worst-fit | next-fit (default first-fit)
--json          print final snapshot as JSON
modes: demo (default) | trace FILE | shell
```

### Trace commands

```
alloc NAME SIZE   /   allocate NAME SIZE   allocate NAME units
free NAME                                    release NAME
compact                                      compact memory
map                                          print memory map
stats                                        print stats
snapshot                                     print full snapshot
events                                       print event log
# comment                                    (and blank lines ignored)
```

### Library use

```python
from memory_allocation_simulator import MemorySimulator

sim = MemorySimulator(memory_size=100, strategy="best-fit")
sim.allocate("A", 30)
sim.allocate("B", 20)
sim.free("A")
sim.allocate("C", 15)
print(sim.render_map())
print(sim.stats())
sim.compact()
```

Memory-map rendering, e.g. `[A@0:+30][FREE@30:+70]`, reads
`[NAME@start:+size]` / `[FREE@start:+size]`.

---

## Tests

```sh
python -m pytest -q
```

Coverage: validation; splitting; first/best/worst/next-fit; insufficient
contiguous memory; duplicate names; `free` + both-side coalescing; failed
frees; fragmentation + stats; `compact`; event log; CLI smoke.

## Project structure

```
memory_allocation_simulator/
  __init__.py
  simulator.py      core Block + MemorySimulator
  cli.py            argparse CLI + trace + shell
  __main__.py       python -m entry
tests/
  test_simulator.py
  test_cli.py
examples/
  trace.txt
pyproject.toml      packaging + console script
```

## Scope / known limitations

- Contiguous-allocation teaching simulator, not an OS kernel allocator; no
  real memory reads/writes, process lifetimes, paging, segmentation, caching,
  or concurrency.
- `compact()` moves blocks logically; block *contents* aren't modelled.
- No original spec existed in the repo; defaults + scope are my own.
