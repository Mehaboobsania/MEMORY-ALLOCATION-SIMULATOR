import json

from memory_allocation_simulator.cli import main


def test_cli_demo_json(capsys):
    rc = main(["--memory", "100", "--strategy", "first-fit", "--json"])
    assert rc == 0
    out = capsys.readouterr().out
    # find first JSON object starting at a line with '{'
    start = out.index("{")
    snap = json.loads(out[start:])
    assert snap["memory_size"] == 100
    assert snap["stats"]["memory_size"] == 100
    assert isinstance(snap["blocks"], list)


def test_cli_trace_file(capsys, tmp_path):
    trace = tmp_path / "t.txt"
    trace.write_text(
        "alloc A 30\nalloc B 20\nfree A\nalloc C 15\nmap\nstats\n", encoding="utf-8"
    )
    rc = main(["--memory", "100", "trace", str(trace)])
    assert rc == 0
    out = capsys.readouterr().out
    assert "allocate A 30: OK" in out
    assert "free A: OK" in out


def test_cli_unknown_strategy_rejected():
    try:
        main(["--strategy", "nope"])
    except SystemExit as e:
        assert e.code != 0
    else:
        raise AssertionError("expected SystemExit for bad strategy")
