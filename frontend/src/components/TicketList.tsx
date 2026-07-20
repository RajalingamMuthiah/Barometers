import { Check, Pencil, RotateCcw, Save, X } from "lucide-react";
import { useEffect, useState } from "react";

import { getLineStatusKind, getStatusClass, getStatusLabel } from "../status";
import type { CountLine, InventoryItem, LineCorrectionPayload } from "../types";

interface TicketListProps {
  lines: CountLine[];
  inventory: InventoryItem[];
  readOnly?: boolean;
  emptyTitle: string;
  emptyBody: string;
  onSaveLine?: (line: CountLine, payload: LineCorrectionPayload) => Promise<boolean>;
  onRetryLine?: (line: CountLine) => Promise<void>;
}

function resolveItemName(line: CountLine, inventory: InventoryItem[]): string {
  const matched = inventory.find((item) => item.id === line.matched_item_id);
  return matched?.name || line.item || line.matched_item_id || "Unknown item";
}

function resolveMatchedItemId(inventory: InventoryItem[], itemName: string, fallback: string | null | undefined): string {
  const normalized = itemName.trim().toLowerCase();
  const matched = inventory.find((item) => {
    if (item.name.trim().toLowerCase() === normalized) {
      return true;
    }
    return item.aliases.some((alias) => alias.trim().toLowerCase() === normalized);
  });
  return matched?.id || fallback || itemName.trim();
}

function TicketRow({
  line,
  inventory,
  readOnly = false,
  onSaveLine,
  onRetryLine,
}: {
  line: CountLine;
  inventory: InventoryItem[];
  readOnly?: boolean;
  onSaveLine?: (line: CountLine, payload: LineCorrectionPayload) => Promise<boolean>;
  onRetryLine?: (line: CountLine) => Promise<void>;
}) {
  const [editing, setEditing] = useState(false);
  const [draftItem, setDraftItem] = useState(resolveItemName(line, inventory));
  const [draftQty, setDraftQty] = useState(line.quantity?.toString() || "");
  const [draftUnit, setDraftUnit] = useState(line.unit || "");

  useEffect(() => {
    setDraftItem(resolveItemName(line, inventory));
    setDraftQty(line.quantity?.toString() || "");
    setDraftUnit(line.unit || "");
    setEditing(false);
  }, [inventory, line]);

  const statusKind = getLineStatusKind(line);

  async function handleSave() {
    if (!onSaveLine) {
      return;
    }

    const parsedQty = Number(draftQty);
    if (!draftItem.trim() || !draftUnit.trim() || Number.isNaN(parsedQty) || parsedQty <= 0) {
      return;
    }

    const didSave = await onSaveLine(line, {
      quantity: parsedQty,
      unit: draftUnit.trim(),
      matched_item_id: resolveMatchedItemId(inventory, draftItem, line.matched_item_id),
    });

    if (didSave) {
      setEditing(false);
    }
  }

  function handleCancel() {
    setDraftItem(resolveItemName(line, inventory));
    setDraftQty(line.quantity?.toString() || "");
    setDraftUnit(line.unit || "");
    setEditing(false);
  }

  return (
    <article className={`ticket-row ticket-row--${statusKind}`} data-status={statusKind}>
      <div className="ticket-cell ticket-cell--item">
        {editing ? (
          <input value={draftItem} onChange={(event) => setDraftItem(event.target.value)} />
        ) : (
          <button className="ticket-cell-button ticket-item" disabled={readOnly} onClick={() => setEditing(true)} type="button">
            {resolveItemName(line, inventory)}
          </button>
        )}
      </div>
      <div className="ticket-cell">
        {editing ? (
          <input inputMode="decimal" type="number" value={draftQty} onChange={(event) => setDraftQty(event.target.value)} />
        ) : (
          <button className="ticket-cell-button ticket-muted" disabled={readOnly} onClick={() => setEditing(true)} type="button">
            {line.quantity ?? "-"}
          </button>
        )}
      </div>
      <div className="ticket-cell">
        {editing ? (
          <input value={draftUnit} onChange={(event) => setDraftUnit(event.target.value)} />
        ) : (
          <button className="ticket-cell-button ticket-muted" disabled={readOnly} onClick={() => setEditing(true)} type="button">
            {line.unit || "-"}
          </button>
        )}
      </div>
      <div className="ticket-status">
        <span className={`ticket-status-badge ${getStatusClass(statusKind)}`}>
          {statusKind === "matched" ? <Check size={14} /> : null}
          {getStatusLabel(line)}
        </span>
        {!readOnly ? (
          <div className="ticket-actions">
            {editing ? (
              <>
                <button className="button button--primary" onClick={() => void handleSave()} type="button">
                  <Save size={14} />
                  Save
                </button>
                <button className="button button--ghost" onClick={handleCancel} type="button">
                  <X size={14} />
                  Cancel
                </button>
              </>
            ) : (
              <button className="button button--ghost" onClick={() => setEditing(true)} type="button">
                <Pencil size={14} />
                Edit
              </button>
            )}
          </div>
        ) : null}
        {line.failed && !editing ? (
          <button className={`inline-retry ${getStatusClass("failed")}`} onClick={() => onRetryLine?.(line)} type="button">
            <RotateCcw size={14} />
            Failed to save, tap to retry
          </button>
        ) : null}
      </div>
    </article>
  );
}

export function TicketList({ lines, inventory, readOnly = false, emptyTitle, emptyBody, onSaveLine, onRetryLine }: TicketListProps) {
  if (!lines.length) {
    return (
      <div className="empty-card">
        <h3>{emptyTitle}</h3>
        <p>{emptyBody}</p>
      </div>
    );
  }

  return (
    <div className="ticket-list">
      <div className="ticket-header-row">
        <span>Item</span>
        <span>Qty</span>
        <span>Unit</span>
        <span>Status</span>
      </div>
      {lines.map((line) => (
        <TicketRow
          inventory={inventory}
          key={line.line_id}
          line={line}
          onRetryLine={onRetryLine}
          onSaveLine={onSaveLine}
          readOnly={readOnly}
        />
      ))}
    </div>
  );
}