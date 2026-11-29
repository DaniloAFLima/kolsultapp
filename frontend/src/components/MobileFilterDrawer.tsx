import { useEffect, useRef, type ReactNode } from 'react';
import { X } from 'lucide-react';

interface MobileFilterDrawerProps {
  isOpen: boolean;
  totalMatching: number;
  onClose: () => void;
  onReset: () => void;
  children: ReactNode;
}

export function MobileFilterDrawer({
  isOpen,
  totalMatching,
  onClose,
  onReset,
  children,
}: MobileFilterDrawerProps) {
  const closeBtnRef = useRef<HTMLButtonElement | null>(null);
  const panelRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    const prevFocus = document.activeElement as HTMLElement | null;
    closeBtnRef.current?.focus();

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        onClose();
        return;
      }
      if (e.key === 'Tab' && panelRef.current) {
        const focusables = panelRef.current.querySelectorAll<HTMLElement>(
          'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), [tabindex]:not([tabindex="-1"])'
        );
        if (focusables.length === 0) return;
        const first = focusables[0];
        const last = focusables[focusables.length - 1];
        if (e.shiftKey && document.activeElement === first) {
          e.preventDefault();
          last.focus();
        } else if (!e.shiftKey && document.activeElement === last) {
          e.preventDefault();
          first.focus();
        }
      }
    };

    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('keydown', handleKeyDown);
      prevFocus?.focus();
    };
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex lg:hidden"
      role="dialog"
      aria-modal="true"
      aria-label="Filter directory"
    >
      <div className="fixed inset-0 bg-slate-900/25" onClick={onClose} aria-hidden="true" />
      <div
        ref={panelRef}
        className="relative z-10 flex h-full w-full max-w-sm flex-col bg-[#FFFFFF] shadow-xl"
      >
        <div className="flex items-center justify-between border-b border-slate-200/90 bg-slate-50/80 px-5 py-4">
          <h2 className="font-heading text-base font-semibold text-slate-900">
            Filter Directory
          </h2>
          <button
            ref={closeBtnRef}
            type="button"
            onClick={onClose}
            aria-label="Close filters"
            className="rounded-lg p-2 text-[#475569] hover:bg-[#F1F5F9] hover:text-[#0F172A]"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto py-2">{children}</div>

        <div className="flex items-center gap-3 border-t border-[#E2E8F0] bg-[#F8FAFC] px-5 py-3.5">
          <button
            type="button"
            onClick={onReset}
            className="min-h-[44px] flex-1 rounded-lg border border-[#CBD5E1] bg-[#FFFFFF] px-4 text-sm font-medium text-[#334155] hover:bg-[#F1F5F9]"
          >
            Reset
          </button>
          <button
            type="button"
            onClick={onClose}
            className="tabular-nums min-h-[44px] flex-[2] rounded-lg bg-[#0F766E] px-4 text-sm font-semibold text-white hover:bg-[#115E59]"
          >
            Show {totalMatching} firms
          </button>
        </div>
      </div>
    </div>
  );
}
