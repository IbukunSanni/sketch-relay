import Link from "next/link";

import MyChains from "@/components/my-chains";

export default function MyChainsPage() {
  return (
    <main className="flex flex-1 flex-col items-center gap-4 p-4 text-center">
      <h1 className="text-2xl font-semibold">My chains</h1>
      <MyChains />
      <nav className="flex gap-4 text-sm text-zinc-500 underline">
        <Link href="/play">Play</Link>
        <Link href="/gallery">Gallery</Link>
        <Link href="/">Home</Link>
      </nav>
    </main>
  );
}
