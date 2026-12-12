from rest_framework.throttling import SimpleRateThrottle


class PasswordResetEmailThrottle(SimpleRateThrottle):
    """비밀번호 재설정 요청을 IP가 아니라 대상 이메일 기준으로도 제한한다 — 한 사람의
    받은편지함에 여러 IP로 요청이 몰리는 것까지 막기 위해(spec '비밀번호 재설정')."""

    scope = "password_reset_email"

    def get_cache_key(self, request, view):
        email = (request.data.get("email") or "").strip().lower()
        ident = email or "unknown"
        return self.cache_format % {"scope": self.scope, "ident": ident}
