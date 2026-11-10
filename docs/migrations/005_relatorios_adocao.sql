CREATE TABLE IF NOT EXISTS relatorios_adocao (
    id bigserial PRIMARY KEY,
    publicacao_id bigint NOT NULL REFERENCES publicacoes (id) ON DELETE CASCADE,
    utilizador_id bigint NOT NULL REFERENCES utilizadores (id),
    tipo varchar(10) NOT NULL CHECK (tipo IN ('adotar', 'resgatar')),
    texto text NOT NULL CHECK (char_length(btrim(texto)) BETWEEN 10 AND 2000),
    foto_caminho text,
    criado_em timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS votos_relatorios_adocao (
    relatorio_id bigint NOT NULL REFERENCES relatorios_adocao (id) ON DELETE CASCADE,
    utilizador_id bigint NOT NULL REFERENCES utilizadores (id) ON DELETE CASCADE,
    valor smallint NOT NULL CHECK (valor IN (-1, 1)),
    criado_em timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (relatorio_id, utilizador_id)
);

ALTER TABLE relatorios_adocao
    ADD COLUMN IF NOT EXISTS tipo varchar(10);

UPDATE relatorios_adocao
SET tipo = 'adotar'
WHERE tipo IS NULL;

ALTER TABLE relatorios_adocao
    ALTER COLUMN tipo SET NOT NULL;

COMMENT ON COLUMN relatorios_adocao.tipo IS
    'Action already completed: adotar means adopted, resgatar means rescued.';
