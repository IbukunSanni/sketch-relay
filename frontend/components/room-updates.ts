"use client";

import type { RealtimeChannel } from "@supabase/supabase-js";
import { useCallback, useEffect, useRef } from "react";

import { getSession, supabase } from "@/lib/supabase";

// Calls `onUpdate` whenever the room's row changes (D18): a start, a new
// step, the end. Row changes reach only seated players, so `enabled` waits
// for a seat. Entries have no Realtime of their own, so after a submit the
// browser sends a nudge on the same channel and the others ask the API
// again. A nudge carries nothing; the API still decides what anyone sees.
// Returns the function that sends a nudge.
export function useRoomUpdates(code: string, enabled: boolean, onUpdate: () => void) {
  const channelRef = useRef<RealtimeChannel | null>(null);
  const callback = useRef(onUpdate);

  useEffect(() => {
    callback.current = onUpdate;
  }, [onUpdate]);

  useEffect(() => {
    if (!enabled) return;
    // Set on cleanup. React runs this effect twice in development; the first
    // run must not open a channel once its cleanup has already happened.
    let cancelled = false;

    getSession().then(async (session) => {
      // Realtime checks row-level security as this player, so it needs the
      // token before the channel opens.
      await supabase.realtime.setAuth(session.access_token);
      if (cancelled) return;
      channelRef.current = supabase
        .channel(`game:${code}`)
        .on(
          "postgres_changes",
          { event: "UPDATE", schema: "public", table: "rooms", filter: `code=eq.${code}` },
          () => callback.current(),
        )
        .on("broadcast", { event: "nudge" }, () => callback.current())
        .subscribe((status) => {
          // Anything that changed before the channel opened is fetched now.
          if (status === "SUBSCRIBED") callback.current();
        });
    });

    return () => {
      cancelled = true;
      if (channelRef.current) supabase.removeChannel(channelRef.current);
      channelRef.current = null;
    };
  }, [code, enabled]);

  return useCallback(() => {
    channelRef.current?.send({ type: "broadcast", event: "nudge", payload: {} });
  }, []);
}
