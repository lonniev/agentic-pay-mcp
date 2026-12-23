export function PauseSwitch({
  paused,
  onChange,
  title,
  detail,
}: {
  paused: boolean;
  onChange: (next: boolean) => void;
  title: string;
  detail: string;
}) {
  return (
    <div className="card flex items-center justify-between gap-3 p-4">
      <div className="min-w-0">
        <div className="font-medium">{title}</div>
        <div className="text-sm text-[var(--tb-muted)]">{detail}</div>
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={paused}
        aria-label={title}
        className={`relative h-7 w-12 shrink-0 rounded-full border transition-colors ${
          paused
            ? "border-[var(--tb-accent)] bg-[var(--tb-accent)]"
            : "border-[var(--tb-line)] bg-[var(--tb-surface-2)]"
        }`}
        onClick={() => onChange(!paused)}
      >
        <span
          className={`absolute top-0.5 h-5 w-5 rounded-full bg-[var(--tb-surface)] shadow transition-[left] ${
            paused ? "left-6" : "left-0.5"
          }`}
        />
      </button>
    </div>
  );
}
