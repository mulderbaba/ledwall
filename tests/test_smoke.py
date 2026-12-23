import ledwall


def test_version_is_set():
    assert ledwall.__version__


def test_priority_order():
    assert ledwall.PRIORITY[0] == "alert"
    assert ledwall.PRIORITY[-1] == "manual"
