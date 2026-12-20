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

    def handle(self, *args, **options):
        building = Building.objects.filter(is_active=True, pk=options["building_id"]).first()
        if building is None:
            raise CommandError(f"건물 {options['building_id']}을 찾을 수 없습니다.")

        report_type = options["report_type"]
        prompt = options["prompt"]
        if report_type == "custom" and not (prompt and prompt.strip()):
            raise CommandError("--type custom은 --prompt가 필요합니다.")

        version = options["prompt_version"] or version_for(report_type)
        input_snapshot = build_report_input(building, options["radius_m"], version=version)
        fake_report = SimpleNamespace(
            id=None,
            report_type=report_type,
            input_snapshot=input_snapshot,
            user_prompt=prompt,
            template_version=None,
            prompt_version=None,
        )

        repeat = options["repeat"]
        successes = 0
        failure_categories: Counter = Counter()
        prompt_tokens: list[int] = []
        completion_tokens: list[int] = []
        length_truncations = 0
        total_attempts = 0
        durations: list[float] = []

        for i in range(repeat):
            self.stdout.write(self.style.MIGRATE_HEADING(f"=== 반복 {i + 1}/{repeat} ==="))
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
                    fake_report,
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
