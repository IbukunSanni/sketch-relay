import Link from "next/link";
import { Suspense } from "react";

import type { Gallery } from "@/lib/api";
import { readPublic } from "@/lib/public-api";

type SearchParams = PageProps<"/gallery">["searchParams"];

// Finished chains, newest first, for anyone (D28).
export default function GalleryPage({ searchParams }: PageProps<"/gallery">) {
  return (
    <main className="flex flex-1 flex-col items-center gap-4 p-4 text-center">
      <h1 className="text-2xl font-semibold">Gallery</h1>
      <Suspense fallback={<p className="text-zinc-500">Loading the gallery</p>}>
        <Cards searchParams={searchParams} />
      </Suspense>
      <nav className="flex gap-4 text-sm text-zinc-500 underline">
        <Link href="/play">Play</Link>
        <Link href="/">Home</Link>
      </nav>
    </main>
  );
}

async function Cards({ searchParams }: { searchParams: SearchParams }) {
  const { before } = await searchParams;
  const gallery = await readPublic<Gallery>(
    typeof before === "string" ? `/chains?before=${encodeURIComponent(before)}` : "/chains",
  );
  if (gallery.chains.length === 0) {
    return <p className="text-zinc-500">No finished chains yet.</p>;
  }
  return (
    <>
      <ul className="grid w-full max-w-3xl gap-4 sm:grid-cols-2">
        {gallery.chains.map((card) => (
          <li key={card.id}>
            <Link
              href={`/chain/${card.id}`}
              className="flex h-full flex-col gap-2 rounded border border-zinc-300 p-3 text-left hover:border-zinc-500"
            >
              <span className="text-sm text-zinc-500">Started as</span>
              <span>{card.prompt}</span>
              {card.drawing && (
                // eslint-disable-next-line @next/next/no-img-element
                <img
                  src={card.drawing}
                  alt="The chain's first drawing"
                  width={800}
                  height={600}
                  loading="lazy"
                  className="h-auto w-full border border-zinc-300 bg-white"
                />
              )}
              <span className="text-sm text-zinc-500">Ended as</span>
              <span>{card.last}</span>
            </Link>
          </li>
        ))}
      </ul>
      {gallery.more && (
        <Link href={`/gallery?before=${encodeURIComponent(gallery.more)}`} className="underline">
          Older chains
        </Link>
      )}
    </>
  );
}
