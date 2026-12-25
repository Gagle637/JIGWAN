import { clsx, type ClassValue } from 'clsx';
import { extendTailwindMerge } from 'tailwind-merge';

// index.css @theme의 --text-* 이름과 같아야 함(font-size 토큰만 — --text-*--line-height 등
// 보조 변수는 클래스 이름이 아니라 여기 안 적음). 없으면 tailwind-merge가 이 이름들을 color로
// 오인해(기본 theme.color는 아무 문자열이나 받음) text-primary-foreground 같은 색 클래스를
// 지워버린다.
const fontSizeTokens = [
  'wordmark-lg',
  'wordmark-sm',
  'display',
  'title-lg',
  'title-md',
  'title-sm',
  'number-xl',
  'number-lg',
  'number-md',
  'body-lg',
  'body',
  'body-sm',
  'label',
  'button',
  'caption',
  'notice-sm',
];

const twMerge = extendTailwindMerge({
  extend: { theme: { text: fontSizeTokens } },
});

export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}
