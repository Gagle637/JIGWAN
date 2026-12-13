import { Button } from '@/components/ui/Button';

import { PopupBase } from './PopupBase';

interface AlertProps {
  open: boolean;
  onClose: () => void;
  title: string;
  description: string;
  confirmLabel?: string;
}

export function Alert({ open, onClose, title, description, confirmLabel = '확인' }: AlertProps) {
  return (
    <PopupBase open={open} onClose={onClose} title={title} footer={<Button onClick={onClose}>{confirmLabel}</Button>}>
      <p>{description}</p>
    </PopupBase>
  );
}
