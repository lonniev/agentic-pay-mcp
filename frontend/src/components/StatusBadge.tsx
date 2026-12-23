const TONE: Record<string, string> = {
  pending: "badge-pending",
  paid: "badge-paid",
  denied: "badge-denied",
  expired: "badge-expired",
  failed: "badge-failed",
  cancelled: "badge-cancelled",
};

export function StatusBadge({ status, label }: { status: string; label: string }) {
  return <span className={`status-badge ${TONE[status] ?? "badge-expired"}`}>{label}</span>;
}
