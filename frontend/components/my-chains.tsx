"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { api, type MyChain } from "@/lib/api";

// Every chain I added to, the latest first (D29). An open one shows only how
// many panels it has; a finished one links to its page.
export default function MyChains() {
  const [chains, setChains] = useState<MyChain[] | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api<MyChain[]>("/me/chains")
      .then(setChains)
      .catch((e) => setError(e instanceof Error ? e.message : "Something went wrong"));
  }, []);

  if (error) return <p className="text-red-600">{error}</p>;
  if (!chains) return <p className="text-zinc-500">Loading your chains</p>;
  if (chains.length === 0) {
    return <p className="text-zinc-500">You haven&apos;t added to a chain yet.</p>;
  }
  return (
    <ul className="flex w-full max-w-md flex-col gap-2 text-left">
      {chains.map((chain) => (
        <li key={chain.id}>
          {chain.finished ? (
            <Link
              href={`/chain/${chain.id}`}
              className="flex flex-col rounded border border-zinc-300 p-3 hover:border-zinc-500"
            >
              <span className="text-sm text-zinc-500">Finished</span>
              <span className="underline">{chain.prompt}</span>
            </Link>
          ) : (
            <div className="flex flex-col rounded border border-zinc-300 p-3 text-zinc-500">
              <span className="text-sm">Still going</span>
              <span>
                {chain.panels} of {chain.length} panels
              </span>
            </div>
          )}
        </li>
      ))}
    </ul>
  );
}
