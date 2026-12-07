from flatten import flatten_dict


def test_deep_flatten():
    data = {"a": {"b": {"c": 1}}, "x": 2}
    assert flatten_dict(data) == {"a.b.c": 1, "x": 2}


def test_empty_dict():
    assert flatten_dict({}) == {}
