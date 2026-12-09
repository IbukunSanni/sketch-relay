"use client";

import Link from "next/link";
import { useCallback, useEffect, useEffectEvent, useRef, useState } from "react";

import Canvas, { type CanvasHandle } from "@/components/canvas";
import { api, ApiError, type Entry, type Game as GameView, type Upload } from "@/lib/api";
import { supabase } from "@/lib/supabase";

// The game once the host has started: this player's turn at each step, the
// reveal, then every chain at the end. `tick` changes whenever the room's row changes or
// another player submits (useRoomUpdates), and the view is asked for again.
export default function Game({
  code,
  host,
  tick,
  nudge,
}: {
  code: string;
  host: boolean;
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

  // Only before the first view. Later, a failed refresh keeps what's on screen:
  // replacing it would throw away a drawing in progress.
  if (!game && error) return <p className="text-red-600">{error}</p>;
  if (!game) return <p className="text-zinc-500">Loading game</p>;
  if (game.status === "finished" && game.chains) return <Chains chains={game.chains} />;
  if (game.chains && game.step !== null && game.player_count !== null) {
    return (
      <Reveal
        code={code}
        host={host}
        chains={game.chains}
        position={game.step}
        n={game.player_count}
        hostUntil={game.step_ends_at}
        offset={offset}
        refresh={refresh}
      />
    );
  }
  if (game.seat === null || game.step === null || game.player_count === null) {
    return <p className="text-zinc-500">This game started before you joined.</p>;
  }
  // Keyed by step, so the text box, canvas and countdown start fresh each step.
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
  const canvas = useRef<CanvasHandle>(null);

  async function send() {
    setBusy(true);
    setError("");
    try {
      if (game.drawing) {
        // The API picks the path and signs it; the PNG goes straight to
        // Storage, then the API checks it arrived (D5).
        const png = await canvas.current?.toPng();
        if (!png) throw new Error("Couldn't read the drawing");
        const upload = await api<Upload>(`/rooms/${code}/drawing-upload`, { step });
        const { error } = await supabase.storage
          .from("drawings")
          .uploadToSignedUrl(upload.path, upload.token, png, {
            contentType: "image/png",
            upsert: true,
          });
        if (error) throw new Error(error.message);
        await api(`/rooms/${code}/entries`, { step });
      } else {
        await api(`/rooms/${code}/entries`, { step, text });
      }
      nudge();
      refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
      setBusy(false);
    }
  }

  // When time runs out, whatever is in the text box or on the canvas is sent
  // for this player. The API keeps the step open a few seconds for it.
  const sendWhatIsThere = useEffectEvent(() => {
    if (game.submitted || busy) return;
    const something = game.drawing ? !canvas.current?.isEmpty() : text.trim() !== "";
    if (something) send();
  });
  useEffect(() => {
    if (timeUp) sendWhatIsThere();
  }, [timeUp]);

  // At zero, ask the API to move on. It checks the stored deadline against
  // its own clock and answers 409 while it's early, so ask again each
  // second; any other failure is asked again too, or the game would sit at
  // zero. Every browser asks; the API moves the step once. When the step
  // changes this Turn is replaced, which stops the loop.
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

  const sendButton = (
    <button
      type={game.drawing ? "button" : "submit"}
      onClick={game.drawing ? send : undefined}
      disabled={busy || timeUp || (!game.drawing && !text.trim())}
      className="rounded bg-zinc-900 px-4 py-2 text-white disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900"
    >
      {busy ? "Sending" : "Send"}
    </button>
  );

  return (
    <div
      className={`flex w-full flex-col items-center gap-4 ${game.drawing ? "max-w-[800px]" : "max-w-md"}`}
    >
      <div className="flex w-full justify-between text-sm text-zinc-500">
        <span>
          Step {step + 1} of {n}
        </span>
        <span className={left <= 5 ? "font-semibold text-red-600" : ""}>
          {timeUp ? "Time's up" : `${left} s`}
        </span>
      </div>

      {step === 0 ? (
        <p className="text-lg">Write a prompt for someone to draw.</p>
      ) : game.drawing ? (
        <>
          <p className="text-sm text-zinc-500">Draw this</p>
          <p className="w-full rounded border border-zinc-300 p-3 text-lg">
            {game.received ?? (
              <span className="text-zinc-500">
                Nothing: the last player ran out of time. Draw anything.
              </span>
            )}
          </p>
        </>
      ) : (
        <>
          <p className="text-sm text-zinc-500">Describe this drawing</p>
          {game.received_image ? (
            <Drawing src={game.received_image} alt="The drawing you received" />
          ) : (
            <p className="w-full rounded border border-zinc-300 p-3 text-zinc-500">
              Nothing: the last player ran out of time. Write anything.
            </p>
          )}
        </>
      )}

      {game.submitted ? (
        <p className="text-zinc-500">Sent. Waiting for the others.</p>
      ) : game.drawing ? (
        <div className="flex w-full flex-col gap-2">
          <Canvas ref={canvas} showExport={false} />
          {sendButton}
          {error && <p className="text-sm text-red-600">{error}</p>}
        </div>
      ) : (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            send();
          }}
          className="flex w-full flex-col gap-2"
        >
          <textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            maxLength={200}
            rows={3}
            required
            autoFocus
            className="rounded border border-zinc-300 px-3 py-2"
          />
          {sendButton}
          {error && <p className="text-sm text-red-600">{error}</p>}
        </form>
      )}

      <p className="text-sm text-zinc-500">
        {game.submitted_count} of {n} sent
      </p>
    </div>
  );
}

