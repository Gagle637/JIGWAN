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

// index.css @theme의 --width-*·--height-*·--size-*·--spacing-* 커스텀 크기 토큰 이름.
// tailwind-merge의 w/h/size(및 p·m·gap·inset 등) 그룹은 자체 width/height/size 테마 키가
// 없고 전부 spacing만 봐서, 여기 없으면 같은 성격의 다른 클래스(w-auto 등)와 병합되지 않고
// CSS 소스 순서로 승부가 갈린다.
const sizeTokens = [
  'float-panel',
  'map-control-inset',
  'panel-inset',
  'panel-bar',
  'map-control',
  'm-inset',
  'control-height',
  'seal-min',
  'm-chip',
  'm-map-btn',
  'm-sheet-handle',
  'm-figure-note',
  'panel-padding',
  'panel-padding-x',
  'state-icon',
];

// max-w-*는 container 테마 키도 보므로(--container-* 네임스페이스), 거기로 등록.
const containerTokens = ['state-desc'];

const twMerge = extendTailwindMerge({
  extend: { theme: { text: fontSizeTokens, spacing: sizeTokens, container: containerTokens } },
});

export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}
