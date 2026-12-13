import { useEffect, useId, useRef } from "react";

interface ConfirmDialogProps {
  open: boolean;
  title: string;
  description: string;
  confirmLabel: string;
  danger?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}

// Native modal <dialog> for destructive confirmations with proper focus management.
export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel,
  danger = true,
  onConfirm,
  onCancel,
}: ConfirmDialogProps) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const titleId = useId();

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (open && !dialog.open) {
      dialog.showModal();
    } else if (!open && dialog.open) {
      dialog.close();
    }
  }, [open]);

  function handleClose() {
    const dialog = dialogRef.current;
    if (!dialog) return;
    const action = dialog.returnValue;
    dialog.returnValue = "";
    if (action === "confirm") {
      onConfirm();
    } else {
      onCancel();
    }
  }

  return (
    <dialog
      ref={dialogRef}
      aria-labelledby={titleId}
      onClose={handleClose}
      className="m-auto w-[min(420px,calc(100vw-2rem))] rounded-xl border border-line bg-surface p-6 text-ink shadow-2xl"
    >
      <h1 id={titleId} className="text-lg font-semibold text-ink">
        {title}
      </h1>
      <p className="mt-2 text-sm leading-relaxed text-ink-secondary">{description}</p>
      <form method="dialog" className="mt-6 flex justify-end gap-2.5">
        <button
          type="submit"
          value="cancel"
          autoFocus
          className="rounded-lg border border-line bg-surface px-4 py-2 text-sm font-medium text-ink transition hover:bg-subtle"
        >
          Cancel
        </button>
        <button
          type="submit"
          value="confirm"
          className={
            danger
              ? "rounded-lg bg-danger px-4 py-2 text-sm font-medium text-white transition hover:opacity-90"
              : "rounded-lg bg-accent px-4 py-2 text-sm font-medium text-accent-ink transition hover:bg-accent-hover"
          }
        >
          {confirmLabel}
        </button>
      </form>
    </dialog>
  );
}
