from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from anicare.repositories.adocao_repository import AdocaoRepository
from anicare.repositories.publicacao_repository import PublicacaoRepository


def _base_dados():
    engine = create_engine("sqlite://")
    with engine.begin() as ligacao:
        ligacao.execute(text(
            """
            CREATE TABLE publicacoes (
                id INTEGER PRIMARY KEY,
                public_id TEXT NOT NULL,
                animal_id INTEGER NOT NULL,
                titulo TEXT NOT NULL,
                data_avistamento TEXT NOT NULL
            )
            """
        ))
        ligacao.execute(text(
            """
            CREATE TABLE publicacao_ligacoes (
                id INTEGER PRIMARY KEY,
                publicacao_id INTEGER NOT NULL,
                ligada_id INTEGER NOT NULL
            )
            """
        ))
        ligacao.execute(text(
            """
            CREATE TABLE relatorios_adocao (
                id INTEGER PRIMARY KEY,
                publicacao_id INTEGER NOT NULL,
                utilizador_id INTEGER NOT NULL,
                tipo TEXT NOT NULL,
                texto TEXT NOT NULL,
                foto_caminho TEXT,
                criado_em TEXT NOT NULL
            )
            """
        ))
        ligacao.execute(text(
            "CREATE TABLE utilizadores (id INTEGER PRIMARY KEY, username TEXT NOT NULL)"
        ))
        ligacao.execute(text(
            "CREATE TABLE perfis (utilizador_id INTEGER, nome_exibicao TEXT)"
        ))
        ligacao.execute(text(
            """
            CREATE TABLE votos_relatorios_adocao (
                relatorio_id INTEGER NOT NULL,
                utilizador_id INTEGER NOT NULL,
                valor INTEGER NOT NULL
            )
            """
        ))
        ligacao.execute(text(
            """
            CREATE TABLE votos_ligacoes (
                ligacao_id INTEGER NOT NULL,
                utilizador_id INTEGER NOT NULL,
                valor INTEGER NOT NULL
            )
            """
        ))
        ligacao.execute(text(
            """
            CREATE TABLE fotografias (
                id INTEGER PRIMARY KEY,
                publicacao_id INTEGER NOT NULL,
                caminho TEXT NOT NULL,
                ordem INTEGER NOT NULL
            )
            """
        ))
        ligacao.execute(text(
            """
            INSERT INTO publicacoes VALUES
                (1, 'root', 101, 'Root pin', '2026-12-01'),
                (2, 'middle', 202, 'Middle pin', '2026-12-02'),
                (3, 'leaf', 303, 'Leaf pin', '2026-12-03'),
                (4, 'same-animal', 101, 'Same animal pin', '2026-12-04'),
                (5, 'other', 909, 'Unrelated pin', '2026-12-05')
            """
        ))
        ligacao.execute(text(
            "INSERT INTO publicacao_ligacoes VALUES (1, 1, 2), (2, 2, 3)"
        ))
        ligacao.execute(text(
            """
            INSERT INTO publicacoes VALUES
                (6, 'same-6', 101, 'Same animal 6', '2026-12-06'),
                (7, 'same-7', 101, 'Same animal 7', '2026-12-07'),
                (8, 'same-8', 101, 'Same animal 8', '2026-12-08'),
                (9, 'same-9', 101, 'Same animal 9', '2026-12-09'),
                (10, 'same-10', 101, 'Same animal 10', '2026-12-10'),
                (11, 'same-11', 101, 'Same animal 11', '2026-12-11'),
                (12, 'same-12', 101, 'Same animal 12', '2026-12-12')
            """
        ))
        ligacao.execute(text(
            """
            INSERT INTO publicacao_ligacoes VALUES
                (3, 1, 6), (4, 1, 7), (5, 1, 8),
                (6, 1, 9), (7, 1, 10), (8, 1, 11)
            """
        ))
        ligacao.execute(text(
            "INSERT INTO votos_ligacoes VALUES (8, 2, 1), (8, 3, 1)"
        ))
        ligacao.execute(text(
            "INSERT INTO fotografias VALUES (1, 11, 'fotos/pin.webp', 0)"
        ))
        ligacao.execute(text(
            "INSERT INTO utilizadores VALUES (1, 'adopter'), (2, 'voter'), (3, 'voter-two')"
        ))
        ligacao.execute(text(
            "INSERT INTO perfis VALUES (1, 'Adopter')"
        ))
        ligacao.execute(text(
            """
            INSERT INTO relatorios_adocao VALUES
                (1, 3, 1, 'adotar', 'Adotado com segurança', NULL, '2026-12-03'),
                (2, 2, 1, 'resgatar', 'Encontrado numa clínica', NULL, '2026-12-02'),
                (3, 4, 1, 'adotar', 'Adotado pela família', NULL, '2026-12-01'),
                (4, 5, 1, 'adotar', 'Outro animal adotado', NULL, '2026-12-05')
            """
        ))
        ligacao.execute(text(
            """
            INSERT INTO votos_relatorios_adocao VALUES
                (1, 2, 1), (1, 3, 1),
                (3, 2, -1), (3, 3, -1)
            """
        ))
        ligacao.execute(text(
            """
            INSERT INTO relatorios_adocao
                (id, publicacao_id, utilizador_id, tipo, texto, foto_caminho, criado_em)
            VALUES
                (10, 2, 1, 'adotar', 'Pedido pendente número um', NULL, '2026-12-10'),
                (11, 2, 1, 'adotar', 'Pedido pendente número dois', NULL, '2026-12-11'),
                (12, 2, 1, 'adotar', 'Pedido pendente número três', NULL, '2026-12-12'),
                (13, 2, 1, 'adotar', 'Pedido pendente número quatro', NULL, '2026-12-13'),
                (14, 2, 1, 'adotar', 'Pedido pendente número cinco', NULL, '2026-12-14'),
                (15, 2, 1, 'adotar', 'Pedido pendente número seis', NULL, '2026-12-15')
            """
        ))
    return engine


