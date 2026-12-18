from contextlib import contextmanager

from flask import Flask
from flask_login import LoginManager, UserMixin
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

import anicare.web.publicacoes as rotas_publicacoes
from anicare.repositories.voto_repository import VotoRepository
from anicare.services.voto_service import VotoService


def test_rotas_ajax_atualizam_votos_sem_redirecionar(monkeypatch):
    engine = create_engine("sqlite://")
    with engine.begin() as ligacao:
        ligacao.execute(text(
            "CREATE TABLE publicacoes (id INTEGER PRIMARY KEY, utilizador_id INTEGER NOT NULL)"
        ))
        ligacao.execute(text("INSERT INTO publicacoes VALUES (7, 99)"))
        ligacao.execute(text(
            """
            CREATE TABLE votos_publicacoes (
                utilizador_id INTEGER NOT NULL,
                publicacao_id INTEGER NOT NULL,
                valor INTEGER NOT NULL,
                PRIMARY KEY (utilizador_id, publicacao_id)
            )
            """
        ))
        ligacao.execute(text(
            """
            CREATE TABLE votos_comentarios (
                utilizador_id INTEGER NOT NULL,
                comentario_id INTEGER NOT NULL,
                valor INTEGER NOT NULL,
                PRIMARY KEY (utilizador_id, comentario_id)
            )
            """
        ))

    @contextmanager
    def sessao_teste():
        with Session(engine) as sessao:
            yield sessao
            sessao.commit()

    monkeypatch.setattr(rotas_publicacoes, "sessao", sessao_teste)
    monkeypatch.setattr(rotas_publicacoes, "_id_interno", lambda _public_id: 7)

    app = Flask(__name__)
    app.secret_key = "test-key"
    login = LoginManager(app)

    class Utilizador(UserMixin):
        id = 1

    utilizador = Utilizador()

    @login.user_loader
    def carregar_utilizador(_uid):
        return utilizador

    app.register_blueprint(rotas_publicacoes.bp)
    client = app.test_client()
    with client.session_transaction() as state:
        state["_user_id"] = "1"
        state["_fresh"] = True

    cabecalhos = {"X-Requested-With": "XMLHttpRequest"}
    for caminho in ("/publicacoes/demo/voto", "/publicacoes/comentarios/12/voto"):
        for valor, pontos in (("1", 1), ("-1", -1), ("-1", 0)):
            resposta = client.post(caminho, data={"valor": valor}, headers=cabecalhos)
            assert resposta.status_code == 200
            assert resposta.is_json
            assert resposta.json == {
                "pontos": pontos,
                "voto": None if pontos == 0 else (-1 if pontos == -1 else 1),
            }

    engine.dispose()


def test_pontuacoes_refletem_votos_trocados_e_removidos():
    engine = create_engine("sqlite://")
    with engine.begin() as ligacao:
        ligacao.execute(text(
            """
            CREATE TABLE votos_publicacoes (
                utilizador_id INTEGER NOT NULL,
                publicacao_id INTEGER NOT NULL,
                valor INTEGER NOT NULL,
                PRIMARY KEY (utilizador_id, publicacao_id)
            )
            """
        ))
        ligacao.execute(text(
            """
            CREATE TABLE votos_comentarios (
                utilizador_id INTEGER NOT NULL,
                comentario_id INTEGER NOT NULL,
                valor INTEGER NOT NULL,
                PRIMARY KEY (utilizador_id, comentario_id)
            )
            """
        ))

    with Session(engine) as sessao:
        votos = VotoRepository(sessao)
        servico = VotoService(votos)

        assert votos.pontos_publicacao(10) == 0
        votos.votar_publicacao(1, 10, 1)
        votos.votar_publicacao(2, 10, -1)
        assert votos.pontos_publicacao(10) == 0

        assert votos.pontos_comentario(20) == 0
        servico.votar_comentario(1, 20, 1)
        servico.votar_comentario(2, 20, -1)
        assert votos.pontos_comentario(20) == 0
        servico.votar_comentario(1, 20, 1)
        assert votos.pontos_comentario(20) == -1

    engine.dispose()
