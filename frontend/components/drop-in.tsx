"use client";

import Link from "next/link";
import { useCallback, useEffect, useEffectEvent, useRef, useState } from "react";

import Canvas, { type CanvasHandle } from "@/components/canvas";
import { Drawing, useSecondsLeft } from "@/components/game";
import NameForm from "@/components/name-form";
import { api, ApiError, type PanelResult, type Turn, type Upload } from "@/lib/api";
import { supabase } from "@/lib/supabase";

type View =
  | { kind: "loading" }
  | { kind: "name" }
  | { kind: "turn"; turn: Turn; offset: number }
  | { kind: "start" }
  | { kind: "started" }
  | { kind: "error"; message: string };

const button =
  "rounded bg-zinc-900 px-4 py-2 text-white disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900";
const quiet =
  "rounded border border-zinc-300 px-4 py-2 disabled:opacity-50 dark:border-zinc-700";

// Drop-in play (D23): one panel at a time on whatever chain the API hands
// me, then the next straight away (D32). Opening the page asks for a turn,
// and gives back one I already hold.
export default function DropIn() {
  const [view, setView] = useState<View>({ kind: "loading" });
  // What just happened, shown above the next turn, with a link to the chain
  // my panel just finished.
  const [note, setNote] = useState("");
  const [finished, setFinished] = useState<string | null>(null);
  // Chains skipped on this page, so Play doesn't hand them straight back.
  const skipped = useRef<string[]>([]);

  // Asks for my turn. Every state change waits for the API's answer, so the
  // first ask can run straight from an effect.
  const load = useCallback(async () => {
    try {
      const sent = Date.now();
      const turn = await api<Turn>("/play", { skip: skipped.current });
      // The countdown follows the API's clock, as in a room (D3).
      const offset = Date.parse(turn.server_now) - (sent + Date.now()) / 2;
      setView(turn.chain ? { kind: "turn", turn, offset } : { kind: "start" });
    } catch (e) {
      if (e instanceof ApiError && e.status === 409) setView({ kind: "name" });
      else setView({ kind: "error", message: e instanceof Error ? e.message : "Something went wrong" });
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const next = useCallback(() => {
    setView({ kind: "loading" });
    load();
  }, [load]);

  function done(message: string, finishedChain: string | null = null) {
    setNote(message);
    setFinished(finishedChain);
    next();
  }

  function skip(chain: string) {
    skipped.current.push(chain);
    done("Skipped.");
  }

  return (
    <div className="flex w-full flex-col items-center gap-4">
      {note && view.kind !== "loading" && (
        <p className="text-sm text-zinc-500">
          {note}{" "}
          {finished && (
            <Link href={`/chain/${finished}`} className="underline">
              See it
            </Link>
          )}
        </p>
      )}
      {view.kind === "loading" && <p className="text-zinc-500">Finding you a turn</p>}
      {view.kind === "error" && (
        <>
          <p className="text-red-600">{view.message}</p>
          <button onClick={next} className={button}>
            Try again
          </button>
        </>
      )}
      {view.kind === "name" && (
        <>
          <p className="text-lg">Pick the name shown under your panels.</p>
          <NameForm
            button="Save name"
            onSubmit={async (name) => {
              await api("/me/profile", { name });
              next();
            }}
          />
        </>
      )}
      {view.kind === "turn" && (
        // Keyed by chain and position, so the text box, canvas and countdown
        // start fresh each turn.
        <TurnView
          key={`${view.turn.chain}:${view.turn.position}`}
          turn={view.turn}
          offset={view.offset}
          onDone={done}
          onSkip={skip}
          onNext={() => done("")}
        />
      )}
      {view.kind === "start" && (
        <>
          <StartChain
            onStarted={() => {
              setNote("");
              setView({ kind: "started" });
            }}
          />
          <button onClick={() => done("")} className={quiet}>
            Look again
          </button>
        </>
      )}
      {view.kind === "started" && (
        <>
          <p className="text-lg">Your chain is out there.</p>
          <p className="max-w-md text-zinc-500">
            Others add to it from here; you can come back to it, never twice in a row.
          </p>
          <div className="flex gap-2">
            <button onClick={() => done("")} className={button}>
              Look for a turn
            </button>
            <button onClick={() => setView({ kind: "start" })} className={quiet}>
              Start another
            </button>
          </div>
        </>
      )}
      <nav className="flex gap-4 text-sm text-zinc-500 underline">
        <Link href="/">Home</Link>
        <Link href="/my-chains">My chains</Link>
        <Link href="/gallery">Gallery</Link>
      </nav>
    </div>
  );
}

function TurnView({
  turn,
  offset,
  onDone,
  onSkip,
  onNext,
}: {
  turn: Turn;
  offset: number;
  onDone: (message: string, finishedChain?: string | null) => void;
  onSkip: (chain: string) => void;
  onNext: () => void;
}) {
  const chain = turn.chain!;
  const position = turn.position!;
  const left = useSecondsLeft(turn.held_until, offset);
  const timeUp = left === 0;
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  // The turn is over without my panel: time ran out with nothing to send,
  // or the API turned it away. Nothing moves on by itself from here, so a
  // tab left open doesn't keep holding chains.
  const [over, setOver] = useState(false);
  const canvas = useRef<CanvasHandle>(null);

  async function send() {
    setBusy(true);
    setError("");
    try {
      let result: PanelResult;
      if (turn.drawing) {
        // The API picks the path and signs it; the PNG goes straight to
        // Storage, then the API checks it arrived (D5).
        const png = await canvas.current?.toPng();
        if (!png) throw new Error("Couldn't read the drawing");
        const upload = await api<Upload>(`/chains/${chain}/drawing-upload`, { position });
        const { error } = await supabase.storage
          .from("drawings")
          .uploadToSignedUrl(upload.path, upload.token, png, {
            contentType: "image/png",
            upsert: true,
          });
        if (error) throw new Error(error.message);
        result = await api<PanelResult>(`/chains/${chain}/panels`, { position });
      } else {
        result = await api<PanelResult>(`/chains/${chain}/panels`, { position, text });
      }
      if (result.finished) onDone("Sent, and that finished the chain.", chain);
      else onDone("Sent.");
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
      if (e instanceof ApiError && e.status === 409) setOver(true);
      setBusy(false);
    }
  }

  async function skip() {
    setBusy(true);
    // If the hold has already run out there's nothing to let go of; skip anyway.
    await api(`/chains/${chain}/skip`, {}).catch(() => {});
    onSkip(chain);
  }

  // When time runs out, whatever is in the text box or on the canvas is sent
  // (D21); the API still takes it for a few seconds.
  const sendWhatIsThere = useEffectEvent(() => {
    if (busy) return;
    const something = turn.drawing ? !canvas.current?.isEmpty() : text.trim() !== "";
    if (something) send();
    else setOver(true);
  });
  useEffect(() => {
    if (timeUp) sendWhatIsThere();
  }, [timeUp]);

  return (
    <div
      className={`flex w-full flex-col items-center gap-4 ${turn.drawing ? "max-w-[800px]" : "max-w-md"}`}
    >
      <div className="flex w-full justify-between text-sm text-zinc-500">
        <span>
          Panel {position + 1} of {turn.length}
        </span>
        <span className={left <= 10 ? "font-semibold text-red-600" : ""}>
          {timeUp ? "Time's up" : `${Math.floor(left / 60)}:${String(left % 60).padStart(2, "0")}`}
        </span>
      </div>

      {turn.drawing ? (
        <>
          <p className="text-sm text-zinc-500">Draw this</p>
          <p className="w-full rounded border border-zinc-300 p-3 text-lg">{turn.received}</p>
        </>
      ) : (
        <>
          <p className="text-sm text-zinc-500">Describe this drawing</p>
          {turn.received_image && (
            <Drawing src={turn.received_image} alt="The drawing you received" />
          )}
        </>
      )}

      {over ? (
        <div className="flex flex-col items-center gap-2">
          <p className="text-zinc-500">{error || "Time's up, so this one goes to someone else."}</p>
          <button onClick={onNext} className={button}>
            Next turn
          </button>
        </div>
      ) : (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            send();
          }}
          className="flex w-full flex-col gap-2"
        >
          {turn.drawing ? (
            <Canvas ref={canvas} showExport={false} />
          ) : (
            <textarea
              value={text}
              onChange={(e) => setText(e.target.value)}
              maxLength={200}
              rows={3}
              required
              autoFocus
              className="rounded border border-zinc-300 px-3 py-2"
            />
          )}
          <div className="flex gap-2">
            <button
              type="submit"
              disabled={busy || timeUp || (!turn.drawing && !text.trim())}
              className={`flex-1 ${button}`}
            >
              {busy ? "Sending" : "Send"}
            </button>
            <button type="button" onClick={skip} disabled={busy} className={quiet}>
              Skip
            </button>
          </div>
          {error && <p className="text-sm text-red-600">{error}</p>}
        </form>
      )}
    </div>
  );
}

// Nothing is open for me, so I write the first panel of a new chain.
function StartChain({ onStarted }: { onStarted: () => void }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function start(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api("/chains", { text });
      onStarted();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
      setBusy(false);
    }
  }

  return (
    <form onSubmit={start} className="flex w-full max-w-md flex-col gap-2">
      <p className="text-lg">Nothing to add to right now.</p>
      <p className="text-zinc-500">Start a chain: write a prompt for someone to draw.</p>
      <textarea
        value={text}
        onChange={(e) => setText(e.target.value)}
        maxLength={200}
        rows={3}
        required
        autoFocus
        className="rounded border border-zinc-300 px-3 py-2"
      />
      <button disabled={busy || !text.trim()} className={button}>
        {busy ? "Starting" : "Start chain"}
      </button>
      {error && <p className="text-sm text-red-600">{error}</p>}
    </form>
  );
}
