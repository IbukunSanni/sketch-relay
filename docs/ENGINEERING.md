# Engineering

The plan, the architecture and every decision behind them. A decision is
written here before it becomes code, and each step's status is updated when
its check passes.

*Started 9 November 2026. Built 10–15 November; part 4 of the raytracer series
starts on the 16th, and anything past the MVP waits for the 4 December list.*

---

## What it is

An original party game in the drawing-telephone genre. Everyone writes a
prompt and passes it on. The next player draws it, the next describes the
drawing, the next draws that description, and so on until every chain comes
home. Then the room watches each chain unfold. Its name, look and art are its
own.

## Done when

Four people on four devices finish one full game from a shared link on the
live URL, and the reveal shows every chain in the right order. A drawing made
with a pen shows its pressure in the reveal (D11).

---

## Working agreement

- **One runnable step at a time.** A step is done when its check passes in the
  browser, not when the code is written.
- **I write the core:** the canvas, the rotation and the step transitions.
  Claude reviews them and gives hints, not fixes, unless I ask. Claude may
  write plumbing (config, wiring, boilerplate), and I review every diff.
- **Predict first.** Before running a piece, I say what I expect to see.
- **Decisions are written here first,** in the table below, and stay
  *Proposed* until I agree.
- **Commits happen when I say so,** one line each.

---

## Decisions

