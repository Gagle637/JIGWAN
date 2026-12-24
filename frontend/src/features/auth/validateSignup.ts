const minPasswordLength = 8;
const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function validateSignupFields(
  email: string,
  password: string,
  privacyConsent: boolean,
): Record<string, string[]> {
  const errors: Record<string, string[]> = {};

  if (!email) {
    errors.email = ['이메일을 입력해 주세요.'];
  } else if (!emailPattern.test(email)) {
    errors.email = ['올바른 이메일 형식이 아닙니다.'];
  }

  if (!password) {
    errors.password = ['비밀번호를 입력해 주세요.'];
  } else if (password.length < minPasswordLength) {
    errors.password = [`비밀번호는 ${minPasswordLength}자 이상이어야 합니다.`];
  }

  if (!privacyConsent) {
    errors.privacy_consent = ['개인정보 수집 동의가 필요합니다.'];
  }

  return errors;
}
