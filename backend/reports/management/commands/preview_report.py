import json
import time
from collections import Counter
from types import SimpleNamespace

from django.core.management.base import BaseCommand, CommandError

from buildings.insight import ALLOWED_RADIUS_M
from buildings.models import Building
from reports.generation import MAX_ATTEMPTS, ReportGenerationFailed, run_generation
from reports.llm_client import ChatCompletionResult
from reports.prompts import version_for
from reports.snapshot import build_report_input
from reports.tool_planning import plan_and_run_tools

REASONING_CHOICES = ("low", "medium", "high")
PROMPT_VERSION_CHOICES = ("v1", "v2", "v3", "v4", "v5")


class Command(BaseCommand):
    help = (
        "리포트 입력을 만들고 LLM을 불러 결과를 미리 본다. Report 행을 만들지 않고 한도"
        "(check_quota)에도 잡히지 않는다 — 프롬프트를 고칠 때마다 리포트를 쌓지 않으려는 것."
    )

    def add_arguments(self, parser):
        parser.add_argument("building_id", type=int)
        parser.add_argument(
            "--radius", type=int, default=500, choices=ALLOWED_RADIUS_M, dest="radius_m"
        )
        parser.add_argument(
            "--type", default="template", choices=("template", "custom"), dest="report_type"
        )
        parser.add_argument("--prompt", default=None, help="--type custom일 때 필요한 사용자 질문")
        parser.add_argument(
            "--repeat", type=int, default=1, help="같은 입력으로 N번 생성하고 끝에 요약을 출력"
        )
        parser.add_argument(
            "--prompt-version",
            default=None,
            choices=PROMPT_VERSION_CHOICES,
            dest="prompt_version",
            help="프롬프트 버전을 고정한다(기본: reports.prompts의 현재 버전)",
        )
        parser.add_argument(
            "--reasoning",
            default=None,
            choices=REASONING_CHOICES,
            dest="reasoning_effort",
            help="추론 강도를 고정한다(기본: settings.LLM_REASONING_EFFORT)",
        )
        parser.add_argument(
            "--plan-only",
            action="store_true",
            dest="plan_only",
            help="--type custom에서 도구 고르기·실행까지만 하고 리포트는 쓰지 않는다",
        )

    def handle(self, *args, **options):
        building = Building.objects.filter(is_active=True, pk=options["building_id"]).first()
        if building is None:
            raise CommandError(f"건물 {options['building_id']}을 찾을 수 없습니다.")

        report_type = options["report_type"]
        prompt = options["prompt"]
        plan_only = options["plan_only"]
        if report_type == "custom" and not (prompt and prompt.strip()):
            raise CommandError("--type custom은 --prompt가 필요합니다.")
        if plan_only and report_type != "custom":
            raise CommandError("--plan-only는 --type custom에서만 씁니다.")

        version = options["prompt_version"] or version_for(report_type)
        input_snapshot = build_report_input(building, options["radius_m"], version=version)
        fake_report = SimpleNamespace(
            id=None,
            report_type=report_type,
            input_snapshot=input_snapshot,
            user_prompt=prompt,
            template_version=None,
            prompt_version=None,
            building=building,
        )

        repeat = options["repeat"]
        successes = 0
        failure_categories: Counter = Counter()
        prompt_tokens: list[int] = []
        completion_tokens: list[int] = []
        length_truncations = 0
        total_attempts = 0
        durations: list[float] = []
        tool_selected_counter: Counter = Counter()
        tool_plan_errors = 0
        tool_elapsed: list[float] = []

        for i in range(repeat):
            self.stdout.write(self.style.MIGRATE_HEADING(f"=== 반복 {i + 1}/{repeat} ==="))

            report_for_attempt = fake_report
            if report_type == "custom":
                tools_result = plan_and_run_tools(fake_report)
                tool_elapsed.append(tools_result["elapsed_s"])
                if tools_result["plan_error"]:
                    tool_plan_errors += 1
                for name in tools_result["selected"]:
                    tool_selected_counter[name] += 1
                self.stdout.write(self.style.MIGRATE_HEADING("--- 도구 고르기 ---"))
                self.stdout.write(json.dumps(tools_result, ensure_ascii=False, indent=2, default=str))
                if plan_only:
                    continue
                report_for_attempt = SimpleNamespace(
                    id=None,
                    report_type=report_type,
                    input_snapshot={**input_snapshot, "tools": tools_result},
                    user_prompt=prompt,
                    template_version=None,
                    prompt_version=None,
                    building=building,
                )

            last_category: list[str | None] = [None]

            def on_attempt(
                attempt: int, result: ChatCompletionResult, errors: list[str], _last_category=last_category
            ) -> None:
                nonlocal total_attempts, length_truncations
                total_attempts += 1
                if result.usage:
                    prompt_tokens.append(result.usage.get("prompt_tokens", 0))
                    completion_tokens.append(result.usage.get("completion_tokens", 0))
                if result.finish_reason == "length":
                    length_truncations += 1

                self.stdout.write(f"--- 시도 {attempt}/{MAX_ATTEMPTS} ---")
                self.stdout.write(f"finish_reason: {result.finish_reason}")
                if result.usage:
                    self.stdout.write(
                        f"토큰 사용량: prompt={result.usage.get('prompt_tokens')} "
                        f"completion={result.usage.get('completion_tokens')} "
                        f"total={result.usage.get('total_tokens')}"
                    )
                self.stdout.write(f"원문 앞부분: {result.content[:500]!r}")
                if errors:
                    if errors == ["토큰 한도로 응답이 잘림"]:
                        _last_category[0] = "토큰 한도 잘림"
                    elif errors[0].startswith("JSON 파싱 실패"):
                        _last_category[0] = "JSON 파싱 실패"
                    else:
                        _last_category[0] = "검증 실패"
                    self.stdout.write(self.style.WARNING("검증/파싱 실패:\n  " + "\n  ".join(errors)))
                else:
                    _last_category[0] = None
                    self.stdout.write(self.style.SUCCESS("통과"))

            started = time.monotonic()
            try:
                payload, _model = run_generation(
                    report_for_attempt,
                    on_attempt=on_attempt,
                    prompt_version=options["prompt_version"],
                    reasoning_effort=options["reasoning_effort"],
                )
            except ReportGenerationFailed:
                failure_categories[last_category[0] or "알 수 없음"] += 1
            else:
                successes += 1
                self.stdout.write(self.style.SUCCESS("최종 결과:"))
                self.stdout.write(json.dumps(payload, ensure_ascii=False, indent=2))
            durations.append(time.monotonic() - started)

        if plan_only:
            if repeat > 1:
                self._write_tool_summary(repeat, tool_selected_counter, tool_elapsed, tool_plan_errors)
            return

        if repeat > 1:
            self.stdout.write(self.style.MIGRATE_HEADING(f"\n=== 요약(N={repeat}) ==="))
            self.stdout.write(f"성공: {successes}/{repeat}")
            if failure_categories:
                parts = ", ".join(f"{reason}={count}" for reason, count in failure_categories.items())
                self.stdout.write(f"실패 사유별 횟수: {parts}")
            if prompt_tokens:
                self.stdout.write(
                    f"시도당 평균 토큰: prompt={sum(prompt_tokens) / len(prompt_tokens):.1f} "
                    f"completion={sum(completion_tokens) / len(completion_tokens):.1f} "
                    f"(n={total_attempts}시도)"
                )
            self.stdout.write(f"finish_reason=length 횟수: {length_truncations}/{total_attempts}시도")
            self.stdout.write(f"평균 소요 시간: {sum(durations) / len(durations):.1f}초")
            if report_type == "custom":
                self._write_tool_summary(repeat, tool_selected_counter, tool_elapsed, tool_plan_errors)

    def _write_tool_summary(
        self, repeat: int, tool_selected_counter: Counter, tool_elapsed: list[float], tool_plan_errors: int
    ) -> None:
        self.stdout.write(self.style.MIGRATE_HEADING("\n=== 도구 고르기 요약 ==="))
        if tool_selected_counter:
            parts = ", ".join(f"{name}={count}" for name, count in tool_selected_counter.items())
            self.stdout.write(f"선택 횟수: {parts}")
        else:
            self.stdout.write("선택 횟수: 없음")
        self.stdout.write(f"평균 걸린 시간: {sum(tool_elapsed) / len(tool_elapsed):.2f}초")
        self.stdout.write(f"plan_error 횟수: {tool_plan_errors}/{repeat}")
