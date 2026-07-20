export interface TokenResponse {
  access_token: string;
  token_type: string;
}

export interface InventoryItem {
  id: string;
  name: string;
  unit: string;
  aliases: string[];
}

export interface AddLinePayload {
  item: string;
  qty: number;
  unit?: string | null;
  location?: string | null;
}

export interface LineCorrectionPayload {
  quantity: number;
  unit: string;
  matched_item_id: string;
}

export interface CountSession {
  id: string;
  status: "in_progress" | "finalized";
  started_at: string;
  finalized_at: string | null;
  outlet_id: string;
}

export interface CountSummary {
  id: string;
  status: "in_progress" | "finalized";
  started_at: string;
  finalized_at: string | null;
  line_count: number;
  flagged_count: number;
}

export interface CountLine {
  line_id: string;
  count_id: string;
  created_at: string;
  item?: string | null;
  quantity: number | null;
  unit?: string | null;
  location?: string | null;
  matched_item_id?: string | null;
  confidence: number;
  flagged: boolean;
  pending?: boolean;
  failed?: boolean;
  errorMessage?: string | null;
  requestPayload?: AddLinePayload;
}

export interface CountDetailResponse {
  session: CountSession;
  lines: CountLine[];
}

export interface VoiceTranscriptionResponse {
  status: "success" | "clarify";
  raw_transcript: string;
  data: AddLinePayload;
  speak?: string;
}