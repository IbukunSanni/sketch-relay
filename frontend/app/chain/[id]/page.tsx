import Link from "next/link";
import { Suspense } from "react";

import { Chain } from "@/components/game";
import type { ChainView } from "@/lib/api";
import { readPublic } from "@/lib/public-api";

type Params = PageProps<"/chain/[id]">["params"];

// A finished chain, for anyone with the link, signed in or not (D28). The
// shell renders at once; the chain streams in when the API answers.
export default function ChainPage({ params }: PageProps<"/chain/[id]">) {
  return (
    <main className="flex flex-1 flex-col items-center gap-4 p-4 text-center">
      <Suspense fallback={<p className="text-zinc-500">Loading the chain</p>}>
        <FinishedChain params={params} />
      </Suspense>
      <nav className="flex gap-4 text-sm text-zinc-500 underline">
        <Link href="/play">Play</Link>
        <Link href="/gallery">Gallery</Link>
      </nav>
    </main>
  );
}

async function FinishedChain({ params }: { params: Params }) {
  const { id } = await params;
  // Always a fresh read: the drawing links it carries run out after an hour.
  const chain = await readPublic<ChainView>(`/chains/${encodeURIComponent(id)}`);
  const entries = chain.panels.map((panel) => ({
    step: panel.position,
    name: panel.name ?? "Someone",
    text: panel.text,
    image: panel.image,
  }));
  return (
    <div className="flex w-full max-w-xl flex-col gap-4">
      <h1 className="text-2xl font-semibold">A finished chain</h1>
      <Chain entries={entries} />
    </div>
  );
}
