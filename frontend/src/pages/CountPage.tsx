import { History, Plus, RefreshCw } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";

import {
  COUNT_STORAGE_KEY,
  clearSession,
  createCountLine,
  createCountSession,
  finalizeCountSession,
  loadCountDetail,
  loadInventoryItems,
  transcribeAudio,
  updateCountLine,
} from "../api";
import { MicButton } from "../components/MicButton";
import { TicketList } from "../components/TicketList";
import { getLineStatusKind } from "../status";
import type { AddLinePayload, CountLine, CountSession, InventoryItem, LineCorrectionPayload } from "../types";

type BannerState = { tone: "success" | "error"; text: string } | null;

function normalizeTranscript(text: string): string {
  return text.trim().replace(/\s+/g, " ").toLowerCase();
}

function formatDateTime(value: string | null) {
  if (!value) {
    return "Still open";
  }
  return new Date(value).toLocaleString();
}

function resolveMatchedItemId(items: InventoryItem[], itemText: string): string {
  const normalized = itemText.trim().toLowerCase();
  const match = items.find((item) => {
    if (item.name.trim().toLowerCase() === normalized) {
      return true;
    }
    return item.aliases.some((alias) => alias.trim().toLowerCase() === normalized);
  });
  return match?.id || itemText.trim();
}

function makeOptimisticLine(countId: string, payload: AddLinePayload, inventory: InventoryItem[]): CountLine {
  return {
    line_id: `temp-${crypto.randomUUID()}`,
    count_id: countId,
    created_at: new Date().toISOString(),
    item: payload.item,
    quantity: payload.qty,
    unit: payload.unit || null,
    location: payload.location || null,
    matched_item_id: resolveMatchedItemId(inventory, payload.item),
    confidence: 0,
    flagged: false,
    pending: true,
    requestPayload: payload,
  };
}

