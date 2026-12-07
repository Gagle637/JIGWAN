from reports.jsonpath import MISSING, lookup_path


def test_lookup_path_follows_nested_dict_keys():
    assert lookup_path("green.ratio_pct", {"green": {"ratio_pct": 23.4}}) == 23.4


def test_lookup_path_follows_list_index():
    data = {"trades": {"monthly": [{"count": 1}, {"count": 2}]}}

    assert lookup_path("trades.monthly.1.count", data) == 2


def test_lookup_path_missing_key_returns_missing_sentinel():
    assert lookup_path("no.such.key", {"no": {}}) is MISSING


def test_lookup_path_out_of_range_index_returns_missing():
    assert lookup_path("trades.monthly.5.count", {"trades": {"monthly": [{"count": 1}]}}) is MISSING


def test_lookup_path_null_value_is_returned_not_missing():
    assert lookup_path("crime", {"crime": None}) is None
