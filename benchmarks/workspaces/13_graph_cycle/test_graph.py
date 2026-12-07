from graph import has_cycle


def test_diamond_dag_no_cycle():
    dag = {"A": ["B", "C"], "B": ["D"], "C": ["D"], "D": []}
    assert has_cycle(dag) is False


def test_real_cycle():
    cyclic = {"A": ["B"], "B": ["C"], "C": ["A"]}
    assert has_cycle(cyclic) is True
