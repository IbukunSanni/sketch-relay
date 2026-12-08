-- Project: SketchRelay (ref mlotvdwaxuwjldpdgjar). Run in its SQL Editor,
-- after 0003.
--
-- Drop-in play (D23, D25): chains that stand alone, the panels on them, and
-- the name a player goes by outside a room. The room tables are untouched.
-- Only the API reads or writes these, with the secret key (D2); row-level
-- security is on with no policies, so a browser reads nothing here (D28).

-- The name shown under a player's panels, asked once.
create table public.profiles (
  user_id uuid primary key references auth.users (id) on delete cascade,
  name text not null check (char_length(name) between 1 and 20),
  created_at timestamptz not null default now()
);

create table public.chains (
  id uuid primary key default gen_random_uuid(),
  -- 9 panels (D24): odd, so a chain starts and ends on words. Change the
  -- check too if that changes.
  length int not null default 9 check (length >= 3 and length % 2 = 1),
  status text not null default 'open' check (status in ('open', 'finished')),
  created_at timestamptz not null default now(),
  -- The gallery's order, newest first (D28).
  finished_at timestamptz,
  -- Who holds the chain and until when (D26). A hold past its time is free
  -- again, so nothing has to clear it.
  held_by uuid references auth.users (id) on delete set null,
  held_until timestamptz,
  check ((status = 'finished') = (finished_at is not null)),
  check ((held_by is null) = (held_until is null))
);

create table public.panels (
  id uuid primary key default gen_random_uuid(),
  chain_id uuid not null references public.chains (id) on delete cascade,
  -- From 0, the starting prompt.
  position int not null check (position >= 0),
  -- A profile, so a panel always has a name to show. Null only if that
  -- player is deleted later; the chain keeps the panel.
  author_id uuid references public.profiles (user_id) on delete set null,
  text text check (text is null or char_length(text) between 1 and 200),
  -- The drawing in the "drawings" bucket, at chains/{chain}/{position}.png.
  image_path text,
  created_at timestamptz not null default now(),
  -- Even positions are words, odd ones drawings (D24). A panel is only
  -- stored when something was sent, so exactly one of the two is there.
  check ((position % 2 = 0) = (text is not null)),
  check ((text is null) <> (image_path is null)),
  -- A second send for the same position fails here, whatever the API
  -- checked before it.
  unique (chain_id, position)
);

alter table public.profiles enable row level security;
alter table public.chains enable row level security;
alter table public.panels enable row level security;

grant select, insert, update, delete on public.profiles, public.chains, public.panels to service_role;
