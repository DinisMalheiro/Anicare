from sqlalchemy import text
from sqlalchemy.orm import Session


class AdocaoRepository:
    def __init__(self, sessao: Session):
        self.sessao = sessao

    def listar(self, publicacao_id: int) -> list[dict]:
        linhas = self.sessao.execute(
            text(
                """
                SELECT r.id, r.tipo, r.texto, r.foto_caminho, r.criado_em,
                       u.username, COALESCE(p.nome_exibicao, u.username) AS nome,
                       count(v.valor) FILTER (WHERE v.valor = 1) AS confirmacoes,
                       count(v.valor) FILTER (WHERE v.valor = -1) AS disputas
                FROM relatorios_adocao r
                JOIN utilizadores u ON u.id = r.utilizador_id
                LEFT JOIN perfis p ON p.utilizador_id = u.id
                LEFT JOIN votos_relatorios_adocao v ON v.relatorio_id = r.id
                WHERE r.publicacao_id = :publicacao_id
                GROUP BY r.id, u.username, p.nome_exibicao
                ORDER BY r.criado_em DESC
                """
            ),
            {"publicacao_id": publicacao_id},
        )
        resultado = []
        for linha in linhas:
            item = dict(linha._mapping)
            confirmacoes = int(item["confirmacoes"])
            disputas = int(item["disputas"])
            item["estado"] = (
                "confirmado" if confirmacoes >= 2 and confirmacoes > disputas
                else "disputado" if disputas >= 2 and disputas >= confirmacoes
                else "pendente"
            )
            resultado.append(item)
        return resultado

    def criar(self, publicacao_id: int, utilizador_id: int, tipo: str, texto: str,
              foto_caminho: str | None) -> int:
        return self.sessao.execute(
            text(
                """
                INSERT INTO relatorios_adocao
                    (publicacao_id, utilizador_id, tipo, texto, foto_caminho)
                VALUES (:publicacao_id, :utilizador_id, :tipo, :texto, :foto)
                RETURNING id
                """
            ),
            {
                "publicacao_id": publicacao_id,
                "utilizador_id": utilizador_id,
                "tipo": tipo,
                "texto": texto,
                "foto": foto_caminho,
            },
        ).scalar_one()

    def votar(self, relatorio_id: int, utilizador_id: int, valor: int) -> None:
        self.sessao.execute(
            text(
                """
                INSERT INTO votos_relatorios_adocao (relatorio_id, utilizador_id, valor)
                VALUES (:relatorio, :utilizador, :valor)
                ON CONFLICT (relatorio_id, utilizador_id)
                DO UPDATE SET valor = EXCLUDED.valor, criado_em = now()
                """
            ),
            {"relatorio": relatorio_id, "utilizador": utilizador_id, "valor": valor},
        )
