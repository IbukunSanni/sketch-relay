import { notFound } from "next/navigation";

// Reads the API from the server with no sign-in: finished chains are anyone's
// (D28). Kept apart from lib/api.ts, which signs this browser in.
// A missing chain, or an id that isn't one, shows the 404 page.
export async function readPublic<T>(path: string): Promise<T> {
  const res = await fetch(`${process.env.NEXT_PUBLIC_API_URL}${path}`);
  if (res.status === 404 || res.status === 422) notFound();
  if (!res.ok) throw new Error(`The API answered ${res.status}`);
  return res.json();
}
