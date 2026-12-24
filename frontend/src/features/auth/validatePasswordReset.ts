const minPasswordLength = 8;
const emailPattern = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

export function validateForgotPasswordFields(email: string): Record<string, string[]> {
  const errors: Record<string, string[]> = {};

  if (!email) {
    errors.email = ['이메일을 입력해 주세요.'];
  } else if (!emailPattern.test(email)) {
    errors.email = ['올바른 이메일 형식이 아닙니다.'];
  }

  return errors;
}

export function validateResetPasswordFields(
  newPassword: string,
  confirmPassword: string,
): Record<string, string[]> {
  const errors: Record<string, string[]> = {};

  if (!newPassword) {
    errors.new_password = ['새 비밀번호를 입력해 주세요.'];
  } else if (newPassword.length < minPasswordLength) {
    errors.new_password = [`비밀번호는 ${minPasswordLength}자 이상이어야 합니다.`];
  } else if (newPassword !== confirmPassword) {
    errors.confirm_password = ['비밀번호가 서로 달라요.'];
  }

  return errors;
}
