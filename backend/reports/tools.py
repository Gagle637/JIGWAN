"""질문형(custom) 리포트의 "함수 고르기"(F10 1단계)가 고를 수 있는 함수 목록."""
from dataclasses import dataclass
from typing import Callable

from publicdata.schools import find_assigned_elementary_school


@dataclass(frozen=True)
class ToolSpec:
    name: str
    description: str
    func: Callable[[object], object]


def _run_assigned_elementary_school(report):
    return find_assigned_elementary_school(report.building)


TOOLS: list[ToolSpec] = [
    ToolSpec(
        name="assigned_elementary_school",
        description=(
            "지금 보는 건물의 통학구역에 있는 초등학교 이름과 직선거리(m)를 돌려준다. "
            "공동 통학구역이면 다닐 수 있는 학교를 모두 돌려준다. 초등학생 자녀가 있거나 "
            "곧 입학할 자녀가 있는 사람에게 필요한 정보다."
        ),
        func=_run_assigned_elementary_school,
    ),
]
