from types import SimpleNamespace

from reports import tools as tools_module
from reports.tools import TOOLS


def test_tools_has_only_assigned_elementary_school():
    assert [t.name for t in TOOLS] == ["assigned_elementary_school"]


def test_assigned_elementary_school_func_delegates_to_find_assigned_elementary_school(monkeypatch):
    building = object()
    report = SimpleNamespace(building=building)
    expected = {"zone_name": "한밭초통학구역", "is_shared": False, "schools": []}
    captured = {}

    def fake_find(b):
        captured["building"] = b
        return expected

    monkeypatch.setattr(tools_module, "find_assigned_elementary_school", fake_find)

    tool = TOOLS[0]
    result = tool.func(report)

    assert captured["building"] is building
    assert result is expected
