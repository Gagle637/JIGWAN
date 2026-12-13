import type { Ref } from 'react';

import { Button } from '@/components/ui/Button';

interface PanelStateMessageProps {
  variant: 'empty' | 'error';
  description?: string;
  onRetry?: () => void;
  titleRef?: Ref<HTMLHeadingElement>;
}

const content = {
  empty: {
    title: '건물을 선택해 보세요',
    description: '지도에서 건물을 클릭하면 녹지율, 개발 징후, 범죄 발생 밀도 같은 핵심 정보를 볼 수 있어요.',
  },
  error: {
    title: '정보를 불러오지 못했어요',
    description: '네트워크 상태를 확인하고 다시 시도해 주세요.',
  },
};

export function PanelStateMessage({ variant, description, onRetry, titleRef }: PanelStateMessageProps) {
  const { title, description: defaultDescription } = content[variant];

  return (
    <div className="flex flex-col items-start gap-2.5" role={variant === 'error' ? 'alert' : undefined}>
      <h2 ref={titleRef} tabIndex={-1} className="font-serif text-title-lg text-foreground focus:outline-none">
        {title}
      </h2>
      <p className="max-w-[340px] text-body text-foreground-muted">{description ?? defaultDescription}</p>
      {variant === 'error' && onRetry && (
        <Button variant="secondary" size="sm" onClick={onRetry}>
          다시 시도
        </Button>
      )}
    </div>
  );
}
