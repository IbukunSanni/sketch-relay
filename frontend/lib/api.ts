import { getSession } from "@/lib/supabase";

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

// Calls the API as this browser's player: the Supabase token rides in the
// Authorization header, and the API checks it.
export async function api<T>(path: string, body?: unknown): Promise<T> {
  const session = await getSession();
  const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL}${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: {
      Authorization: `Bearer ${session.access_token}`,
      ...(body === undefined ? {} : { "Content-Type": "application/json" }),
    },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const json = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = typeof json.detail === "string" ? json.detail : res.statusText;
    throw new ApiError(res.status, detail);
  }
  return json as T;
}

// The name drop-in play shows under my panels; null until I pick one.
export type Profile = { name: string | null };

export type Seat = { name: string; seat: number };
export type Status = "lobby" | "playing" | "reveal" | "finished";
export type Room = { code: string; me: Seat | null; status: Status; host: boolean };

// One entry on a chain: text for a written step, a link to the drawing for a
// drawn one; both null when time ran out.
export type Entry = { step: number; name: string; text: string | null; image: string | null };

// The game as this player sees it (GET /rooms/{code}/game).
export type Game = {
  status: Status;
  // While playing, the step. In the reveal, the entry being shown, counted
  // from 0 through every chain in turn.
  step: number | null;
  player_count: number | null;
  step_ends_at: string | null;
  server_now: string;
  // Whether this step is a drawing (odd steps).
  drawing: boolean;
  // null for a seat that joined in the same instant as Start: no turns.
  seat: number | null;
  // The entry before mine on the chain I hold; null at step 0 or when the
  // player before ran out of time.
  received: string | null;
  // A link to the drawing before mine, when I'm describing one.
  received_image: string | null;
  submitted: boolean;
  submitted_count: number;
  // What the reveal has shown so far; every chain once it's finished.
  chains: Entry[][] | null;
};

// My turn in drop-in play (POST /play). `chain` null: nothing is open for me,
// so I start one.
export type Turn = {
  chain: string | null;
  // Where my panel goes, out of how many.
  position: number | null;
  length: number | null;
  drawing: boolean;
  // The panel before mine, the only one I see: its words, or a link to its drawing.
  received: string | null;
  received_image: string | null;
  held_until: string | null;
  server_now: string;
};

// After my panel: whether it was the chain's last.
export type PanelResult = { finished: boolean };

// One panel of a finished chain: words at an even position, a link to the
// drawing at an odd one. `name` is null if its author has been deleted.
export type PanelView = {
  position: number;
  name: string | null;
  text: string | null;
  image: string | null;
};

// A finished chain, for anyone (GET /chains/{id}).
export type ChainView = { id: string; panels: PanelView[] };

// A finished chain in the gallery: its first prompt, first drawing and last line.
export type ChainCard = { id: string; prompt: string; drawing: string | null; last: string };

// A page of the gallery (GET /chains), newest first. `more` is the `before`
// for the next page; null when there are no more.
export type Gallery = { chains: ChainCard[]; more: string | null };

// A chain I added to (GET /me/chains). An open one shows only its count;
// `prompt` is null until it's finished.
export type MyChain = {
  id: string;
  panels: number;
  length: number;
  finished: boolean;
  prompt: string | null;
};

// Where to upload this player's drawing, and the token for that one path (D5).
export type Upload = { path: string; token: string };
