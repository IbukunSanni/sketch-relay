import Link from "next/link";

import ApiStatus from "@/components/api-status";
import CreateRoom from "@/components/create-room";
import DbStatus from "@/components/db-status";
import JoinCode from "@/components/join-code";
import PlayerId from "@/components/player-id";
import ProfileName from "@/components/profile-name";

export default function Home() {
  return (
    <main className="flex flex-1 flex-col items-center justify-center gap-4 p-8 text-center">
      <h1 className="text-4xl font-semibold tracking-tight">Sketch Relay</h1>
      <p className="max-w-sm text-lg text-zinc-600 dark:text-zinc-400">
        Write a prompt, draw what you&apos;re given, describe what you see.
      </p>
      <ProfileName />
      <Link
        href="/play"
        className="rounded bg-zinc-900 px-6 py-2 text-lg text-white dark:bg-zinc-100 dark:text-zinc-900"
      >
        Play
      </Link>
      <nav className="flex gap-4 text-sm text-zinc-500 underline">
        <Link href="/gallery">Gallery</Link>
        <Link href="/my-chains">My chains</Link>
      </nav>
      <p className="text-sm text-zinc-500">Or play live with friends in a room:</p>
      <CreateRoom />
      <JoinCode />
      <ApiStatus />
      <DbStatus />
      <PlayerId />
    </main>
  );
}