def test_adocao_compartilha_relatorios_na_rede_de_pins_e_limita_resultados():
    engine = _base_dados()
    with Session(engine) as sessao:
        adocoes = AdocaoRepository(sessao)

        assert adocoes.contar_por_estado(1, 101) == {
            "pendente": 7,
            "confirmado": 1,
            "disputado": 1,
        }
        assert len(adocoes.listar(1, 101, "pendente", limite=50)) == 5
        assert len(adocoes.listar(1, 101, "pendente", pagina=2)) == 2
        assert len(adocoes.listar_em_revisao(1, 101)) == 5
        segunda_pagina_revisao = adocoes.listar_em_revisao(1, 101, pagina=2)
        assert len(segunda_pagina_revisao) == 3
        assert any(item["estado"] == "disputado" for item in segunda_pagina_revisao)
        confirmada = adocoes.listar(1, 101, "confirmado")[0]
        assert confirmada["public_id_origem"] == "leaf"
        assert confirmada["estado"] == "confirmado"
        assert adocoes.listar(1, 101, "disputado")[0]["estado"] == "disputado"

    engine.dispose()


def test_pins_relacionados_incluem_ligacoes_transitivas_sem_carregar_toda_a_lista():
    engine = _base_dados()
    with Session(engine) as sessao:
        publicacoes = PublicacaoRepository(sessao)

        assert publicacoes.contar_pins_relacionados(1, 101) == 10
        assert publicacoes.contar_ligacoes_da_publicacao(1) == 7
        primeira_pagina_ligacoes = publicacoes.listar_ligacoes_da_publicacao(1, limite=50)
        assert len(primeira_pagina_ligacoes) == 5
        assert all(
            "titulo_a" in ligacao and "titulo_b" in ligacao
            for ligacao in primeira_pagina_ligacoes
        )
        assert len(publicacoes.listar_ligacoes_da_publicacao(1, pagina=2)) == 2
        primeira_pagina = publicacoes.listar_pins_relacionados(
            1, 101, limite=50, pagina=1
        )
        segunda_pagina = publicacoes.listar_pins_relacionados(1, 101, pagina=2)
        assert len(primeira_pagina) == 5
        assert len(segunda_pagina) == 5
        assert "middle" in [pin["public_id"] for pin in segunda_pagina]
        pin_confirmado = next(pin for pin in primeira_pagina if pin["public_id"] == "same-11")
        assert pin_confirmado["estado_ligacao"] == "valida"
        assert pin_confirmado["confirmacoes"] == 2
        assert pin_confirmado["foto"] == "fotos/pin.webp"
        pin_mesmo_animal = next(pin for pin in primeira_pagina if pin["public_id"] == "same-12")
        assert pin_mesmo_animal["relacao"] == "mesmo_animal"
        assert pin_mesmo_animal["ligacao_id"] is None
        pin_transitivo = next(pin for pin in segunda_pagina if pin["public_id"] == "leaf")
        assert pin_transitivo["ligacao_id"] == 2
        assert pin_transitivo["estado_ligacao"] == "pendente"

    engine.dispose()
