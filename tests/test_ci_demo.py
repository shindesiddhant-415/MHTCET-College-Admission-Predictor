def test_ci_demo():
    expected = 5
    actual = 2 + 2

    assert actual == expected, "Intentional CI failure"
