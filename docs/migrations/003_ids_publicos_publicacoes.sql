ALTER TABLE publicacoes
    ADD COLUMN IF NOT EXISTS public_id uuid;

UPDATE publicacoes
SET public_id = md5(random()::text || clock_timestamp()::text || id::text)::uuid
WHERE public_id IS NULL;

ALTER TABLE publicacoes
    ALTER COLUMN public_id SET DEFAULT md5(random()::text || clock_timestamp()::text)::uuid,
    ALTER COLUMN public_id SET NOT NULL;

CREATE UNIQUE INDEX IF NOT EXISTS uq_publicacoes_public_id
    ON publicacoes (public_id);
