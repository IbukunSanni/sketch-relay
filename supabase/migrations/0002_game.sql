-- Project: SketchRelay (ref mlotvdwaxuwjldpdgjar). Run in its SQL Editor,
-- after 0001.
--
-- The game, text only: a room's state, the entries on its chains, and what a
-- seated player's browser may read so it hears the step change (D18). The
-- API still makes every write, with the secret key (D2).

-- A room's state. In the lobby, step, step_ends_at and player_count are null.
alter table public.rooms
  add column status text not null default 'lobby'
    check (status in ('lobby', 'playing', 'reveal', 'finished')),
  -- The step being played, from 0.
  add column step int check (step >= 0),
  -- When the current step's time is up (D3).
  add column step_ends_at timestamptz,
  -- n, frozen when the host starts (D17); the game needs 3 or more.
  add column player_count int check (player_count >= 3);

-- One entry per chain per step. Whether a step is text or a drawing follows
-- from its number (0 and even: text, odd: drawing), so no column says it;
-- step 4 adds the drawing's image path.
create table public.entries (
  id uuid primary key default gen_random_uuid(),
  room_id uuid not null references public.rooms (id) on delete cascade,
  chain int not null check (chain >= 0),
  step int not null check (step >= 0),
  -- Whose turn it was, set even when time ran out first.
  author_player_id uuid not null references public.players (id) on delete cascade,
  -- Null when time ran out with no answer (D17).
  text text check (text is null or char_length(text) between 1 and 200),
  created_at timestamptz not null default now(),
  -- A second submit for the same chain and step fails here, whatever the
  -- API checked before it.
  unique (room_id, chain, step)
);

alter table public.entries enable row level security;
grant select, insert, update, delete on public.entries to service_role;

-- D18: a signed-in player's browser may read its own seats, and the rooms it
-- is seated in, and nothing else. Anonymous sign-ins use the authenticated
-- role. Entries get no policy: only the API reads them.
grant select on public.rooms, public.players to authenticated;

create policy "read own seats" on public.players
  for select to authenticated
  using (user_id = auth.uid());

-- The subquery sees only the asker's own players rows, through the policy
-- above, which is all it needs.
create policy "read rooms you are seated in" on public.rooms
  for select to authenticated
  using (exists (
    select 1 from public.players p
    where p.room_id = rooms.id and p.user_id = auth.uid()
  ));

-- Realtime sends a listener a row change only if these policies let that
-- listener read the row.
alter publication supabase_realtime add table public.rooms;
