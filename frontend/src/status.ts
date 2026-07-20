import type { CountLine } from "./types";

export const STATUS_COLORS = {
  matched: "success",
  flagged: "warning",
  pending: "neutral",
  failed: "error",
} as const;

export type StatusKind = keyof typeof STATUS_COLORS;

export function getConfidenceRatio(confidence: number | undefined): number {
  if (typeof confidence !== "number" || Number.isNaN(confidence)) {
    return 0;
  }

  return confidence > 1 ? confidence / 100 : confidence;
}

export function getLineStatusKind(line: CountLine): StatusKind {
  if (line.failed) {
    return "failed";
  }
  if (line.pending) {
    return "pending";
  }
  if (line.flagged || getConfidenceRatio(line.confidence) < 0.7) {
    return "flagged";
  }
  return "matched";
}

export function getStatusLabel(line: CountLine): string {
  const kind = getLineStatusKind(line);
  if (kind === "failed") {
    return "Failed to save, tap to retry";
  }
  if (kind === "pending") {
    return "Saving...";
  }
  if (kind === "flagged") {
    return "Needs review";
  }
  return "Matched";
}

export function getStatusClass(kind: StatusKind): string {
  return `status-${STATUS_COLORS[kind]}`;
}