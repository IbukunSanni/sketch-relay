-- Project: SketchRelay (ref mlotvdwaxuwjldpdgjar). Run in its SQL Editor,
-- after 0002.
--
-- Drawing steps (step 4, D5): every drawing is a PNG in the private
-- "drawings" bucket, and its entry holds the path. Odd steps are drawings,
-- so a drawing's entry has an image_path and no text; when time ran out,
-- neither.

alter table public.entries
  add column image_path text;

-- Private, with no policies on storage.objects: only the API's secret key,
-- and the one-path signed URLs it hands out, reach these files. PNGs only,
-- 2 MB at most (an 800 × 600 drawing is tens of kilobytes).
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('drawings', 'drawings', false, 2097152, array['image/png'])
on conflict (id) do nothing;
