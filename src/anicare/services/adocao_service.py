from anicare.erros import ErroNegocio
from anicare.repositories.adocao_repository import AdocaoRepository
from anicare.repositories.publicacao_repository import PublicacaoRepository
from anicare.services.imagem_service import ImagemService


class AdocaoService:
    def __init__(self, adocoes, publicacoes, imagens):
        self.adocoes = adocoes
        self.publicacoes = publicacoes
        self.imagens = imagens

    @classmethod
    def com_sessao(cls, sessao):
        return cls(AdocaoRepository(sessao), PublicacaoRepository(sessao), ImagemService())

    def contar_por_estado(self, publicacao_id: int, animal_id: int) -> dict[str, int]:
        return self.adocoes.contar_por_estado(publicacao_id, animal_id)

    def listar(
        self, publicacao_id: int, animal_id: int, estado: str,
        limite: int = 5, pagina: int = 1,
    ) -> list[dict]:
        return self.adocoes.listar(
            publicacao_id, animal_id, estado, limite=limite, pagina=pagina
        )

    def listar_em_revisao(
        self, publicacao_id: int, animal_id: int,
        limite: int = 5, pagina: int = 1,
    ) -> list[dict]:
        return self.adocoes.listar_em_revisao(
            publicacao_id, animal_id, limite=limite, pagina=pagina
        )

    def reportar(self, publicacao_id: int, utilizador_id: int, tipo: str,
                 texto: str, ficheiro=None) -> int:
        if tipo not in ("adotar", "resgatar"):
            raise ErroNegocio("Escolhe entre adotar e resgatar.")
        texto = (texto or "").strip()
        if len(texto) < 10:
            raise ErroNegocio("A descrição da confirmação deve ter pelo menos 10 caracteres.")
        if len(texto) > 2000:
            raise ErroNegocio("A descrição da confirmação excede 2000 caracteres.")
        if not self.publicacoes.existe(publicacao_id):
            raise ErroNegocio("A publicação não existe.")
        if ficheiro is None or not getattr(ficheiro, "filename", ""):
            raise ErroNegocio("Envia uma fotografia para comprovar que o animal está a salvo.")
        caminho = None
        caminho = self.imagens.guardar(ficheiro)
        try:
            return self.adocoes.criar(publicacao_id, utilizador_id, tipo, texto, caminho)
        except Exception:
            if caminho:
                self.imagens.apagar(caminho)
            raise

    def votar(self, relatorio_id: int, utilizador_id: int, valor: int) -> None:
        if valor not in (-1, 1):
            raise ErroNegocio("Voto inválido.")
        self.adocoes.votar(relatorio_id, utilizador_id, valor)
