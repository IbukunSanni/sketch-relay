"use client";

import { useCallback, useEffect, useState } from "react";

import Game from "@/components/game";
import NameForm from "@/components/name-form";
import { useRoomUpdates } from "@/components/room-updates";
import WhoIsHere from "@/components/who-is-here";
import { api, type Room } from "@/lib/api";

// One room: the code to share, a name form until this player has a seat,
// then who's here and, for the host, Start. Once the game starts every
// seated browser switches to it together, when the room's row changes (D18).
// `room` is only set in the browser, after the API answers, so `window` is
// safe to read below it.
export default function Lobby({ code }: { code: string }) {
  const [room, setRoom] = useState<Room | null>(null);
  const [error, setError] = useState("");
  // Goes up on every row change or nudge, so the game view asks again.
  const [tick, setTick] = useState(0);

  const load = useCallback(() => {
    api<Room>(`/rooms/${code}`)
      .then(setRoom)
      .catch((e) => setError(e instanceof Error ? e.message : "Something went wrong"));
  }, [code]);

  useEffect(() => {
    load();
  }, [load]);

  const onUpdate = useCallback(() => {
    load();
    setTick((t) => t + 1);
  }, [load]);
  const nudge = useRoomUpdates(code, Boolean(room?.me), onUpdate);

  async function join(name: string) {
    setRoom(await api<Room>(`/rooms/${code}/join`, { name }));
  }

  // Only before the room first loads. Later, a failed reload keeps what's on
  // screen: replacing it would throw away a drawing in progress.
  if (!room && error) return <p className="text-red-600">{error}</p>;
  if (!room) return <p className="text-zinc-500">Loading room</p>;

  if (room.me && room.status !== "lobby") {
    return (
      <>
        <p className="text-sm text-zinc-500">
          Room <span className="font-mono">{room.code}</span> · {room.me.name}
        </p>
        <Game code={room.code} host={room.host} tick={tick} nudge={nudge} />
      </>
    );
  }

  return (
    <>
      <p className="text-sm text-zinc-500">Room</p>
      <h1 className="font-mono text-5xl font-semibold tracking-widest">{room.code}</h1>
      <p className="text-sm text-zinc-500">
        Invite: {window.location.host}/room/{room.code}
      </p>
      {room.me ? (
        <>
          <WhoIsHere code={room.code} me={room.me} />
          {room.host ? (
            <StartButton code={room.code} onStarted={load} />
          ) : (
            <p className="text-sm text-zinc-500">Waiting for the host to start.</p>
          )}
        </>
      ) : (
        <NameForm button="Join" onSubmit={join} />
      )}
    </>
  );
}

function StartButton({ code, onStarted }: { code: string; onStarted: () => void }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function start() {
    setBusy(true);
    setError("");
    try {
      await api(`/rooms/${code}/start`, {});
      onStarted();
    } catch (e) {
      setError(e instanceof Error ? e.message : "Something went wrong");
      setBusy(false);
    }
  }

  return (
    <div className="flex flex-col items-center gap-1">
      <button
        onClick={start}
        disabled={busy}
        className="rounded bg-zinc-900 px-4 py-2 text-white disabled:opacity-50 dark:bg-zinc-100 dark:text-zinc-900"
      >
        Start game
      </button>
      <p className="text-xs text-zinc-500">Everyone seated now plays; 3 players or more.</p>
      {error && <p className="text-sm text-red-600">{error}</p>}
    </div>
  );
}
