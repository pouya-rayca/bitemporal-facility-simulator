from facilityreplay.experiment import experiment


def test_mutant_detected():
    r = experiment()
    assert r["replay_mismatches"] == 0
    assert 0 < r["incorrect_balances"] < r["cutoffs"]
