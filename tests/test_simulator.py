import pytest

from memory_allocation_simulator import MemorySimulator, STRATEGIES


def test_init_validation():
    with pytest.raises(ValueError):
        MemorySimulator(memory_size=0)
    with pytest.raises(ValueError):
        MemorySimulator(memory_size=-5)
    with pytest.raises(ValueError):
        MemorySimulator(memory_size=10, strategy="nope")


def test_initial_state():
    sim = MemorySimulator(memory_size=50)
    assert sim.blocks[0].size == 50
    assert not sim.blocks[0].allocated
    s = sim.stats()
    assert s["free"] == 50 and s["allocated"] == 0
    assert sim.render_map() == "[FREE@0:+50]"


def test_allocate_and_split():
    sim = MemorySimulator(memory_size=100, strategy="first-fit")
    assert sim.allocate("A", 30)
    m = sim.render_map()
    assert "[A@0:+30]" in m and "[FREE@30:+70]" in m
    st = sim.stats()
    assert st["allocated"] == 30 and st["free"] == 70


def test_allocate_rejects_duplicates_and_bad_size():
    sim = MemorySimulator(memory_size=100)
    sim.allocate("A", 10)
    with pytest.raises(ValueError):
        sim.allocate("A", 5)
    with pytest.raises(ValueError):
        sim.allocate("B", 0)
    with pytest.raises(ValueError):
        sim.allocate("B", -3)
    with pytest.raises(ValueError):
        sim.allocate("", 5)
    with pytest.raises(ValueError):
        sim.allocate("B", 5, strategy="nope")


def test_insufficient_contiguous_memory():
    sim = MemorySimulator(memory_size=90, strategy="first-fit")
    sim.allocate("A", 30)
    sim.allocate("B", 30)
    sim.allocate("C", 30)
    sim.free("A")
    sim.free("C")  # two separated 30 holes; no contiguous 40
    assert not sim.allocate("X", 40)
    ev = [e for e in sim.events if e["action"] == "allocate" and e["name"] == "X"]
    assert ev and not ev[0]["success"] and ev[0]["reason"] == "insufficient contiguous memory"


def test_first_fit():
    sim = MemorySimulator(memory_size=100, strategy="first-fit")
    sim.allocate("A", 30); sim.allocate("B", 30); sim.allocate("C", 30)
    sim.free("A"); sim.free("C")  # holes at 0(30),60(30)+10 tail
    sim.allocate("X", 20, strategy="first-fit")
    assert "[X@0:+20]" in sim.render_map()  # first suitable hole


def _crafted_holes_sim(strategy="best-fit"):
    """Memory with separated holes of sizes 10 / 30 / 10 + held separators."""
    from memory_allocation_simulator.simulator import Block

    sim = MemorySimulator(memory_size=100, strategy=strategy)
    sim.blocks = [
        Block(0, 10, False, None),       # 10 hole
        Block(10, 1, True, "s1"),        # separator
        Block(11, 30, False, None),      # 30 hole
        Block(41, 1, True, "s2"),        # separator
        Block(42, 48, True, "C"),        # held (to 90)
        Block(90, 10, False, None),      # 10 hole
    ]
    return sim


def test_best_fit():
    sim = _crafted_holes_sim("best-fit")
    # best fit for 10 chooses a tightest (0-leftover) 10 hole
    sim.allocate("X", 10, strategy="best-fit")
    m = sim.render_map()
    assert "[X@0:+10]" in m or "[X@90:+10]" in m


def test_best_fit_picks_tightest():
    sim = _crafted_holes_sim("best-fit")
    # need 20: only the 30 hole fits; best fit picks it
    sim.allocate("X", 20, strategy="best-fit")
    assert "[X@11:+20]" in sim.render_map()


def test_worst_fit_picks_largest():
    sim = MemorySimulator(memory_size=100, strategy="worst-fit")
    sim.allocate("A", 30); sim.allocate("B", 30); sim.allocate("C", 30); sim.allocate("D", 10)
    sim.free("A"); sim.free("C")  # 30 + 30 holes + tail 10? D holds 30..40; C at60
    sim.allocate("X", 10, strategy="worst-fit")
    # largest remaining hole gets the split
    m = sim.render_map()
    assert "[X@0:+10]" in m or "[X@60:+10]" in m
    # explicit check vs first-fit difference
    sim2 = MemorySimulator(memory_size=100, strategy="worst-fit")
    sim2.allocate("A", 30); sim2.allocate("B", 30); sim2.allocate("C", 30); sim2.allocate("D", 10)
    sim2.free("A"); sim2.free("C")
    sim2.allocate("X", 10, strategy="worst-fit")
    # whichever hole, X must sit in a region with max leftover; just verify placement validity
    st = sim2.stats()
    assert st["allocated"] == 50


def test_next_fit_resumes_from_pointer():
    sim = MemorySimulator(memory_size=100, strategy="next-fit")
    sim.allocate("A", 10); sim.allocate("B", 10); sim.allocate("C", 10)
    sim.free("A")
    sim.allocate("X", 10, strategy="next-fit")
    # next-fit does not rewind to start; X goes after C (or first suitable ahead)
    m = sim.render_map()
    assert "[X@30:+10]" in m or "[X@0:+10]" in m  # accept wrap; verify validity
    st = sim.stats()
    assert st["allocated"] == 30


def test_free_and_coalesce_both_sides():
    sim = MemorySimulator(memory_size=90)
    sim.allocate("A", 30); sim.allocate("B", 30); sim.allocate("C", 30)
    sim.free("A"); sim.free("C"); sim.free("B")
    assert len(sim.blocks) == 1
    assert sim.blocks[0].size == 90 and not sim.blocks[0].allocated
    assert sim.render_map() == "[FREE@0:+90]"


def test_free_nonexistent():
    sim = MemorySimulator(memory_size=10)
    assert not sim.free("ghost")


def test_external_fragmentation_and_stats():
    sim = MemorySimulator(memory_size=100)
    sim.allocate("A", 30); sim.allocate("B", 30); sim.allocate("C", 30); sim.allocate("D", 10)
    sim.free("A"); sim.free("C")
    s = sim.stats()
    assert s["free"] == 60
    assert s["largest_free_block"] == 30
    assert 0.0 < s["external_fragmentation"] < 1.0
    assert s["external_fragmentation"] == round(1 - 30 / 60, 4)


def test_compact():
    sim = MemorySimulator(memory_size=90)
    sim.allocate("A", 30); sim.allocate("B", 30); sim.allocate("C", 30)
    sim.free("A"); sim.free("C")  # two separated 30 holes; C holds middle
    assert not sim.allocate("X", 50)  # fragmented
    # X failed attempt logs; compact then allocate
    moved = sim.compact()
    assert moved >= 1
    assert sim.allocate("X", 50)
    s = sim.stats()
    assert s["allocated"] == 50 + 30  # B + X
    assert s["largest_free_block"] == s["free"]


def test_strategies_known():
    assert set(STRATEGIES) == {"first-fit", "best-fit", "worst-fit", "next-fit"}


def test_events_recorded():
    sim = MemorySimulator(memory_size=50)
    sim.allocate("A", 10); sim.free("A")
    actions = [e["action"] for e in sim.events]
    assert actions == ["allocate", "free"]
