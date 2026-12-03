"use client";

import { useCallback, useEffect, useState } from "react";

import { api, ApiError, type Entry, type Game as GameView } from "@/lib/api";

// The game once the host has started: this player's turn at each step, then
// every chain at the end. `tick` changes whenever the room's row changes or
// another player submits (useRoomUpdates), and the view is asked for again.
export default function Game({
  code,
  tick,
  nudge,
}: {
  code: string;
  tick: number;
  nudge: () => void;
}) {
  const [game, setGame] = useState<GameView | null>(null);
  // The API's clock minus this browser's, in milliseconds.
  const [offset, setOffset] = useState(0);
  const [error, setError] = useState("");

  const refresh = useCallback(() => {
    const sent = Date.now();
    api<GameView>(`/rooms/${code}/game`)
      .then((view) => {
        // The countdown follows the API's clock, not this browser's (D3).
        // The API answered somewhere in the round trip; the middle is the
        // best guess.
        setOffset(Date.parse(view.server_now) - (sent + Date.now()) / 2);
        setGame(view);
      })
      .catch((e) => setError(e instanceof Error ? e.message : "Something went wrong"));
  }, [code]);

  useEffect(() => {
    refresh();
  }, [refresh, tick]);

  if (error) return <p className="text-red-600">{error}</p>;
  if (!game) return <p className="text-zinc-500">Loading game</p>;
  if (game.chains) return <Chains chains={game.chains} />;
  if (game.seat === null || game.step === null || game.player_count === null) {
    return <p className="text-zinc-500">This game started before you joined.</p>;
  }
  // Keyed by step, so the text box and countdown start fresh each step.
  return (
    <Turn
      key={game.step}
      code={code}
      game={game}
      step={game.step}
      n={game.player_count}
      offset={offset}
      refresh={refresh}
      nudge={nudge}
    />
  );
}

function Turn({
  code,
  game,
  step,
  n,
  offset,
  refresh,
  nudge,
}: {
  code: string;
  game: GameView;
  step: number;
  n: number;
  offset: number;
  refresh: () => void;
  nudge: () => void;
}) {
  const left = useSecondsLeft(game.step_ends_at, offset);
  const timeUp = left === 0;
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  // At zero, ask the API to move on. It checks the stored deadline against
  // its own clock and answers 409 while this browser is early, so ask again
  // each second; any other failure is asked again too, or the game would
  // sit at zero. Every browser asks; the API moves the step once. When the
  // step changes this Turn is replaced, which stops the loop.
  useEffect(() => {
    if (!timeUp) return;
    let stopped = false;
    (async () => {
      while (!stopped) {
        try {
          await api(`/rooms/${code}/advance`, { step });
          break;
        } catch (e) {
          // A 409 is "not yet"; anything else may mean the step moved on
          // without this browser hearing it, so look again.
          if (!(e instanceof ApiError && e.status === 409)) refresh();
        }
        await new Promise((resolve) => setTimeout(resolve, 1000));
      }
      if (!stopped) refresh();
    })();
    return () => {
      stopped = true;
    };
  }, [timeUp, code, step, refresh]);

  async function send(event: React.FormEvent) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await api(`/rooms/${code}/entries`, { step, text });
      nudge();
      refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
      setBusy(false);
    }
  }

  return (
    <div className="flex w-full max-w-md flex-col items-center gap-4">
      <div className="flex w-full justify-between text-sm text-zinc-500">
        <span>
          Step {step + 1} of {n}
        </span>
        <span className={left <= 5 ? "font-semibold text-red-600" : ""}>{left} s</span>
      </div>

      {step === 0 ? (
        <p className="text-lg">Write a prompt for someone to draw.</p>
      ) : (
        <>
          <p className="text-sm text-zinc-500">You received</p>
          <p className="w-full rounded border border-zinc-300 p-3 text-lg">
            {game.received ?? (
              <span className="text-zinc-500">
                Nothing: the last player ran out of time. Write anything.
              </span>
            )}
          </p>
          <p>Describe it in your own words.</p>
        </>
      )}

      {game.submitted ? (
        <p className="text-zinc-500">Sent. Waiting for the others.</p>
      ) : (
        <form onSubmit={send} className="flex w-full flex-col gap-2">
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            maxLength={200}
            rows={3}
            required
            autoFocus
            className="rounded border border-zinc-300 px-3 py-2"
          />
          <button
            disabled={busy || timeUp || !text.trim()}
            className="rounded bg-zinc-900 px-4 py-2 text-white disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900"
          >
            Send
          </button>
          {error && <p className="text-sm text-red-600">{error}</p>}
        </form>
      )}

      <p className="text-sm text-zinc-500">
        {game.submitted_count} of {n} sent
      </p>
    </div>
  );
}

// Whole seconds until `endsAt` on the API's clock, never below zero.
function useSecondsLeft(endsAt: string | null, offset: number) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 250);
    return () => clearInterval(id);
  }, []);
  if (!endsAt) return 0;
  return Math.max(0, Math.ceil((Date.parse(endsAt) - (now + offset)) / 1000));
}

// The plain end screen (3h), until step 5's reveal: every chain in order.
function Chains({ chains }: { chains: Entry[][] }) {
  return (
    <div className="flex w-full max-w-xl flex-col gap-6 text-left">
      <h2 className="text-center text-2xl font-semibold">Every chain</h2>
      {chains.map((entries, chain) => (
        <section key={chain} className="flex flex-col gap-2 rounded border border-zinc-300 p-4">
          <h3 className="text-sm text-zinc-500">{entries[0]?.name}&apos;s prompt</h3>
          <ol className="flex flex-col gap-2">
            {entries.map((entry) => (
              <li key={entry.step}>
                <span className="text-sm text-zinc-500">{entry.name}: </span>
                {entry.text ?? <span className="italic text-zinc-500">ran out of time</span>}
              </li>
            ))}
          </ol>
        </section>
      ))}
    </div>
  );
}
