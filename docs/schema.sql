-- Anicare database schema
-- Run this file in pgAdmin while connected to an empty PostgreSQL database.
-- Required PostgreSQL extensions: PostGIS and citext.

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS citext;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'porte_animal') THEN
        CREATE TYPE porte_animal AS ENUM ('pequeno', 'medio', 'grande');
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'sexo_animal') THEN
        CREATE TYPE sexo_animal AS ENUM ('macho', 'femea', 'desconhecido');
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'estado_animal') THEN
        CREATE TYPE estado_animal AS ENUM ('avistado', 'resgatado', 'adotado');
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS roles (
    id smallserial PRIMARY KEY,
    nome varchar(30) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS especies (
    id smallserial PRIMARY KEY,
    nome varchar(50) NOT NULL UNIQUE
);

CREATE TABLE IF NOT EXISTS utilizadores (
    id bigserial PRIMARY KEY,
    role_id smallint NOT NULL REFERENCES roles (id),
    username citext NOT NULL UNIQUE
        CHECK (char_length(username::text) BETWEEN 3 AND 30),
    email citext NOT NULL UNIQUE,
    password_hash text NOT NULL,
    ativo boolean NOT NULL DEFAULT true,
    ultimo_ip inet,
    ultimo_login_em timestamptz,
    criado_em timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_utilizadores_role ON utilizadores (role_id);

CREATE TABLE IF NOT EXISTS perfis (
    utilizador_id bigint PRIMARY KEY REFERENCES utilizadores (id) ON DELETE CASCADE,
    nome_exibicao varchar(100),
    bio text CHECK (char_length(bio) <= 500),
    avatar_caminho text,
    atualizado_em timestamptz
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_perfis_nome_exibicao_ci
    ON perfis (lower(btrim(nome_exibicao)));

CREATE TABLE IF NOT EXISTS animais (
    id bigserial PRIMARY KEY,
    especie_id smallint NOT NULL REFERENCES especies (id),
    nome varchar(100),
    cor varchar(50) NOT NULL,
    porte porte_animal NOT NULL,
    sexo sexo_animal NOT NULL DEFAULT 'desconhecido',
    idade_aproximada varchar(50),
    estado_saude text,
    estado estado_animal NOT NULL DEFAULT 'avistado',
    criado_em timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_animais_especie ON animais (especie_id);
CREATE INDEX IF NOT EXISTS idx_animais_estado ON animais (estado);

CREATE TABLE IF NOT EXISTS publicacoes (
    id bigserial PRIMARY KEY,
    utilizador_id bigint NOT NULL REFERENCES utilizadores (id),
    animal_id bigint NOT NULL REFERENCES animais (id),
    titulo varchar(150) NOT NULL,
    descricao text,
    localizacao geography(Point, 4326) NOT NULL,
    data_avistamento timestamptz NOT NULL,
    criado_em timestamptz NOT NULL DEFAULT now(),
    atualizado_em timestamptz,
    public_id uuid NOT NULL DEFAULT
        md5(random()::text || clock_timestamp()::text)::uuid
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_publicacoes_public_id
    ON publicacoes (public_id);
CREATE INDEX IF NOT EXISTS idx_publicacoes_animal_data
    ON publicacoes (animal_id, data_avistamento DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_publicacoes_localizacao
    ON publicacoes USING gist (localizacao);
CREATE INDEX IF NOT EXISTS idx_publicacoes_utilizador
    ON publicacoes (utilizador_id);

CREATE TABLE IF NOT EXISTS comentarios (
    id bigserial PRIMARY KEY,
    publicacao_id bigint NOT NULL REFERENCES publicacoes (id) ON DELETE CASCADE,
    utilizador_id bigint NOT NULL REFERENCES utilizadores (id),
    texto text NOT NULL CHECK (char_length(btrim(texto)) > 0),
    criado_em timestamptz NOT NULL DEFAULT now(),
    parent_id bigint REFERENCES comentarios (id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_comentarios_publicacao ON comentarios (publicacao_id);
CREATE INDEX IF NOT EXISTS idx_comentarios_utilizador ON comentarios (utilizador_id);
CREATE INDEX IF NOT EXISTS idx_comentarios_parent ON comentarios (parent_id);

CREATE TABLE IF NOT EXISTS fotografias (
    id bigserial PRIMARY KEY,
    publicacao_id bigint REFERENCES publicacoes (id) ON DELETE CASCADE,
    comentario_id bigint REFERENCES comentarios (id) ON DELETE CASCADE,
    caminho text NOT NULL,
    ordem smallint NOT NULL DEFAULT 1,
    criado_em timestamptz NOT NULL DEFAULT now(),
    CHECK (num_nonnulls(publicacao_id, comentario_id) = 1)
);

CREATE INDEX IF NOT EXISTS idx_fotografias_publicacao
    ON fotografias (publicacao_id) WHERE publicacao_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_fotografias_comentario
    ON fotografias (comentario_id) WHERE comentario_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS votos_publicacoes (
    utilizador_id bigint NOT NULL REFERENCES utilizadores (id),
    publicacao_id bigint NOT NULL REFERENCES publicacoes (id) ON DELETE CASCADE,
    valor smallint NOT NULL CHECK (valor IN (-1, 1)),
    criado_em timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (utilizador_id, publicacao_id)
);

CREATE INDEX IF NOT EXISTS idx_votos_publicacoes_publicacao
    ON votos_publicacoes (publicacao_id);

CREATE TABLE IF NOT EXISTS votos_comentarios (
    utilizador_id bigint NOT NULL REFERENCES utilizadores (id),
    comentario_id bigint NOT NULL REFERENCES comentarios (id) ON DELETE CASCADE,
    valor smallint NOT NULL CHECK (valor IN (-1, 1)),
    criado_em timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (utilizador_id, comentario_id)
);

CREATE INDEX IF NOT EXISTS idx_votos_comentarios_comentario
    ON votos_comentarios (comentario_id);

CREATE TABLE IF NOT EXISTS mensagens (
    id bigserial PRIMARY KEY,
    remetente_id bigint NOT NULL REFERENCES utilizadores (id),
    destinatario_id bigint NOT NULL REFERENCES utilizadores (id),
    texto text NOT NULL CHECK (char_length(btrim(texto)) > 0),
    criado_em timestamptz NOT NULL DEFAULT now(),
    lida_em timestamptz,
    CHECK (remetente_id <> destinatario_id)
);

CREATE INDEX IF NOT EXISTS idx_mensagens_destinatario
    ON mensagens (destinatario_id, lida_em);
CREATE INDEX IF NOT EXISTS idx_mensagens_remetente ON mensagens (remetente_id);

CREATE TABLE IF NOT EXISTS bloqueios (
    id bigserial PRIMARY KEY,
    utilizador_id bigint REFERENCES utilizadores (id),
    ip inet,
    ban_motivo text NOT NULL,
    criado_por bigint NOT NULL REFERENCES utilizadores (id),
    criado_em timestamptz NOT NULL DEFAULT now(),
    expira_em timestamptz,
    CHECK (utilizador_id IS NOT NULL OR ip IS NOT NULL),
    CHECK (expira_em IS NULL OR expira_em > criado_em)
);

CREATE INDEX IF NOT EXISTS idx_bloqueios_utilizador ON bloqueios (utilizador_id);
CREATE INDEX IF NOT EXISTS idx_bloqueios_ip ON bloqueios USING gist (ip inet_ops);

CREATE TABLE IF NOT EXISTS publicacao_ligacoes (
    id bigserial PRIMARY KEY,
    publicacao_id bigint NOT NULL REFERENCES publicacoes (id) ON DELETE CASCADE,
    ligada_id bigint NOT NULL REFERENCES publicacoes (id) ON DELETE CASCADE,
    criada_por bigint NOT NULL REFERENCES utilizadores (id),
    criada_em timestamptz NOT NULL DEFAULT now(),
    CHECK (publicacao_id <> ligada_id),
    UNIQUE (publicacao_id, ligada_id)
);

CREATE INDEX IF NOT EXISTS idx_ligacoes_publicacoes
    ON publicacao_ligacoes (publicacao_id, ligada_id);

CREATE TABLE IF NOT EXISTS votos_ligacoes (
    ligacao_id bigint NOT NULL REFERENCES publicacao_ligacoes (id) ON DELETE CASCADE,
    utilizador_id bigint NOT NULL REFERENCES utilizadores (id) ON DELETE CASCADE,
    valor smallint NOT NULL CHECK (valor IN (-1, 1)),
    criado_em timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (ligacao_id, utilizador_id)
);

CREATE TABLE IF NOT EXISTS relatorios_adocao (
    id bigserial PRIMARY KEY,
    publicacao_id bigint NOT NULL REFERENCES publicacoes (id) ON DELETE CASCADE,
    utilizador_id bigint NOT NULL REFERENCES utilizadores (id),
    tipo varchar(10) NOT NULL CHECK (tipo IN ('adotar', 'resgatar')),
    texto text NOT NULL CHECK (char_length(btrim(texto)) BETWEEN 10 AND 2000),
    foto_caminho text,
    criado_em timestamptz NOT NULL DEFAULT now()
);

COMMENT ON COLUMN relatorios_adocao.tipo IS
    'Action already completed: adotar means adopted, resgatar means rescued.';

CREATE TABLE IF NOT EXISTS votos_relatorios_adocao (
    relatorio_id bigint NOT NULL REFERENCES relatorios_adocao (id) ON DELETE CASCADE,
    utilizador_id bigint NOT NULL REFERENCES utilizadores (id) ON DELETE CASCADE,
    valor smallint NOT NULL CHECK (valor IN (-1, 1)),
    criado_em timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (relatorio_id, utilizador_id)
);

INSERT INTO roles (nome) VALUES
    ('utilizador'),
    ('administrador')
ON CONFLICT (nome) DO NOTHING;

INSERT INTO especies (nome) VALUES
    ('cão'),
    ('gato'),
    ('outro')
ON CONFLICT (nome) DO NOTHING;

SELECT setval('roles_id_seq', COALESCE((SELECT MAX(id) FROM roles), 1));
SELECT setval('especies_id_seq', COALESCE((SELECT MAX(id) FROM especies), 1));

CREATE OR REPLACE VIEW ultimos_avistamentos AS
SELECT DISTINCT ON (animal_id)
    id, utilizador_id, animal_id, titulo, descricao, localizacao,
    data_avistamento, criado_em, atualizado_em
FROM publicacoes
ORDER BY animal_id, data_avistamento DESC, id DESC;
