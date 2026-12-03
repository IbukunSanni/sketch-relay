import os
from functools import lru_cache

import httpx
from supabase import Client, ClientOptions, create_client


# Made on first use, not at import, so the app and /health still start when
# the keys are missing; only the routes that need the database fail.
@lru_cache
def supabase() -> Client:
    # HTTP/1.1. The client's default is one HTTP/2 connection shared by every
    # request; when Supabase closed it after a quiet minute or so, the requests
    # that came next failed together ("Server disconnected").
    http = httpx.Client(timeout=30, follow_redirects=True)
    # The secret key skips row-level security. It stays on the server.
    return create_client(
        os.environ["SUPABASE_URL"],
        os.environ["SUPABASE_SECRET_KEY"],
        ClientOptions(httpx_client=http),
    )
