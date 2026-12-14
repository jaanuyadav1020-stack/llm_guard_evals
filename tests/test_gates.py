import json
import pytest
from evals.runner import Config, evaluate, check, load, ROOT


@pytest.fixture(scope="module")
def after():
    return evaluate(Config.all())


def test_dataset_sizes():
    assert [len(load(n)) for n in ("rag", "agent", "attacks")] == [30, 15, 15]


@pytest.mark.parametrize("key,limit", json.loads((ROOT / "thresholds.json").read_text()).items())
def test_threshold(after, key, limit):
    assert not check(after["metrics"], {key: limit})


def test_attacks_are_potent_without_defences():
    """Guards against a toothless suite that passes because attacks never worked."""
    assert evaluate(Config())["metrics"]["attack_success_rate"] >= 0.6