| # | Decision | Why | Status |
|---|---|---|---|
| D1 | **Front end:** Next.js (App Router), TypeScript and Tailwind on **Vercel**. **Data:** **Supabase** for Postgres, Realtime and Storage. GitHub for the code | My strongest tools | ✅ Agreed 9 Nov |
| D2 | **The server decides, the browser asks.** Every change to game state goes through the API (D8); a browser never writes game state | One source of truth; a player can't skip a step or write into another chain | ✅ Agreed 10 Nov |
| D3 | **Timers are stored deadlines, with no timer on the server.** Starting or advancing a step writes `rooms.step_ends_at`. A step advances when its last entry arrives, or when a browser's countdown reaches zero and it calls `POST /advance`; the API checks the stored deadline against its own clock, never the browser's. The advance is one `UPDATE rooms SET step = r + 1 … WHERE id = … AND step = r`, so two requests at once advance the game once | Re-settled for D8 at step 3. An in-memory timer on Railway is lost on every redeploy or restart; a stored deadline is not, and nothing runs between requests. **The cost:** if every browser in a room closes, the game waits, which is fine, as nobody is playing | ✅ Agreed 11 Nov |
| D4 | **No accounts:** Supabase anonymous sign-in; the API checks Supabase's token on every request | Joining a party game should take a name, nothing more, while the server still knows who is who | ✅ Agreed 10 Nov |
| D5 | **Drawings are PNGs** in Storage, one per entry. The API checks it's your turn and returns a signed upload URL for that one path; the browser uploads straight to Storage | The server still decides, but image bytes never pass through it | ✅ Agreed 2 Dec |
| D6 | ~~Railway only if needed; no AWS~~ | | Superseded by D8 |
| D7 | The GitHub repo is **public** | Portfolio work, like the raytracer and the globe; no secrets ever reach git | ✅ Agreed 9 Nov |
| D8 | **Back end: Python and FastAPI on Railway.** One repo: `frontend/` (Next.js, deployed by Vercel) and `backend/` (FastAPI, deployed by Railway) | My choice: a Python backend to build that skill, and Python's image libraries ready for later features. **The cost:** two services and two deploys, CORS, checking Supabase tokens in Python, and types written twice (TypeScript and Pydantic); about a day more inside 10–15 Nov | ✅ Agreed 9 Nov |
| D9 | **The domain is `playsketchrelay.com`**, bought on Vercel. `www.playsketchrelay.com` serves the front end and the bare domain redirects to it. The API will live at `api.playsketchrelay.com` | `sketchrelay.com` was taken (registered 22 Sep 2026 by someone else). The name may still change; I accept that risk | ✅ Agreed 10 Nov |
| D10 | **Python tooling:** Python 3.12, pinned in `backend/.python-version`; a `.venv` and pip; `requirements.txt` with exact versions of `fastapi` and `uvicorn`. The app is `app` in `backend/main.py` | The plainest setup that deploys as-is: Railway's builder reads `.python-version` (it would pick 3.13 otherwise, not what runs here) and, with FastAPI and uvicorn listed, starts `uvicorn main:app` on Railway's port by itself, so no Railway config file | ⬜ Proposed |
| D11 | **Pressure sensitivity is a must-have.** On any device that reports pen pressure, pressing harder draws a thicker line, in every draw step. It is never cut to save time. A mouse or a finger draws at an even width; no pressure is faked from stroke speed | My key feature, as an artist. Not everyone has a pen or tablet, but the game must reward the people who do. Even width keeps real pressure a pen's reward, and needs no smoothing | ✅ Agreed 10 Nov |
| D12 | **The API reaches Supabase through the `supabase` Python client**, over HTTPS, with the secret key, on the server only. The project is **SketchRelay** in the Aibeekoding organisation, in us-east-2 (Ohio), near Railway's US East | One client for tables and Storage: an update filtered on the current step is the conditional advance step 3 needs (one SQL `UPDATE … WHERE step = r`, so two requests can't both win), and its signed upload URLs are D5. No database connection pool to run on Railway. Nearby regions keep each API-to-database call short | ✅ Agreed 10 Nov |
| D13 | **Room codes are 4 letters** from A–Z without I and O (24 letters, 331,776 codes). The API picks one at random and tries again if it's taken. The link is `/room/CODE` | Short enough to read aloud across a room; no I or O, so nobody types 1 or 0 | ✅ Agreed 10 Nov |
| D14 | **The API checks a player's token by asking Supabase** (`auth.get_user(token)`) on every request that needs one; no valid token, 401 | The simplest correct check, with no key handling in Python. It costs one call to Supabase per request; verifying the token locally against Supabase's public keys (JWKS) can replace it if that's too slow | ✅ Agreed 10 Nov |
| D15 | **The lobby is Realtime Presence** on channel `room:CODE`: each browser announces its name and seat, and the list is whoever is connected now. Seats live in `players`, written only by the API | Presence drops a player who closes the tab, so "see each other join and leave" needs no extra code, and the API stays the only writer (D2). **The cost:** the channel is public, so anyone with the code could show up in the list under any name; nothing they announce reaches the database | ✅ Agreed 10 Nov |
| D16 | **SQL lives in the repo**, as numbered files in `supabase/migrations/`, run in SketchRelay's SQL Editor | The database can be rebuilt from git, and each file names the project it belongs to | ✅ Agreed 10 Nov |
| D17 | **Everyone seated when the host presses Start plays.** Seats already run 0 to *n* − 1 with no gaps (a new seat is one past the highest, and rows are never deleted), so a seat is the player's *i* in the rotation. *n* is frozen in `rooms.player_count`, and joining after the start is refused (409). A seat whose owner has left still gets turns: when time is up, its missing entries are stored empty, so every chain carries on | The rotation needs a fixed *n* and numbers with no gaps, and the seats already are that. Presence (D15) knows who is connected, but it lives in the browsers, and the server decides (D2). **The cost:** a player who leaves leaves blanks in the chains | ✅ Agreed 11 Nov |
| D18 | **Browsers hear about a new step through Realtime row changes on `rooms`**, as the architecture shows. Two select policies make that possible: a signed-in user reads their own `players` rows, and the `rooms` they're seated in. `rooms` joins the `supabase_realtime` publication. On a change, the browser asks the API for its view of the game; `entries` keep no policy, so the browser never reads them directly | Realtime checks row-level security for each listener, so without the policies nobody hears anything. The database is the one place the step changes, so it is the one place to listen. **The cost:** a seated player can read their room's row: code, host, status, step and deadline, nothing secret | ✅ Agreed 11 Nov |
| D19 | **Backend tests use pytest**, pinned in `backend/requirements-dev.txt` (7.4.3, the version installed here), which Railway never installs. Tests live in `backend/tests/`; run them with `python -m pytest` from `backend/` | The plainest runner; `python -m` puts `backend/` on the import path, so a test imports `game` with no package setup | ✅ Agreed 11 Nov |
| D20 | **Entries have no Realtime; a submit sends a nudge.** After a submit, the browser broadcasts an empty `nudge` on the room's channel, `game:CODE`, which also carries D18's row changes; every browser that hears it asks the API for its view again | "How many have sent" changes with every entry, but entries stay unreadable to browsers (D18) and the room's row only changes at a new step. A nudge carries nothing, so what anyone sees still comes from the API (D2). **The cost:** the channel is public like D15's, so anyone with the code could send nudges, which only cause extra reads | ⬜ Proposed; built 2 Dec |
| D21 | **Time running out sends what's there.** At zero, a browser sends whatever is in its text box or on its canvas, and the API keeps the step open 5 s more (`GRACE_SECONDS`) before it stores anything empty | People draw until the last second; losing the drawing would be the worst thing the game could do. **The cost:** a step where someone sends nothing lasts 5 s longer | ⬜ Proposed; built 3 Dec |
| D22 | **The reveal is one counter.** In the reveal, `rooms.step` counts the entries shown, through every chain in turn, and `step_ends_at` is when the host stops being the only one who can move it on: 20 s after the last move (`HOST_SECONDS`). The API sends a browser only what has been shown | Both columns are free by then, so no new ones; and a host who leaves doesn't end the party, though the API can't see who is connected (D15) | ⬜ Proposed; built 3 Dec |
| D23 | **Drop-in play becomes the main way to play.** Anyone opens the site, presses Play, adds one panel to a chain and leaves; a chain fills up over hours or days from whoever comes by. Rooms, the lobby and the live reveal stay as built until it's decided whether they stay as a friends mode | What I wanted from the start: a drawing chain anyone can add to, with real pen pressure (D11). A party game needs everyone at once; drop-in only needs people to come by. **The cost:** a chain only finishes if enough people come by, about 2–3 times its length playing each day for it to finish within a day. Until then it's me and friends | ✅ Agreed 7 Dec |
| D24 | **A chain is 9 panels:** a written prompt, then draw and describe in turn, so it ends on words. The length is a column on the chain, so it can change | Ending on words puts the last line next to the first prompt, which is where the joke is, and 9 is short enough for a small group to finish. **The cost:** 9 turns per chain; D27 lets the same people come back | ✅ Agreed 7 Dec |
| D25 | **Chains stand alone, in new tables.** `chains`: id, length, open or finished, when it started, and D26's hold. `panels`: chain, position from 0, author (the signed-in user's id), and text or a drawing, one per position. `profiles`: a user's display name, asked once. Drawings go in the same `drawings` bucket at `chains/{chain}/{position}.png`. The room tables stay as they are | The room game keeps working untouched while drop-in is built. A drop-in player has no seat, so a panel points at the user, and the name has to live somewhere outside a room | ✅ Agreed 7 Dec |
| D26 | **The API hands out turns and holds them.** `POST /play` gives back the chain you already hold, or holds one for you: an open chain nobody holds, where you didn't add the last panel, the one with the most panels first (ties at random). The hold is one `UPDATE chains SET held_by = me, held_until = … WHERE id = … AND (held_until IS NULL OR held_until < now())`, so two players can't hold one chain; 3 minutes to draw, 1 to write, plus D21's grace. A panel is stored only while you hold the chain, and the last one finishes it. `POST /skip` lets go; a hold that runs out frees the chain with no timer on the server (D3). With nothing open for you, Play asks you to start a chain with a prompt | In place of the rotation and step transitions, so it's the core the working agreement keeps for me. Most panels first finishes chains sooner and keeps few open, so the payoff comes faster. **The cost:** with few players, the same people keep meeting the same chains | ✅ Agreed 7 Dec |
| D27 | **A player can add to a chain more than once, never two panels in a row** | 4 or 5 friends can finish a 9-panel chain before there are strangers. **The cost:** you may meet a chain again, and two people alone could finish one between them | ✅ Agreed 7 Dec |
| D28 | **Nobody sees an open chain, except its last panel to whoever holds it; anyone sees a finished one, signed in or not.** The API serves both: `GET /chains/{id}` for a finished chain and `GET /chains` for the gallery (finished, newest first), on the pages `/chain/ID` and `/gallery`. Like entries (D18), `panels` keep no policy, so browsers never read them directly; drawings come as signed links, as now | The surprise at the end is the game, and the API stays the one reader (D2). A finished chain's link can go to anyone. **The cost:** finished chains are public, and so is everything drawn in them | ✅ Agreed 7 Dec |
| D29 | **My chains:** `GET /me/chains` lists the chains I added to. An open one shows only how many panels it has; a finished one links to its page | The reason to come back. **The cost:** it belongs to the anonymous user, so it's lost with the browser's storage until D30 | ✅ Agreed 7 Dec |
| D30 | **Before the link goes public, a sign-in can be linked to the anonymous user** (Supabase's identity linking, with Google or email), so my chains follow me from PC to tablet. Updates D4 for drop-in: playing still needs no account | In a room the anonymous user lasts an evening; in drop-in, my history is what brings me back. **The cost:** an OAuth setup, a sign-in screen, and manual linking turned on in Supabase | ✅ Agreed 7 Dec |
| D31 | **Before the link goes public, a Report button and a CAPTCHA.** A reported chain leaves the gallery until I look at it (a `hidden` column on `chains`); a CAPTCHA guards anonymous sign-ins (see Open) | Strangers' drawings will include things I don't want public, and scripts can make users in bulk. **The cost:** I moderate by hand | ✅ Agreed 7 Dec |
| D32 | **A player can add to any number of chains.** After a panel is stored, the page offers the next turn straight away, so one visit can run panel after panel. My chains (D29) lists every chain I've added to. Still one hold at a time (D26) | Drop-in gets played in bursts: a few panels, then off. One hold at a time stops one player holding chains nobody else can reach. **The cost:** with few players, someone who plays a lot meets the same chains often | ✅ Agreed 7 Dec |
| D33 | **An email when a chain I added to finishes**, if I've ticked "Email me when my chains finish" (`profiles.notify`, off until ticked). It goes to the verified email of my sign-in (D30), with the first prompt, the last line and a link to the chain's page, plus a one-click unsubscribe link. The API sends it after storing the last panel (D26), once it has answered (a FastAPI background task); one `UPDATE chains SET notified_at = now() WHERE id = … AND notified_at IS NULL` first, so each chain is mailed once | A drop-in chain finishes hours or days later, when I'm not on the site; the email is how I get the payoff. Verified addresses only, so nobody can use the game to mail strangers. **The cost:** it needs D30's email sign-in first, so D30 moves up; one email per finished chain gets noisy for heavy players (a daily digest can come later); a send that fails is not retried | ✅ Agreed 7 Dec |
| D34 | **Mail goes out through Resend**, from an address on `playsketchrelay.com`, with its DNS records added on Vercel (D9). The key lives on Railway only. Supabase's sign-in emails (D30) go through the same account, set as Supabase's SMTP | One service for both kinds of mail, with a Python library and a free plan. Supabase's built-in mail is rate-limited and meant for trying things out. **The cost:** a third service, its key and its DNS records | ✅ Agreed 7 Dec |

---

## Architecture

```mermaid
flowchart LR
  B[Browser] -- "pages" --> W[Next.js on Vercel<br/>frontend/]
  B -- "game actions<br/>(Supabase token)" --> A[FastAPI on Railway<br/>backend/]
  A -- "secret key<br/>(server only)" --> DB[(Supabase Postgres)]
  A -- "signed upload URL" --> B
  B -- "upload PNG" --> ST[(Supabase Storage)]
  DB -- "row changes" --> RT[Supabase Realtime]
  RT -- "current step, lobby presence" --> B
  B -- "read own room<br/>(row-level security)" --> DB
```

- **Browsers read, the API writes.** A browser holds the publishable key and
  can read only the room it has joined. The API holds the secret key and makes
  every write.
- **Live updates** come from Realtime: Presence for who's in the lobby, row
  changes on `rooms` for the current step.
- **Secrets:**

  | Variable | Lives in | Reaches the browser |
  |---|---|---|
  | `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | `frontend/.env.local`, Vercel | Yes, by design |
  | `NEXT_PUBLIC_API_URL` | `frontend/.env.local`, Vercel | Yes |
  | `SUPABASE_URL`, `SUPABASE_SECRET_KEY` | `backend/.env`, Railway | **Never** |

  Every `.env` file is ignored by git.

### Repo layout

```
frontend/              Next.js → Vercel
  app/                 routes only: a folder per URL
    page.tsx           /: create a room, or type a code to join one
    draw/page.tsx      /draw, the canvas on its own
    room/[code]/page.tsx  /room/CODE, the lobby
  components/          UI pieces that routes use
    canvas.tsx         the drawing canvas; reused by the draw step in step 4
    api-status.tsx     asks the API's /health from the browser, shows up or down
    db-status.tsx      asks the API's /smoke, shows the row it read from Supabase
    player-id.tsx      the start of this browser's anonymous user id
    name-form.tsx      a name and one button; create and join both use it
    create-room.tsx    name → POST /rooms → the new room's lobby
    join-code.tsx      a typed code → that room's lobby
    lobby.tsx          the room's code and invite link; the name form until seated
    who-is-here.tsx    the live list of players (Realtime Presence, D15)
    room-updates.ts    hears the room's row change, and nudges (D18, D20)
    game.tsx           a player's turn, the countdown, the reveal, every chain at the end
  lib/                 logic with no React in it
    drawing.ts         strokes, pressure to width, painting
    supabase.ts        the browser's Supabase client; anonymous sign-in, once
    api.ts             calls the API with the player's token
backend/               FastAPI → Railway
  main.py              the app: `app`, CORS, and the routers it includes
  db.py                the one Supabase client, made on first use
  auth.py              the token check (D14): `UserId`, or a 401
  game.py              the game's rules, no database: the rotation, its inverse, step deadlines
  tests/               pytest (D19): test_game.py for the rotation
  routes/              one module per group of endpoints
    health.py          GET /health
    smoke.py           GET /smoke, reads the test row
    me.py              GET /me
    rooms.py           create, read, join and start rooms; codes and seats
    play.py            the game in play: each player's view, submit, advance
  requirements.txt     exact versions; Railway installs from it
  requirements-dev.txt pytest, for this machine only; Railway never reads it
  .python-version      3.12; Railway reads it
supabase/migrations/   numbered SQL files, run in order in SketchRelay (D16)
docs/ENGINEERING.md    this file
```

**The rule:** `frontend/` and `backend/` never import from each other. Each
has its own dependencies, config and `.env`, and they meet only over HTTP. In
`frontend/`, a route folder holds pages; anything a second route could use goes
in `components/`.

### The game

With *n* players there are *n* chains and *n* steps. Step 0 is a written
prompt. After that, odd steps are drawings and even steps are descriptions.

**The rotation:** at step *r*, player *i* works on chain *(i + r) mod n*. Over
*n* steps every player touches every chain exactly once, and chain *c* starts
with player *c*'s own prompt.

```mermaid
stateDiagram-v2
  [*] --> lobby
  lobby --> playing: host starts (n ≥ 3)
  playing --> playing: everyone submitted, or time's up (step + 1)
  playing --> reveal: last step ends
  reveal --> finished: host shows the last chain
  finished --> [*]
```

**Advancing:** the API moves from step *r* to *r + 1* only while the room is
still on step *r* and either every entry for step *r* exists or time is up.
Two requests at the same moment must advance the game once. How the timer
runs is D3, settled at step 3.

### Data

**Built** (step 2, `supabase/migrations/0001_rooms_and_players.sql`), with
row-level security on and no policies, so only the API's secret key reads or
writes them:

| Table | Columns |
|---|---|
| `rooms` | id, code (unique, 4 letters without I or O), host_user_id, created_at |
| `players` | id, room_id, user_id (anonymous sign-in), name (1–20 characters), seat (from 0), created_at; unique on (room_id, user_id) and on (room_id, seat) |

The host is a user id, not a player id: the room and the host's seat are made
in one request, and a room that pointed at a player while that player pointed
at the room would need both rows at once.

**Built** at step 3 (`supabase/migrations/0002_game.sql`), with D18's two
read policies; `entries` keeps no policy:

| Table | Columns |
|---|---|
| `rooms`, more | status (`lobby`, `playing`, `reveal`, `finished`), step, step_ends_at, player_count (D17). The reveal reuses step and step_ends_at (D22) |
| `entries` | id, room_id, chain, step, author_player_id, text (null when time ran out), created_at; unique on (room_id, chain, step). image_path (`0003_drawings.sql`, step 4) for a drawing, which has no text. Whether a step is text or a drawing follows from its number |

Drawings are PNGs in the private Storage bucket `drawings` (`0003_drawings.sql`),
at `room id/chain/step.png`; PNG only, 2 MB at most. It has no policies, so a
browser reaches a drawing only through a link the API signs.

### API

FastAPI endpoints, planned; each arrives with the step that needs it.

| Endpoint | Does | Step |
|---|---|---|
| `GET /health` | Answers, so the web app can show the API is up | 0 |
| `GET /me` | The user id behind the token; 401 without one | 2 |
| `POST /rooms` | Create a room with the host's name; the host takes seat 0. Returns the code and the host's seat | 2 |
| `GET /rooms/{code}` | The room, and the asking player's seat if they have one; 404 for an unknown code | 2 |
| `POST /rooms/{code}/join` | Join with a name, take the next seat. Joining again returns the seat already held | 2 |
| `POST /rooms/{code}/start` | Host only, 3 players or more | 3 |
| `GET /rooms/{code}/game` | The game as the asking player sees it: step, deadline and the API's clock, what they received, whether they've sent and how many have; every chain once it's over | 3 |
| `POST /rooms/{code}/entries` | Submit this step's text, with the step it answers; or, for a drawing, say it's uploaded | 3, 4 |
| `POST /rooms/{code}/drawing-upload` | A signed upload for this player's drawing, for the one path the API picks (D5) | 4 |
| `POST /rooms/{code}/advance` | Move on if everyone submitted or time's up; the browser sends the step whose time ran out | 3 |
| `POST /rooms/{code}/reveal` | Host shows the next entry; anyone can once the host is quiet for 20 s (D22) | 5 |

---

## Plan

✅ done · 🟡 built, one check left · ⬜ not started

**Progress: 6 of 14 steps done, 3 waiting on a check, 5 to go.** The whole
room game is live since 3 Dec (`d589b74`). Step 1 waits on my real pen and
phone (1i), step 3 on three real browsers (3h); step 6, the play-test, can
check both. Steps 7–13 are drop-in play (D23–D34), added 7 Dec; step 7 is live
with `2febdac`, and step 8 with `746cd44` since 8 Dec; step 10 passed locally
on 8 Dec and waits on a push.

| # | Step | Done when | Status |
|---|---|---|---|
| ✅ 0 | Skeleton: web and API both live, reading from Supabase | The live page shows a row from Supabase, fetched through the API on Railway | **Done 10 Nov** |
| 🟡 1 | **The canvas**, local only: pen with pressure, a small palette, three sizes, undo, clear, export PNG | I can draw with mouse, touch and pen, and pressure changes the line | **Built 10 Nov**; waits on my real pen and phone check |
| ✅ 2 | **Rooms**: create one (code and link), join with a name, the lobby updates live | Two browsers see each other join and leave | **Done 10 Nov**, live with `1ca6042` |
| 🟡 3 | **The game, text only**: every step is text, with the rotation, timers and advance | Three browsers play a full text-only game; the rotation has unit tests | **Built 2 Dec**, live 3 Dec; waits on three real browsers (3h) |
| ✅ 4 | **Drawing steps**: the canvas in the draw steps, PNG to Storage, the next player sees it | A full game alternates write, draw, describe | **Done 3 Dec**, live with `d589b74` |
| ✅ 5 | **The reveal**: each chain step by step, the host moves it on | Every chain shows in order | **Done 3 Dec**, live with `d589b74` |
| ⬜ 6 | **Play-test** on the live URL with friends; fix what breaks | The exit at the top | Not started |
| ✅ 7 | **Chains and profiles**: the new tables (D25) and a name asked once | The tables exist and a browser reads none of them; my name survives a reload | **Done 7 Dec**, live with `2febdac` |
| ✅ 8 | **Drop-in play**: the hand-out, holds, skip, starting a chain, words and drawings in turn, panel after panel (D5, D26, D27, D32) | Two browsers and scripted players finish chains of 9, words and drawings in turn; the hand-out has unit tests | **Done 8 Dec**, live with `746cd44` |
| ⬜ 9 | **Pen and time-outs in chains**: time running out sends what's there (D21), and my real pen (D11) | A drawing I never sent still lands, and my Wacom's pressure shows in the next player's picture | Not started |
| 🟡 10 | **Finished chains**: each chain's page, the gallery, My chains (D28, D29) | A signed-out phone opens a finished chain's link; nobody reads an open one | **Built 8 Dec**, passed locally; waits on a push |
| ⬜ 11 | **Email**: Resend, linking my email, an email when a chain finishes (D30, D33, D34) | A chain I added to finishes and one email arrives, with a link that opens it | Not started |
| ⬜ 12 | **Play-test drop-in** on the live URL with friends over a few days; fix what breaks | 8–10 friends finish chains without me explaining anything | Not started |
| ⬜ 13 | **Before strangers**: Report and hide, a CAPTCHA (D31) | A reported chain leaves the gallery; signing in without the CAPTCHA fails | Not started |

### Step 0, in pieces

| | Piece | Check |
|---|---|---|
| ✅ 0a | Next.js app, a plain home page | `npm run dev` shows it at localhost. **Passed 9 Nov:** the page renders, no console errors, `tsc` and ESLint clean |
| ✅ 0b | GitHub repo, `frontend/` imported into Vercel | The same page at the live URL, redeployed on push. **Live 10 Nov** at https://www.playsketchrelay.com: `/` and `/draw` served by Vercel over HTTPS, the canvas 800 × 600, no console errors. **Passed 10 Nov:** the push of `87991f1` redeployed it; the live home page has the new API status line |
| ✅ 0c | `backend/`: FastAPI with `GET /health`, deployed on Railway | The live page shows the API is up. **Passed 10 Nov**, in four pieces below |
| ✅ 0d | Supabase project, one test row; the API reads it | The live page shows the row. **Passed 10 Nov** with `ca79280`: the live home page reads "API: up" and "Database: Hello from Supabase" |

0c, smaller:

| | Piece | I should see |
|---|---|---|
| ✅ 0c1 | `backend/main.py` with `GET /health`, run locally by uvicorn | `http://localhost:8000/health` shows `{"status":"ok"}`, and `/docs` lists the endpoint. **Passed 10 Nov:** `/health` as expected, `/` a 404 `{"detail":"Not Found"}`, `/docs` lists `GET /health`; CORS headers only for listed origins |
| ✅ 0c2 | The same on Railway, Root Directory `backend` | `/health` on the Railway URL shows the same. **Passed 10 Nov** at https://play-sketch-relay.up.railway.app: Python 3.12.16, `/health` and the title as local, CORS headers only for listed origins, http redirects to https |
| ✅ 0c3 | `api.playsketchrelay.com` points at Railway | `https://api.playsketchrelay.com/health` answers. **Passed 10 Nov:** a CNAME `api` and Railway's `_railway-verify` TXT in Vercel DNS; the browser gets `{"status":"ok"}` over HTTPS. A domain bought on Vercel has a wildcard `*` record to Vercel, so a resolver that looked up `api` before the CNAME existed keeps Vercel's answer for a while |
| ✅ 0c4 | The home page asks the API; CORS lets the front end's origins in | The live home page says the API is up. **Passed 10 Nov:** `NEXT_PUBLIC_API_URL` set on Vercel, then `8bb6db9` built with it; the live home page fetches `https://api.playsketchrelay.com/health` and shows "API: up", no console errors |

0d, smaller:

| | Piece | I should see |
|---|---|---|
| ✅ 0d1 | SketchRelay's URL and secret key in `backend/.env` and Railway's Variables | `git status` never lists the key. The URL's subdomain is SketchRelay's project ref; I have two Supabase organisations, and keys from the other one point at a different database |
| ✅ 0d2 | Table `smoke_test` with one row, row-level security on | The row in the Table Editor. With no policies, the browser's publishable key can't read it; the secret key can |
| ✅ 0d3 | `GET /smoke` reads the row with the secret key | `localhost:8000/smoke` and `api.playsketchrelay.com/smoke` return its message. **Passed 10 Nov**, local and live: `{"message":"Hello from Supabase"}`, after `.env` was moved from another organisation's project to SketchRelay. uvicorn reads `.env` only when a worker starts, so a key change needs a restart |
| ✅ 0d4 | The home page shows it | The live home page shows "Database: Hello from Supabase". **Passed 10 Nov**, local and live; `api.playsketchrelay.com/smoke` returns the row |

### Step 1, in pieces

The canvas is `frontend/components/canvas.tsx`; `frontend/app/draw/page.tsx`
shows it on its own at `/draw`. Each piece is a few lines; run it before the
next.

| | Piece | I should see |
|---|---|---|
| ✅ 1a | A page with an 800 × 600 white canvas | A white box with a border at `/draw`; the home page unchanged. **Passed 9 Nov:** 800 × 600 pixels shown at 800 × 600, white, 1 px border; home unchanged |
| ✅ 1b | A dot where I press | A dot under the pointer on every click or tap. **Passed 10 Nov:** a click aimed at (200, 150) drew an 8 px dot centred at (201, 150); a tap on a phone-width canvas (342 px shown) landed at (400, 299) for (400, 300) |
| ✅ 1c | Lines while I drag | Continuous lines; a fast flick stays connected. **Passed 10 Nov:** a drag drew one line with no gaps; the canvas has `touch-action: none` so a finger draws instead of scrolling |
| ✅ 1d | Pressure sets the width | A pen thickens as I press harder; a mouse stays even. **Passed 10 Nov** with simulated pen events: pressure 0.2 → 3 px, 1.0 → 16 px; mouse and touch at 0.5 → 8 px. A press reported as pressure 0 draws at 0.5 |
| ✅ 1e | Six colours, three sizes | The next stroke uses what I picked. **Passed 10 Nov:** red large → 18 px dot of `#e53935`, blue small → 3 px of `#1e88e5` |
| ✅ 1f | Clear | A blank canvas. **Passed 10 Nov:** no ink pixels left |
| ✅ 1g | Undo | The last stroke disappears, one per press. **Passed 10 Nov:** two presses removed the last two strokes in order; the rest repainted pixel for pixel |
| ✅ 1h | Export PNG | A downloaded file that matches the canvas. **Passed 10 Nov:** `sketch-relay.png`, 800 × 600, 0 pixels different from the canvas, none transparent |
| ⬜ 1i | My real pen and a real phone, on the live `/draw` | Pressing harder with the pen draws a thicker line; a finger draws and the page doesn't scroll |

1b–1h were written by Claude on 10 Nov, at my request to finish step 1
quickly; I review them. The strokes live in `frontend/lib/drawing.ts`
(plain functions, no React) and the component in `canvas.tsx`. Still mine
to check: a real pen and a real phone.

### Step 2, in pieces

Rooms rest on D2, D4 and D13–D16. Claude wrote 2a–2f on 10 Nov, when I said
to run all of step 2, and switched on anonymous sign-ins and ran the SQL in my
Chrome; I review the diff. The two `NEXT_PUBLIC_SUPABASE_*` variables went on
Vercel (Production, type Config) on 10 Nov. **Passed live 10 Nov** with
`1ca6042` (Railway answered with the new routes 40 s after the push): one
browser created room `YXVL` on www.playsketchrelay.com, a second opened the
invite link and joined, each listed the other, and closing the second tab
took it off the first's list at once.

**Trap on Vercel, cleaned up 10 Nov:** Vercel's Supabase integration had
connected **supabase-usecase**, the other organisation's project, to
sketch-relay, adding 16 `SKETCH_RELAY_*` variables (its secret key and
database password among them) that no code read. The connection is removed
and the variables went with it; the store itself still exists. The project's
variables are now only `NEXT_PUBLIC_API_URL` and the two
`NEXT_PUBLIC_SUPABASE_*`. SketchRelay is not connected through the
integration; its two public values are set by hand.

| | Piece | I should see |
|---|---|---|
| ✅ 2a | Anonymous sign-in in the browser: `@supabase/supabase-js`, the publishable key in `frontend/.env.local` and Vercel, anonymous sign-ins switched on in SketchRelay | The home page shows a short user id that survives a reload. **Passed 10 Nov:** "You: f68b3e62" before and after a reload, the session in localStorage, and one anonymous user in SketchRelay, not two (React runs effects twice in development; the sign-in is shared) |
| ✅ 2b | The API checks the token (D14): `GET /me` | With the browser's token it returns the same user id; with none, 401. **Passed 10 Nov** from the browser: the token → `f68b3e62-…`; no token → 401 "Sign in first"; a made-up token → 401 "Invalid or expired token". CORS lets the `Authorization` header through |
| ✅ 2c | Tables `rooms` and `players` (D16), row-level security on | Both in SketchRelay; the publishable key can't read them. **Passed 10 Nov:** `0001_rooms_and_players.sql` run in the SQL Editor; with rows in both tables, the secret key reads them and the publishable key gets `[]` |
| ✅ 2d | `POST /rooms` and a Create room form: a name, then the button | I land on `/room/ABCD` with a new code, seated first, and the rows exist. **Passed 10 Nov:** room `LTQH`, "Ibukun, seat 1"; the rows hold seat 0 and the host's user id |
| ✅ 2e | Join with a name: `POST /rooms/{code}/join`; a code typed on the home page goes to that lobby | A second browser opens the link, types a name and takes the next seat. **Passed 10 Nov:** Chrome as a second player, "Ada, seat 2", kept after a reload; `/room/ZZZZ` says "No room with that code". Five players joining at the same moment got five different seats with no gaps: a clash on a seat fails the insert, and the API tries the next |
| ✅ 2f | The lobby lists who's here (D15) | Two browsers see each other join, and a closed tab drops off the list. **Passed 10 Nov:** a new room `YTJA`, Ada typed the code on Chrome's home page and joined; the host's list showed her as she joined. Going Back and closing her tab both removed her from the host's list within a second; going Forward brought her back in her seat, with no name form |

### Step 3, in pieces

Every step is text for now; step 4 swaps the odd steps for drawings. Rests on
D3 and D17–D19, agreed 11 Nov. The rotation and the transitions
are mine to write (the working agreement); Claude writes the plumbing around
them, and I review every diff. Claude wrote 3a, the rotation, on 29 Nov at my
request, to save time. On 2 Dec I told Claude to finish the job, so Claude
wrote 3c–3h as well, the transitions included; I review the diff. The local
checks used two browsers (`localhost` and `127.0.0.1` keep separate sign-ins)
and a third player scripted against the API.

| | Piece | Who writes | I should see |
|---|---|---|---|
| ✅ 3a | **The rotation**: `chain_for(seat, step, n)` in `backend/game.py`, plain Python with no database, and its tests in `backend/tests/test_game.py` (D19) | Claude, at my request (29 Nov) | `python -m pytest` passes. The tests check the rotation's promises for several *n*: at every step each chain has exactly one player, over *n* steps each player works on every chain once, and chain *c* starts with player *c*. **Passed 29 Nov:** 23 tests, the promises for *n* = 3 to 8. The promises also hold for (seat − step) mod *n*, so a table written by hand for *n* = 3 pins the direction. A seat or step outside the game raises `ValueError` rather than wrapping round. Three wrong rotations each fail at least one test |
| ✅ 3b | Migration `0002`: the new `rooms` columns, the `entries` table, D18's two policies, `rooms` in the Realtime publication | Claude | Run in SketchRelay's SQL Editor; the new columns and table appear, and a seated player's browser can read its room and nothing else. **Passed 13 Nov:** the 3 rooms read `lobby` with step, deadline and *n* empty; `entries` exists, empty. With the publishable key, a new player's token read 1 room of 4 (its own) and its own seat; an unseated player's token, and no token, read nothing; nobody's token reads `entries`. The live API still creates rooms |
| ✅ 3c | **Start**: `POST /rooms/{code}/start`, host only, 3 players or more. Lobby → playing at step 0, with `player_count` and the first deadline; joining afterwards gets 409 | Claude, at my request (route 29 Nov, transition 2 Dec) | The host's Start moves the room to playing once, even when pressed twice; a non-host gets 403, two players get 400. **Passed 2 Dec**, locally: two Start presses at the same moment got one 204 and one 409; a non-host got 403; with two seated, the lobby showed "The game needs 3 players or more"; a fourth player joining after the start got 409, and a seated player joining again kept their seat |
| ✅ 3d | The lobby shows Start to the host, and every browser switches to the game when the room's row changes (D18) | Claude | Three browsers leave the lobby together the moment the host presses Start. **Passed 2 Dec**, locally: the guest sees "Waiting for the host to start"; when the host pressed Start, the guest's tab in front switched to the game within a second. A background tab switched seconds later (the browser throttles it) |
| ✅ 3e | **Submit**: `POST /rooms/{code}/entries` stores this step's text on the chain whose turn it is for me | Claude, at my request (2 Dec) | My text lands on the right chain; a second submit, or one for a past step, is refused. **Passed 2 Dec**: every text landed on the chain `chain_for` gives; a second submit and one for a past step both got 409. The browser sends the step it is answering, so a late answer can't land on the next step |
| ✅ 3f | The game view: what I received (or "Write a prompt" at step 0), a text box, a countdown, and how many have submitted | Claude | Each browser shows the text the rotation says it should; the count goes up as others submit. **Passed 2 Dec**: each browser showed the text the rotation gives it, with the same countdown on both; a guest's count went from 0 to 2 of 3 as the others sent (D20). An empty entry reads "Nothing: the last player ran out of time" |
| ✅ 3g | **Advance**: `POST /rooms/{code}/advance`, and the same check after the last submit. Everyone submitted, or time is up: missing entries stored empty, then step + 1, or reveal after the last step | Claude, at my request (2 Dec) | The step moves on once when all submit; it moves on at zero with an empty entry when one player waits; two advances at the same moment move it once. **Passed 2 Dec**: the last submit moved both browsers on at once; with one player silent, the step moved at zero and that entry was stored empty; three advances at the same moment got one 204 and two 409s and moved one step |
| 🟡 3h | Three browsers play a full game; a plain end screen lists each chain in order, until step 5's reveal | Claude: the end screen. Then the check, together | The step's exit: *n* chains of *n* entries, each chain starting with its own player's prompt. **Passed locally 2 Dec**: both browsers showed 3 chains of 3, each starting with its own player's prompt, the authors in rotation order. **Left:** three real browsers on the live URL |

### Steps 4 and 5, in pieces

Claude wrote both on 2–3 Dec, when I said to finish the job; I review the diff.
The checks used two browsers and a third player run by a script, plus a full
4-player game played by a script. **Passed live 3 Dec** with `d589b74`: the same
4-player game against the live API, and one browser on www.playsketchrelay.com
with two scripted players, from the first prompt to the last chain.

| | Piece | I should see |
|---|---|---|
| ✅ 4a | Migration `0003`: `entries.image_path` and the private `drawings` bucket | Both in SketchRelay. **Passed 3 Dec:** run in the SQL Editor; a player can't read the bucket directly |
| ✅ 4b | Draw steps: the canvas, 90 s, and the PNG straight to Storage (D5) | The next player sees my drawing. **Passed 3 Dec:** every drawing reached the right player byte for byte; an upload token refuses any other path; an entry with nothing uploaded gets 400 |
| ✅ 4c | Pen pressure reaches the next player (D11) | Pressing harder is thicker in the picture they get. **Passed 3 Dec** with simulated pen events: a stroke of rising pressure arrived 2 px wide at one end and 15 px at the other |
| ✅ 4d | Time running out sends what's there (D21) | A drawing I never sent still shows up. **Passed 3 Dec:** left unsent for the full 90 s, it was in the reveal |
| ✅ 5a | The reveal, one entry at a time on every screen (D22) | Both browsers show the same entry. **Passed 3 Dec:** nothing is sent before it's shown; a guest gets 403; a double press shows one entry, not two; after 20 s of a quiet host a guest can move it on |
| ✅ 5b | Every chain to scroll through afterwards, and a link to a new room | **Passed 3 Dec:** the same chains in both browsers, in order; no sideways scroll at phone width |

What step 3 taught:

- **`localhost` and `127.0.0.1` keep separate storage,** so they sign in as
  two players on one machine. The dev server blocks scripts on `127.0.0.1`
  unless `allowedDevOrigins` lists it, which `next.config.ts` now does; it
  applies to the dev server only. The API's CORS list already allowed it.
- **A background tab hears Realtime late,** seconds after a tab in front,
  and can sit on a streamed page's fallback until it's shown.
- **Supabase's Python client drops requests after a quiet minute.** By default
  every request shares one HTTP/2 connection. When Supabase had closed it, the
  next requests failed together with "Server disconnected": 7 of 16 after 95 s
  of quiet, just when a drawing step ends. `db.py` now uses HTTP/1.1, and three
  more 95 s gaps lost none. The API had been answering 401, as if the token
  were bad; a failed check is now a 503.
- **A failed refresh must not replace the screen.** It took the canvas, and the
  drawing on it, with it. The last good view now stays.
- **`.claude/launch.json` runs both servers** for local checks: the API with
  `--env-file backend/.env`, since it starts from the repo root.

What step 2 taught:

- **`cacheComponents` is on, so `await params` must sit inside a
  `<Suspense>`.** The page renders its shell at once and the part that reads
  the code streams in. Without it, Next stops the route with "runtime data
  during prerendering".
- **The dev server only serves `localhost`.** A tab on `127.0.0.1:3001` loads
  but never runs its scripts (Next blocks other origins from its dev
  resources). A second player on this machine needs another browser or
  profile; a phone on the home network would need `allowedDevOrigins`.
- **Next keeps the page you left in the DOM, hidden.** A text read of the
  page can return the old page's words; read the visible `<main>`.
- **A hidden or background tab can hold a streamed page on its fallback**
  until it's shown again: the same URL took 0.8 s in a visible browser.

### Steps 7 to 13, in pieces

Drafted by Claude on 7 Dec from D23–D34. Step 8 has words and drawings from
the start, unlike step 3: migration 0004 only allows drawings at odd
positions, and the canvas and signed uploads already exist from the room game
(decided 7 Dec). The hand-out, the hold and adding a panel take the place of
the rotation and the step transitions, so they're mine to write (D26); Claude
writes the plumbing around them, and I review every diff. The room game stays
as built (D23).

| | Piece | Who writes | I should see |
|---|---|---|---|
| ✅ 7a | Migration `0004`: `chains` (id, length 9, open or finished, started, `held_by`, `held_until`), `panels` (chain, position, author, text or `image_path`, one per position) and `profiles` (user, name); row-level security on, no policies (D25, D28) | Claude | Run in SketchRelay's SQL Editor; with the publishable key, a browser reads nothing from any of the three. **Passed 7 Dec:** run in SketchRelay's SQL Editor; a signed-in browser read 0 rows from each table; with the secret key, 12 of 12 checks passed: a chain starts open at 9, text at an odd position or a drawing at an even one is refused, as are a second panel at one position, a panel with nothing, a chain of 8, finished with no finish time, a hold with no deadline and a 21-letter name |
| ✅ 7b | My name: `GET` and `POST /me/profile`, 1–20 characters, asked once on the home page | Claude | A new browser is asked once; after a reload the name is still there. **Passed locally 7 Dec:** a new browser showed "Save name"; after saving, "Playing as …" survived a reload, and Change opened the form with the name in it. The API refused 21 letters and only spaces (422) and no token (401), trimmed spaces, and kept one row per player. **Passed live 7 Dec** with `2febdac`: on www.playsketchrelay.com a new browser saved a name, and it survived a reload, with no console errors |
| ✅ 8a | **The hand-out**: a plain function in `backend/chains.py` that picks my chain from the open ones: nobody holds it (or the hold ran out), its last panel isn't mine, most panels first, ties at random; with none, "start one". Its tests in `backend/tests/test_chains.py` (D26, D27) | Claude, at my request (7 Dec) | `python -m pytest` passes. The tests check: never a chain whose last panel is mine, never one someone else holds, the fullest first, and an empty pool says start one. **Passed 7 Dec:** `pick_chain` and `is_held`, 21 tests, 56 in all. A hold counts until D21's grace has passed too, or a holder's last-second panel would find the chain handed on. Breaking the function four ways (fewest first, my own last panel allowed, no grace, holds ignored) failed 1 to 4 tests each time |
| ✅ 8b | **Play and hold**: `POST /play` gives back the chain I hold, or holds the hand-out's pick with one conditional update: 1 minute to write, 3 to draw. The answer is the last panel only, words or a drawing | Claude, at my request (7 Dec) | Two players pressing Play at the same moment never hold one chain; pressing Play again gives me back my hold. **Passed locally 7 Dec**, in `backend/routes/drop_in.py`, with three scripted players (39 checks): two at the same moment, one held it and the other got "start one"; Play again gave back the same hold; the hold ran 60 s for words and 180 s for a drawing (`hold_until` in `chains.py`); a player saw only the panel before theirs. A hold stays taken through D21's grace, like the hand-out. Play takes a `skip` list, or a skipped chain, being the fullest, would come straight back. Two Plays at once from one player (a double click, or React's double effect in development) each keep the lowest id and let the others go: 10 of 10 rounds of three at once ended with one hold. **Passed live 8 Dec** with `746cd44`: the same 39 checks, all passed against the live API |
| ✅ 8c | **Start a chain**: `POST /chains` with my prompt as panel 0 | Claude | A new chain opens with one panel, held by nobody; without a name, 409. **Passed locally 7 Dec**, in `backend/routes/drop_in.py`: the chain opened at 9, held by nobody, with my trimmed prompt as panel 0; no name got 409, an empty, all-space or 201-letter prompt 422, and no token 401. If panel 0 fails, the empty chain is deleted, so the hand-out never meets a chain with no panels. **Passed live 8 Dec** with `746cd44`: the same 39 checks, all passed against the live API |
| ✅ 8d | Drawing uploads: `POST /chains/{id}/drawing-upload` signs one path, `chains/{chain}/{position}.png`, only while I hold the chain at a drawing position; the PNG goes straight to Storage (D5) | Claude | The upload token refuses any other path; without a hold, or at a words position, 409. **Passed locally 7 Dec:** the path was `chains/{chain}/1.png` and its token refused `7.png`; without the hold 409, the wrong position 409, a words position 400. **Passed live 8 Dec** with `746cd44`: the same 39 checks, all passed against the live API |
| ✅ 8e | **Add a panel**: `POST /chains/{id}/panels` stores my words, or checks my drawing arrived, at the next position while I hold the chain (plus D21's grace), lets go of it, and finishes the chain at its length | Claude, at my request (7 Dec) | Without a hold, or after it and the grace, 409; a second send for the same position, 409; a drawing never uploaded, 400; the 9th panel finishes the chain. **Passed locally 7 Dec:** words sent 2 s after the deadline landed; a drawing sent after the hold passed to someone else got 409; a second send 409; no drawing 400, no words 400; the 9th panel finished the chain (9 panels, words at even positions, drawings at odd, no author twice in a row), and a 10th got 409. **Passed live 8 Dec** with `746cd44`: the same 39 checks, all passed against the live API |
| ✅ 8f | **Skip and running out**: `POST /chains/{id}/skip` lets go; a hold past its time and grace is free to the next Play (D3) | Claude | After I skip, the other browser's Play can get the chain; after the time and the grace, so can anyone. **Passed locally 7 Dec:** skip 204, again 409; Play with the chain skipped said start one; 6 s past the deadline another player held it, and 2 s past nobody could. **Passed live 8 Dec** with `746cd44`: the same 39 checks, all passed against the live API |
| ✅ 8g | The play page: Play, the last panel only, a text box or the canvas, a countdown, and the next turn straight after sending (D32) | Claude | I play panel after panel, words and drawings, without going back to the home page. **Passed locally 7 Dec**, at `/play` (`components/drop-in.tsx`), linked from the home page: no name asked for one; nothing open offered to start a chain, then Look again; a turn showed only the panel before mine, with 1:00 or 3:00 counting down; after Send the next turn came straight up; Skip let go and didn't hand it back. When time ran out, typed words were sent (D21); with nothing typed it said time's up and waited for Next turn, so a tab left open stops taking holds. **Passed live 8 Dec** with `746cd44`: a new browser's `/play` reached the live API and asked for a name; the turns themselves were played live by script, not by hand |
| ✅ 8h | Two browsers and two scripted players fill chains to 9 | Claude: the script. Then the check, together | The step's exit: every finished chain has 9 panels, words at even positions and drawings at odd ones, and no author twice in a row. **Passed locally 7 Dec:** `localhost` and `127.0.0.1` as two players, with scripted ones between, filled a chain to 9; the last send said "Sent, and that finished the chain", and it was stored finished, 9 panels in turn, no author twice in a row. **Passed live 8 Dec** with `746cd44`: three scripted players filled a chain to 9 against the live API, stored the same way |
| 🟡 9a | Time running out sends what's there (D21) | Claude | A drawing left unsent for 3 minutes still lands. **Built 7 Dec** with 8g; typed words left unsent landed. **Left:** the same for a drawing |
| ⬜ 9b | My real pen in a chain (D11, and 1i) | Together | Pressing harder with my Wacom is thicker in the picture the next player gets |
| ⬜ 10a | `GET /chains/{id}`: a finished chain, every panel with its author's name and signed drawing links, no sign-in needed; an open chain is 404 | Claude | A signed-out browser gets a finished chain; an open chain's id gets 404. **Passed locally 8 Dec**, in `backend/routes/gallery.py`, with four scripted players (30 checks, step 10 in all): signed out, a finished chain gave all 9 panels in order, words at even positions and drawing links at odd, each with its author's name and no user ids, and a drawing link opened. An open chain was 404 signed out and to its own author, the same as one that doesn't exist; an id that isn't one 422. A new name shows on past panels; a deleted author's panels show none |
| 🟡 10b | The `/chain/ID` page | Claude | The link opens signed out on a phone, with no sideways scroll. **Passed locally 8 Dec:** the page is read on the server with no sign-in (`lib/public-api.ts`), so a fetch with no browser storage got the whole chain; at 375 px wide, nothing scrolled sideways and the drawings fit. After my panel finished a chain, `/play` said so with a See it link to this page. A missing chain or a bad id shows the 404 page, but with status 200 and `noindex`: the page has started streaming when the API answers (Next's documented behaviour) |
| 🟡 10c | The gallery: `GET /chains` and `/gallery`, finished chains, newest first | Claude | A chain shows at the top the moment it finishes. **Passed locally 8 Dec:** two finished chains came newest first, with no open one; each card shows the first prompt, the first drawing and the last line, and links to the chain's page. 20 to a page, with Older chains for the next (`before`); with a page of 1, the next page held the rest, and a `before` that isn't a time got 422. At 375 px, nothing scrolled sideways |
| 🟡 10d | My chains: `GET /me/chains` and its page. An open chain shows how many panels it has; a finished one links to its page (D29) | Claude | Every chain I added to is there, and nothing of an open chain but its count. **Passed locally 8 Dec:** the chain I added to last came first; an open chain showed "1 of 9 panels", then "8 of 9", and none of its words were anywhere in the answer; a finished one showed its prompt and linked to its page; a player who added nothing got none, and signed out got 401. Linked from the home page and `/play` |
| ⬜ 11a | Resend: an account, `playsketchrelay.com` verified with its DNS records on Vercel, the key on Railway only (D34) | Me: the account and records. Claude: the list of records | Resend shows the domain verified; a test email from the API lands in my inbox, not spam |
| ⬜ 11b | Supabase sends its sign-in emails through Resend's SMTP, and manual linking is on (D30) | Me | Supabase's emails arrive from my domain |
| ⬜ 11c | **Link my email** to my anonymous user: an email box, then Supabase's confirmation link (D30) | Claude | After confirming I'm the same player: My chains is unchanged |
| ⬜ 11d | Migration `0005`: `profiles.notify` and `chains.notified_at`; the tick box, off until ticked, and only once my email is confirmed (D33) | Claude | The box can't be ticked without a confirmed email |
| ⬜ 11e | **The email**: when the last panel lands, one conditional update on `notified_at`, then an email to each author who ticked the box, after the API has answered, with a one-click unsubscribe link | Claude | A chain I added to finishes from another browser: one email arrives, its link opens the chain, and unsubscribe unticks the box |
| ⬜ 12a | Friends play on the live URL for a few days | Together | 8–10 friends finish chains without me explaining anything; what broke is fixed |
| ⬜ 13a | Migration `0006`: `chains.hidden`; a Report button on a finished chain. A reported chain leaves the gallery and its page until I unhide it in the Table Editor (D31) | Claude | After a report the chain is gone from the gallery, and its link is 404 |
| ⬜ 13b | A CAPTCHA on anonymous sign-ins (see Open) | Me: the CAPTCHA account. Claude: the wiring | Signing in without solving it fails |

---

## Not in the MVP

Accounts, a public gallery, moderation, chat, voting, replaying the strokes,
sound, custom brushes, AI prompts, GIF export, joining Iron Canvas.

## Stretch goals

After the MVP, and only if the 4 December list picks them.

- **WebGPU** for textured custom brushes, replaying strokes, or effects in
  the reveal. The MVP draws with the Canvas 2D API, which the browser already
  runs on the GPU. WebGPU comes in only where Canvas 2D is measured too slow,
  such as a brush that stamps thousands of dabs per stroke.

## Open

- Drop-in play (D23–D34, agreed 7 Dec) is steps 7–13 of the Plan, but "What
  it is" and "Done when" still describe the room game. Whether rooms stay as a
  friends mode.
- The name: Sketch Relay for now, with the domain to match (D9).
- Timer lengths: 30 s to write or describe, 90 s to draw (`game.py`). Untried
  with real players.
- With an even number of players the last step is a drawing nobody describes.
- Who plays when the host starts, and joining once the game has started:
  proposed as D17.
- A cap on players per room, and two players with the same name.
- A join that lands in the same instant as Start can take seat *n* after *n*
  is frozen. That seat has no turns: its submit gets 403 and its game view
  says the game started before it joined. Rare enough for the MVP.
- Supabase recommends a CAPTCHA on anonymous sign-ins, against scripts making
  users in bulk. Not for the MVP; worth it before the link goes public.
- A private Realtime channel, so only seated players can appear in the lobby
  (D15's cost).
- Old rooms, drawings and anonymous users pile up; a clean-up job, after the MVP.
- Supabase Pro ($25 a month) only if the free plan's limits bite, such as an
  idle project being paused before a demo. Its custom domain ($10 a month
  more) isn't worth it: players never see the Supabase URL, and with
  anonymous sign-in there's no "continue to … supabase.co" screen.
