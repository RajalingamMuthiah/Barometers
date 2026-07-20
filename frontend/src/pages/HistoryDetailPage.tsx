import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { loadCountDetail, loadInventoryItems } from "../api";
import { TicketList } from "../components/TicketList";
import type { CountDetailResponse, InventoryItem } from "../types";

function formatTimestamp(value: string | null) {
  if (!value) {
    return "In progress";
  }
  return new Date(value).toLocaleString();
}

export function HistoryDetailPage() {
  const { countId = "" } = useParams();
  const [inventory, setInventory] = useState<InventoryItem[]>([]);
  const [detail, setDetail] = useState<CountDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    async function load() {
      setLoading(true);
      try {
        const [inventoryItems, sessionDetail] = await Promise.all([
          loadInventoryItems(),
          loadCountDetail(countId),
        ]);
        setInventory(inventoryItems);
        setDetail(sessionDetail);
        setError(null);
      } catch (loadError) {
        setError(loadError instanceof Error ? loadError.message : "Unable to load count details.");
      } finally {
        setLoading(false);
      }
    }

    void load();
  }, [countId]);

  return (
    <div className="page">
      <section className="page-header">
        <div>
          <span className="eyebrow">History</span>
          <h1 className="page-title barometer-title">Count Ticket</h1>
          <p className="page-subtitle">Finalized on {detail ? formatTimestamp(detail.session.finalized_at || detail.session.started_at) : "..."}</p>
        </div>
        <Link className="button button--ghost" to="/history">
          Back to history
        </Link>
      </section>

      {error ? <div className="banner banner--error">{error}</div> : null}
      {loading ? (
        <div className="card loading-card">Loading count details...</div>
      ) : detail ? (
        <section className="card ticket-card">
          <div className="ticket-card__header">
            <div>
              <h2>Finalized ticket</h2>
              <p>Started {formatTimestamp(detail.session.started_at)}</p>
            </div>
          </div>
          <TicketList
            emptyBody="This count session did not record any lines."
            emptyTitle="No lines saved"
            inventory={inventory}
            lines={detail.lines}
            readOnly
          />
        </section>
      ) : null}
    </div>
  );
}