import { History } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";

import { listCountHistory } from "../api";
import type { CountSummary } from "../types";

function formatDateTime(value: string) {
  const date = new Date(value);
  return {
    date: date.toLocaleDateString(),
    time: date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
  };
}

export function HistoryPage() {
  const [counts, setCounts] = useState<CountSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function loadPage(before?: string) {
    if (before) {
      setLoadingMore(true);
    } else {
      setLoading(true);
    }

    try {
      const nextPage = await listCountHistory(20, before);
      setCounts((current) => (before ? [...current, ...nextPage] : nextPage));
      setError(null);
    } catch (loadError) {
      setError(loadError instanceof Error ? loadError.message : "Unable to load history.");
    } finally {
      setLoading(false);
      setLoadingMore(false);
    }
  }

  useEffect(() => {
    void loadPage();
  }, []);

  const lastStartedAt = counts.at(-1)?.started_at;

  return (
    <div className="page">
      <section className="page-header">
        <div>
          <span className="eyebrow">Barometers</span>
          <h1 className="page-title barometer-title">Past Counts</h1>
          <p className="page-subtitle">Browse finalized and in-progress sessions without going to the database.</p>
        </div>
      </section>

      {error ? <div className="banner banner--error">{error}</div> : null}

      {loading ? (
        <div className="history-grid">
          {[0, 1, 2].map((index) => (
            <div className="card history-card history-card--loading" key={index}>
              <div className="loading-line" />
              <div className="loading-line loading-line--short" />
              <div className="loading-line loading-line--tiny" />
            </div>
          ))}
        </div>
      ) : counts.length ? (
        <div className="history-grid">
          {counts.map((count) => {
            const stamp = formatDateTime(count.finalized_at || count.started_at);
            return (
              <Link className="card history-card" key={count.id} to={`/history/${count.id}`}>
                <div className="history-card__icon">
                  <History size={18} />
                </div>
                <div>
                  <h2>{stamp.date}</h2>
                  <p>{stamp.time}</p>
                  <div className="history-meta">
                    <span>{count.line_count} item{count.line_count === 1 ? "" : "s"}</span>
                    {count.flagged_count ? <span>{count.flagged_count} flagged</span> : <span>All clear</span>}
                  </div>
                </div>
              </Link>
            );
          })}
        </div>
      ) : (
        <div className="empty-card">
          <h3>No counts yet</h3>
          <p>Finalize a stock count and it will appear here for future review.</p>
        </div>
      )}

      {lastStartedAt && counts.length >= 20 ? (
        <button className="button button--ghost" disabled={loadingMore} onClick={() => void loadPage(lastStartedAt)} type="button">
          {loadingMore ? "Loading..." : "Load more"}
        </button>
      ) : null}
    </div>
  );
}