export function CountPage() {
  const navigate = useNavigate();
  const [inventory, setInventory] = useState<InventoryItem[]>([]);
  const [session, setSession] = useState<CountSession | null>(null);
  const [lines, setLines] = useState<CountLine[]>([]);
  const [loading, setLoading] = useState(true);
  const [manualOpen, setManualOpen] = useState(false);
  const [manualItem, setManualItem] = useState("");
  const [manualQty, setManualQty] = useState("");
  const [manualUnit, setManualUnit] = useState("");
  const [manualLocation, setManualLocation] = useState("");
  const [language, setLanguage] = useState<"en" | "hi">("en");
  const [banner, setBanner] = useState<BannerState>(null);
  const [micNotice, setMicNotice] = useState<string | null>(null);
  const recentTranscriptsRef = useRef<string[]>([]);

  const unresolvedFlaggedCount = useMemo(
    () => lines.filter((line) => getLineStatusKind(line) === "flagged").length,
    [lines],
  );
  const hasUnsavedLines = lines.some((line) => line.pending || line.failed);
  const isFinalized = session?.status === "finalized";

  useEffect(() => {
    async function bootstrap() {
      setLoading(true);
      try {
        const inventoryItems = await loadInventoryItems();
        setInventory(inventoryItems);

        const storedCountId = window.sessionStorage.getItem(COUNT_STORAGE_KEY);
        if (storedCountId) {
          const detail = await loadCountDetail(storedCountId);
          setSession(detail.session);
          setLines(detail.lines);
        } else {
          const created = await createCountSession();
          window.sessionStorage.setItem(COUNT_STORAGE_KEY, created.id);
          setSession(created);
          setLines([]);
        }
      } catch (error) {
        setBanner({ tone: "error", text: error instanceof Error ? error.message : "Unable to load count workspace." });
      } finally {
        setLoading(false);
      }
    }

    void bootstrap();
  }, []);

  async function startNewCount() {
    try {
      const created = await createCountSession();
      window.sessionStorage.setItem(COUNT_STORAGE_KEY, created.id);
      recentTranscriptsRef.current = [];
      setSession(created);
      setLines([]);
      setBanner(null);
      navigate("/count", { replace: true });
    } catch (error) {
      setBanner({ tone: "error", text: error instanceof Error ? error.message : "Unable to start a new count." });
    }
  }

  async function persistLinePayload(payload: AddLinePayload, existingTempId?: string) {
    if (!session) {
      return;
    }

    const tempLine = existingTempId
      ? lines.find((line) => line.line_id === existingTempId) || makeOptimisticLine(session.id, payload, inventory)
      : makeOptimisticLine(session.id, payload, inventory);

    if (!existingTempId) {
      setLines((current) => [tempLine, ...current]);
    }

    try {
      const savedLine = await createCountLine(session.id, payload);
      setLines((current) => current.map((line) => (line.line_id === tempLine.line_id ? savedLine : line)));
    } catch (error) {
      const message = error instanceof Error ? error.message : "Unable to save line.";
      setLines((current) =>
        current.map((line) =>
          line.line_id === tempLine.line_id
            ? {
                ...line,
                pending: false,
                failed: true,
                errorMessage: message,
                requestPayload: payload,
              }
            : line,
        ),
      );
      setBanner({ tone: "error", text: message });
    }
  }

  async function handleRetryLine(line: CountLine) {
    if (!line.requestPayload) {
      return;
    }

    setLines((current) =>
      current.map((entry) =>
        entry.line_id === line.line_id
          ? {
              ...entry,
              pending: true,
              failed: false,
              errorMessage: null,
            }
          : entry,
      ),
    );

    await persistLinePayload(line.requestPayload, line.line_id);
  }

  async function submitAudioBlob(blob: Blob, streaming: boolean) {
    if (!session || !blob.size) {
      return;
    }

    try {
      const response = await transcribeAudio(blob, language);
      setMicNotice(null);
      const normalizedTranscript = normalizeTranscript(response.raw_transcript || "");
      if (!normalizedTranscript || recentTranscriptsRef.current.includes(normalizedTranscript)) {
        return;
      }

      if (response.status !== "success" || !response.data.item || !response.data.qty) {
        setMicNotice(response.speak || "Transcription captured, but details were incomplete. Try again.");
        return;
      }

      recentTranscriptsRef.current = [...recentTranscriptsRef.current.slice(-4), normalizedTranscript];
      await persistLinePayload({
        item: response.data.item,
        qty: Number(response.data.qty),
        unit: response.data.unit || null,
        location: response.data.location || null,
      });
      if (!streaming) {
        setBanner(null);
      }
    } catch (error) {
      const message = error instanceof Error ? error.message : "Unable to transcribe audio.";
      setBanner({ tone: "error", text: message });
      setMicNotice(`Transcription failed: ${message}`);
    }
  }

  async function handleSaveLine(line: CountLine, payload: LineCorrectionPayload) {
    if (!session) {
      return false;
    }

    try {
      const updated = await updateCountLine(session.id, line.line_id, payload);
      setLines((current) => current.map((entry) => (entry.line_id === line.line_id ? updated : entry)));
      return true;
    } catch (error) {
      setBanner({ tone: "error", text: error instanceof Error ? error.message : "Unable to save line." });
      return false;
    }
  }

  async function handleManualAdd(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!manualItem.trim() || !manualQty.trim()) {
      return;
    }

    const qty = Number(manualQty);
    if (Number.isNaN(qty) || qty <= 0) {
      setBanner({ tone: "error", text: "Quantity must be a positive number." });
      return;
    }

    await persistLinePayload({
      item: manualItem.trim(),
      qty,
      unit: manualUnit.trim() || null,
      location: manualLocation.trim() || null,
    });

    setManualItem("");
    setManualQty("");
    setManualUnit("");
    setManualLocation("");
    setManualOpen(false);
  }

  async function handleFinalize() {
    if (!session) {
      return;
    }

    try {
      const finalized = await finalizeCountSession(session.id);
      window.sessionStorage.removeItem(COUNT_STORAGE_KEY);
      setSession(finalized);
      setBanner({ tone: "success", text: "Count finalized — saved to your history." });
    } catch (error) {
      setBanner({ tone: "error", text: error instanceof Error ? error.message : "Unable to finalize count." });
    }
  }

  if (loading) {
    return <div className="page"><div className="card loading-card">Preparing count workspace...</div></div>;
  }

  return (
    <div className="page">
      <section className="page-header page-header--split">
        <div>
          <span className="eyebrow">Barometers</span>
          <h1 className="page-title barometer-title">{isFinalized ? "Finalized Ticket" : "Count Workspace"}</h1>
          <p className="page-subtitle">
            {session ? `Session ${session.id} • ${isFinalized ? `Finalized on ${formatDateTime(session.finalized_at)}` : `Started ${formatDateTime(session.started_at)}`}` : "Preparing session..."}
          </p>
        </div>
        <nav className="nav-links">
          <Link className="button button--ghost" to="/history">
            <History size={16} />
            History
          </Link>
          <a className="button button--ghost" href="/static/inventory.html">
            Inventory
          </a>
        </nav>
      </section>

      {banner ? <div className={`banner banner--${banner.tone}`}>{banner.text}</div> : null}

      {isFinalized ? (
        <>
          <section className="card ticket-card">
            <div className="ticket-card__header">
              <div>
                <h2>Finalized on {formatDateTime(session?.finalized_at || null)}</h2>
                <p>Read-only ticket view reused from history.</p>
              </div>
            </div>
            <TicketList
              emptyBody="This count was finalized before any lines were saved."
              emptyTitle="No lines saved"
              inventory={inventory}
              lines={lines}
              readOnly
            />
          </section>
          <div className="button-row">
            <button className="button button--primary" onClick={() => void startNewCount()} type="button">
              <Plus size={16} />
              Start new count
            </button>
            <Link className="button button--ghost" to="/history">
              <History size={16} />
              View full history
            </Link>
          </div>
        </>
      ) : (
        <>
          <section className="card mic-card">
            <div className="mic-card__header">
              <div>
                <h2>Live capture</h2>
                <p>Short press records once. Slide up to lock and stream transcription in rolling chunks.</p>
              </div>
              <div className="language-toggle">
                <button className={language === "en" ? "is-active" : ""} onClick={() => setLanguage("en")} type="button">EN</button>
                <button className={language === "hi" ? "is-active" : ""} onClick={() => setLanguage("hi")} type="button">HI</button>
              </div>
            </div>
            <MicButton
              disabled={!session}
              onChunkCapture={(blob) => submitAudioBlob(blob, true)}
              onNotice={setMicNotice}
              onShortCapture={(blob) => submitAudioBlob(blob, false)}
            />
            {micNotice ? <p className="helper-copy">{micNotice}</p> : null}
          </section>

          <section className="card ticket-card">
            <div className="ticket-card__header">
              <div>
                <h2>Live lines</h2>
                <p>Item, quantity, and unit stay editable until finalization.</p>
              </div>
              <button className="button button--ghost" onClick={() => setManualOpen((current) => !current)} type="button">
                <Plus size={16} />
                Manual Add
              </button>
            </div>

            {manualOpen ? (
              <form className="manual-add-form" onSubmit={handleManualAdd}>
                <div className="manual-add-grid">
                  <input placeholder="Item" value={manualItem} onChange={(event) => setManualItem(event.target.value)} />
                  <input inputMode="decimal" placeholder="Qty" type="number" value={manualQty} onChange={(event) => setManualQty(event.target.value)} />
                  <input placeholder="Unit" value={manualUnit} onChange={(event) => setManualUnit(event.target.value)} />
                  <input placeholder="Location" value={manualLocation} onChange={(event) => setManualLocation(event.target.value)} />
                </div>
                <div className="button-row button-row--end">
                  <button className="button button--primary" type="submit">Add line</button>
                </div>
              </form>
            ) : null}

            <TicketList
              emptyBody="Start recording or add the first line manually to begin this ticket."
              emptyTitle="No lines yet"
              inventory={inventory}
              lines={lines}
              onRetryLine={handleRetryLine}
              onSaveLine={handleSaveLine}
            />
          </section>

          <div className="footer-bar-react">
            <div className="footer-meta">
              <span>{unresolvedFlaggedCount} unresolved flag{unresolvedFlaggedCount === 1 ? "" : "s"}</span>
              {hasUnsavedLines ? <span>Pending lines must finish saving before finalizing.</span> : null}
            </div>
            <div className="button-row">
              <button className="button button--ghost" onClick={() => void startNewCount()} type="button">
                <RefreshCw size={16} />
                New count
              </button>
              <button className="button button--primary" disabled={unresolvedFlaggedCount > 0 || hasUnsavedLines || !session} onClick={() => void handleFinalize()} type="button">
                Finalize Count
              </button>
            </div>
          </div>
        </>
      )}

      <button className="link-button link-button--logout" onClick={() => { clearSession(); navigate("/"); }} type="button">
        Log out
      </button>
    </div>
  );
}