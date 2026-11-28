"""Testes do serviço com repositórios falsos (sem base de dados)."""

from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest

from anicare.erros import ErroNegocio
from anicare.services.publicacao_service import PublicacaoService


class PublicacoesFalso:
    def __init__(self, falhar=False):
        self.criadas, self.falhar = [], falhar

    def criar(self, publicacao):
        if self.falhar:
            raise RuntimeError("a base de dados falhou")
        self.criadas.append(publicacao)
        return 10


class AnimaisFalso:
    def __init__(self, existentes=()):
        self.existentes, self.criados = set(existentes), []

    def obter_por_id(self, animal_id):
        return {"id": animal_id} if animal_id in self.existentes else None

    def criar(self, animal):
        self.criados.append(animal)
        return 5


class FotografiasFalso:
    def __init__(self):
        self.criadas = []

    def criar(self, fotografia):
        self.criadas.append(fotografia)


class ImagensFalso:
    def __init__(self):
        self.guardadas, self.apagadas = [], []

    def guardar(self, ficheiro):
        self.guardadas.append(ficheiro)
        return "fotos/teste.webp"

    def apagar(self, caminho):
        self.apagadas.append(caminho)


def _dados(**alteracoes):
    dados = dict(
        especie_id=1, cor="castanho", porte="medio", sexo="macho",
        titulo="Cão perdido", descricao="", latitude=38.7, longitude=-9.1,
        data_avistamento=datetime.now() - timedelta(hours=1),
    )
    dados.update(alteracoes)
    return dados


def _servico(publicacoes=None, animais=None):
    publicacoes = publicacoes if publicacoes is not None else PublicacoesFalso()
    animais = animais if animais is not None else AnimaisFalso()
    fotografias = FotografiasFalso()
    imagens = ImagensFalso()
    return (
        PublicacaoService(publicacoes, animais, fotografias, imagens),
        publicacoes,
        animais,
        fotografias,
        imagens,
    )


def test_animal_novo_cria_animal_e_publicacao_ligados():
    servico, publicacoes, animais, _, _ = _servico()
    assert servico.criar_avistamento(1, _dados()) == 10
    assert len(animais.criados) == 1
    assert publicacoes.criadas[0].animal_id == 5


def test_dados_invalidos_nao_tocam_na_bd():
    servico, publicacoes, animais, _, _ = _servico()
    with pytest.raises(ErroNegocio):
        servico.criar_avistamento(1, _dados(latitude=200))
    assert publicacoes.criadas == [] and animais.criados == []


def test_fotografia_fica_associada_a_publicacao():
    servico, _, _, fotografias, imagens = _servico()
    ficheiro = SimpleNamespace(filename="animal.webp")

    assert servico.criar_avistamento(1, _dados(), ficheiro) == 10

    assert imagens.guardadas == [ficheiro]
    assert len(fotografias.criadas) == 1
    assert fotografias.criadas[0].publicacao_id == 10
    assert fotografias.criadas[0].caminho == "fotos/teste.webp"


def test_fotografia_e_apagada_se_a_publicacao_falhar():
    servico, _, _, _, imagens = _servico(publicacoes=PublicacoesFalso(falhar=True))
    ficheiro = SimpleNamespace(filename="animal.webp")

    with pytest.raises(RuntimeError, match="a base de dados falhou"):
        servico.criar_avistamento(1, _dados(), ficheiro)

    assert imagens.apagadas == ["fotos/teste.webp"]
