from src.transform import find_skills


def test_finds_skills():
    assert find_skills("Uses SQL, Python and R daily") == ["SQL", "Python", "R"]


def test_ignores_lookalikes():
    assert find_skills("We excel at R&D") == []
