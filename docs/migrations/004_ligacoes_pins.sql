CREATE TABLE IF NOT EXISTS publicacao_ligacoes (
    id bigserial PRIMARY KEY,
    publicacao_id bigint NOT NULL REFERENCES publicacoes (id) ON DELETE CASCADE,
    ligada_id bigint NOT NULL REFERENCES publicacoes (id) ON DELETE CASCADE,
    criada_por bigint NOT NULL REFERENCES utilizadores (id),
    criada_em timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_ligacoes_pins_diferentes CHECK (publicacao_id <> ligada_id),
    CONSTRAINT uq_ligacoes_pins UNIQUE (publicacao_id, ligada_id)
);

CREATE TABLE IF NOT EXISTS votos_ligacoes (
    ligacao_id bigint NOT NULL REFERENCES publicacao_ligacoes (id) ON DELETE CASCADE,
    utilizador_id bigint NOT NULL REFERENCES utilizadores (id) ON DELETE CASCADE,
    valor smallint NOT NULL CHECK (valor IN (-1, 1)),
    criado_em timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (ligacao_id, utilizador_id)
);

CREATE INDEX IF NOT EXISTS idx_ligacoes_publicacoes
    ON publicacao_ligacoes (publicacao_id, ligada_id);
