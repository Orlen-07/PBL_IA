"""Prueba anti-fuga (D1). Solo usa archivos versionados, así que corre en CI."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "tools"))
from make_splits import EXCLUDED, K, SPLITS, assign_folds, data_hash, read_manifest  # noqa: E402

ROWS = read_manifest()
BY_PATH = {r["ruta"]: r for r in ROWS}
DATA = json.loads(SPLITS.read_text(encoding="utf-8"))


def test_hash_matches_manifest():
    assert DATA["data_hash"] == data_hash(ROWS)


def test_no_group_in_two_folds():
    groups = [{BY_PATH[p]["grupo_final"] for p in f["val"]} for f in DATA["folds"]]
    assert len(groups) == K
    for fold, found in zip(DATA["folds"], groups):
        assert found == set(fold["grupos"]) and len(found) == 2
    assert sum(map(len, groups)) == len(set().union(*groups))


def test_every_image_exactly_once():
    used = [p for f in DATA["folds"] for p in f["val"]]
    assert len(used) == len(set(used))
    assert sorted(used + DATA["excluidas"]) == sorted(BY_PATH)


def test_group_photos_excluded():
    assert len(DATA["excluidas"]) == 12
    assert all(BY_PATH[p]["grupo_final"] == EXCLUDED for p in DATA["excluidas"])
    assert all(BY_PATH[p]["grupo_final"] != EXCLUDED for f in DATA["folds"] for p in f["val"])


def test_merges():
    for r in ROWS:
        expected = {"M03": "M03_04", "M04": "M03_04", "M07": "M07_08", "M08": "M07_08"}
        assert r["grupo_final"] == expected.get(r["grupo"], r["grupo"])


def test_no_identical_image_across_folds():
    seen = {}
    for r in ROWS:
        if r["grupo_final"] != EXCLUDED:
            assert seen.setdefault(r["sha256"], r["pliegue"]) == r["pliegue"]


def test_manifest_and_assignment_are_consistent():
    folds = assign_folds(ROWS)
    assert [list(f) for f in folds] == [f["grupos"] for f in DATA["folds"]]
    for f in DATA["folds"]:
        assert all(BY_PATH[p]["pliegue"] == str(f["pliegue"]) for p in f["val"])
