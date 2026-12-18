from sqlalchemy import text
from sqlalchemy.orm import Session


_RELATORIOS_BASE = """
WITH RECURSIVE pins_ligados(id) AS (
    SELECT p.id FROM publicacoes p WHERE p.id = :publicacao_id
    UNION
    SELECT CASE WHEN l.publicacao_id = pl.id THEN l.ligada_id ELSE l.publicacao_id END
    FROM pins_ligados pl
    JOIN publicacao_ligacoes l
      ON l.publicacao_id = pl.id OR l.ligada_id = pl.id
),
relatorios_base AS (
    SELECT r.id, r.publicacao_id, r.tipo, r.texto, r.foto_caminho, r.criado_em,
           u.username, COALESCE(perfil.nome_exibicao, u.username) AS nome,
           CAST(origem.public_id AS TEXT) AS public_id_origem,
           origem.titulo AS pin_titulo
    FROM relatorios_adocao r
    JOIN publicacoes origem ON origem.id = r.publicacao_id
    JOIN utilizadores u ON u.id = r.utilizador_id
    LEFT JOIN perfis perfil ON perfil.utilizador_id = u.id
    WHERE r.publicacao_id IN (SELECT id FROM pins_ligados)
       OR origem.animal_id = :animal_id
),
votos AS (
    SELECT v.relatorio_id,
           count(*) FILTER (WHERE v.valor = 1) AS confirmacoes,
           count(*) FILTER (WHERE v.valor = -1) AS disputas
    FROM votos_relatorios_adocao v
    JOIN relatorios_base r ON r.id = v.relatorio_id
    GROUP BY v.relatorio_id
),
relatorios AS (
    SELECT r.*,
           COALESCE(v.confirmacoes, 0) AS confirmacoes,
           COALESCE(v.disputas, 0) AS disputas,
           CASE
               WHEN COALESCE(v.confirmacoes, 0) >= 2
                    AND v.confirmacoes > v.disputas THEN 'confirmado'
               WHEN COALESCE(v.disputas, 0) >= 2
                    AND v.disputas >= v.confirmacoes THEN 'disputado'
               ELSE 'pendente'
           END AS estado
    FROM relatorios_base r
    LEFT JOIN votos v ON v.relatorio_id = r.id
)
"""


class AdocaoRepository:
    def __init__(self, sessao: Session):
        self.sessao = sessao

    def contar_por_estado(self, publicacao_id: int, animal_id: int) -> dict[str, int]:
        linhas = self.sessao.execute(
            text(
                _RELATORIOS_BASE
                + """
                SELECT estado, count(*) AS total
                FROM relatorios
                GROUP BY estado
                """
            ),
            {"publicacao_id": publicacao_id, "animal_id": animal_id},
        )
        resultado = {"pendente": 0, "confirmado": 0, "disputado": 0}
        resultado.update({linha.estado: int(linha.total) for linha in linhas})
        return resultado

    def listar(
        self, publicacao_id: int, animal_id: int, estado: str,
        limite: int = 5, pagina: int = 1,
    ) -> list[dict]:
        return self._listar(
            publicacao_id, animal_id, "estado = :estado", {"estado": estado},
            limite, pagina,
        )

    def listar_em_revisao(
        self, publicacao_id: int, animal_id: int,
        limite: int = 5, pagina: int = 1,
    ) -> list[dict]:
        return self._listar(
            publicacao_id, animal_id, "estado IN ('pendente', 'disputado')",
            {}, limite, pagina,
        )

    def _listar(
        self, publicacao_id: int, animal_id: int, filtro: str,
        parametros_filtro: dict, limite: int, pagina: int,
    ) -> list[dict]:
        limite = max(1, min(limite, 5))
        offset = (max(1, pagina) - 1) * limite
        parametros = {
            "publicacao_id": publicacao_id,
            "animal_id": animal_id,
            "limite": limite,
            "offset": offset,
            **parametros_filtro,
        }
        linhas = self.sessao.execute(
            text(
                _RELATORIOS_BASE
                + f"""
                SELECT *
                FROM relatorios
                WHERE {filtro}
                ORDER BY criado_em DESC, id DESC
                LIMIT :limite OFFSET :offset
                """
            ),
            parametros,
        )
        return [dict(linha._mapping) for linha in linhas]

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
