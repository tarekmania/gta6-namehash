import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from joaat import joaat_exact, joaat_feed, joaat_finish
from namehash import vocabulary, guess_names, run_guess


def test_incremental_joaat_matches():
    for s in ["", "C", "CPedModelInfo", "ped_model_info"]:
        assert joaat_finish(joaat_feed(0, s)) == joaat_exact(s)
    assert joaat_finish(joaat_feed(joaat_feed(0, "CMlo"), "RoomDef")) == 0x0B1811F1


def test_vocabulary_splits_camel_and_snake():
    words = vocabulary([["CPedModelInfo", "ped_model", "PED_COMPONENT"]], 10)
    assert words[0] == "ped" and "model" in words and "info" in words
    assert "component" in words


def test_guess_finds_each_style():
    words = ["ped", "model", "info"]
    want = {joaat_exact(n): n for n in
            ["CPedModel", "pedModel", "ped_model", "pedmodel", "PED_MODEL", "m_info"]}
    found = {h: n for h, n, _ in guess_names(want, words, ["", "C", "m_"],
                                              ["pascal", "camel", "snake", "lower", "upper"], 2)}
    assert found == want


def test_guess_counts_every_name_tried():
    gen = guess_names({}, ["a1", "b2", "c3"], [""], ["lower"], 2)
    try:
        next(gen)
    except StopIteration as stop:
        assert stop.value == 3 + 3 * 2


def test_control_run_separates_real_from_chance():
    target = joaat_exact("CMloRoomDef")
    hits, n_control, tried = run_guess([target], ["mlo", "room", "def"], ["C"], ["pascal"], 3)
    assert [n for _, n, _ in hits] == ["CMloRoomDef"]
    assert n_control == 0 and tried == 3 + 6 + 6


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn(); print("ok", name)
    print("all guess tests pass")