// A drawing from Storage. A plain <img>: the links are signed and expire, so
// next/image's proxy and cache would only get in the way.
export function Drawing({ src, alt }: { src: string; alt: string }) {
  // Every view of the game signs a new link to the same drawing. Keeping the
  // first stops the picture loading again whenever someone sends.
  const [link] = useState(src);
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src={link}
      alt={alt}
      width={800}
      height={600}
      className="h-auto w-full max-w-[800px] border border-zinc-300 bg-white"
    />
  );
}

// Whole seconds until `endsAt` on the API's clock, never below zero.
export function useSecondsLeft(endsAt: string | null, offset: number) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    const id = setInterval(() => setNow(Date.now()), 250);
    return () => clearInterval(id);
  }, []);
  if (!endsAt) return 0;
  return Math.max(0, Math.ceil((Date.parse(endsAt) - (now + offset)) / 1000));
}

// One chain at a time, one entry at a time, the same on every screen.
function Reveal({
  code,
  host,
  chains,
  position,
  n,
  hostUntil,
  offset,
  refresh,
}: {
  code: string;
  host: boolean;
  chains: Entry[][];
  position: number;
  n: number;
  hostUntil: string | null;
  offset: number;
  refresh: () => void;
}) {
  const chain = Math.floor(position / n);
  const end = useRef<HTMLDivElement>(null);

  // A chain with drawings is taller than a screen; follow the newest entry.
  useEffect(() => {
    end.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [position]);

  return (
    <div className="flex w-full max-w-xl flex-col gap-4">
      <p className="text-sm text-zinc-500">
        Chain {chain + 1} of {n}
      </p>
      <Chain key={chain} entries={chains[chain]} />
      <div ref={end}>
        {/* Keyed by position, so each entry starts with a fresh button. */}
        <Next
          key={position}
          code={code}
          host={host}
          position={position}
          n={n}
          hostUntil={hostUntil}
          offset={offset}
          refresh={refresh}
        />
      </div>
    </div>
  );
}

// The host's button. It goes to everyone if the host is quiet for a while,
// so a host who has left doesn't end the party; the API checks the same.
function Next({
  code,
  host,
  position,
  n,
  hostUntil,
  offset,
  refresh,
}: {
  code: string;
  host: boolean;
  position: number;
  n: number;
  hostUntil: string | null;
  offset: number;
  refresh: () => void;
}) {
  const left = useSecondsLeft(hostUntil, offset);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function next() {
    setBusy(true);
    setError("");
    try {
      await api(`/rooms/${code}/reveal`, { step: position });
      refresh();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
      setBusy(false);
    }
  }

  if (!host && left > 0) {
    return <p className="text-sm text-zinc-500">The host shows the next one.</p>;
  }
  return (
    <>
      <button
        onClick={next}
        disabled={busy}
        className="rounded bg-zinc-900 px-4 py-2 text-white disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900"
      >
        {position + 1 === n * n ? "Finish" : (position + 1) % n === 0 ? "Next chain" : "Next"}
      </button>
      {error && <p className="text-sm text-red-600">{error}</p>}
    </>
  );
}

// After the reveal: every chain in order, to scroll back through.
function Chains({ chains }: { chains: Entry[][] }) {
  return (
    <div className="flex w-full max-w-xl flex-col gap-6">
      <h2 className="text-2xl font-semibold">Every chain</h2>
      {chains.map((entries, chain) => (
        <Chain key={chain} entries={entries} />
      ))}
      <Link href="/" className="underline">
        New room
      </Link>
    </div>
  );
}

export function Chain({ entries }: { entries: Entry[] }) {
  return (
    <section className="flex flex-col gap-2 rounded border border-zinc-300 p-4 text-left">
      <h3 className="text-sm text-zinc-500">{entries[0].name}&apos;s prompt</h3>
      <ol className="flex flex-col gap-3">
        {entries.map((entry) => (
          <li key={entry.step} className="flex flex-col gap-1">
            <span className="text-sm text-zinc-500">
              {entry.name} {entry.step === 0 ? "wrote" : entry.step % 2 ? "drew" : "described"}
            </span>
            {entry.image ? (
              <Drawing src={entry.image} alt={`${entry.name}'s drawing`} />
            ) : entry.text ? (
              <span>{entry.text}</span>
            ) : (
              <span className="italic text-zinc-500">ran out of time</span>
            )}
          </li>
        ))}
      </ol>
    </section>
  );
}
