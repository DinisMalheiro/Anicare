from datetime import datetime

from sqlalchemy import text
from sqlalchemy.orm import Session

from anicare.domain.publicacao import Publicacao

_LOCAL = "ST_Y(p.localizacao::geometry) AS latitude, ST_X(p.localizacao::geometry) AS longitude"
_PONTOS = (
    "COALESCE((SELECT SUM(v.valor) FROM votos_publicacoes v "
    "WHERE v.publicacao_id = p.id), 0) AS pontos"
)
_PRIMEIRA_FOTO = (
    "(SELECT f.caminho FROM fotografias f WHERE f.publicacao_id = p.id "
    "ORDER BY f.ordem, f.id LIMIT 1) AS foto"
)
_RELATORIO_STATUS = """
LEFT JOIN LATERAL (
    WITH RECURSIVE pins_ligados(id) AS (
        SELECT p.id
        UNION
        SELECT CASE WHEN l.publicacao_id = pl.id THEN l.ligada_id ELSE l.publicacao_id END
        FROM pins_ligados pl
        JOIN publicacao_ligacoes l
          ON l.publicacao_id = pl.id OR l.ligada_id = pl.id
    )
    SELECT bool_or(r.tipo = 'adotar' AND COALESCE(v.confirmacoes, 0) >= 2
                   AND v.confirmacoes > v.disputas) AS adocao_confirmada,
           bool_or(r.tipo = 'resgatar' AND COALESCE(v.confirmacoes, 0) >= 2
                   AND v.confirmacoes > v.disputas) AS resgate_confirmado,
           count(r.id) > 0 AS tem_relatorio
    FROM relatorios_adocao r
    JOIN publicacoes rp ON rp.id = r.publicacao_id
    LEFT JOIN LATERAL (
        SELECT count(*) FILTER (WHERE valor = 1) AS confirmacoes,
               count(*) FILTER (WHERE valor = -1) AS disputas
        FROM votos_relatorios_adocao
        WHERE relatorio_id = r.id
    ) v ON true
    WHERE r.publicacao_id IN (SELECT id FROM pins_ligados)
       OR rp.animal_id = (
           SELECT animal_id FROM publicacoes WHERE id = p.id
       )
) rel ON true
"""


class PublicacaoRepository:
    def __init__(self, sessao: Session):
        self.sessao = sessao

    def listar_pins(
        self, especie_id: int | None = None, estado: str | None = None,
        pesquisa: str | None = None, limite: int = 100, pagina: int = 1,
        data_inicio=None, data_fim=None,
        norte=None, sul=None, este=None, oeste=None,
    ) -> list[dict]:
        """Um pin por animal: usa SEMPRE a vista ultimos_avistamentos (sem repetições)."""
        filtros, params = [], {}
        if especie_id is not None:
            filtros.append("a.especie_id = :especie_id")
            params["especie_id"] = especie_id
        if estado:
            filtros.append(
                "COALESCE(CASE WHEN rel.adocao_confirmada THEN 'adotado' "
                "WHEN rel.resgate_confirmado THEN 'resgatado' "
                "WHEN rel.tem_relatorio THEN 'pendente' END, a.estado::text) = :estado"
            )
            params["estado"] = estado
        if pesquisa:
            filtros.append("p.titulo ILIKE :pesquisa")
            params["pesquisa"] = f"%{pesquisa.strip()}%"
        if norte is not None and sul is not None and este is not None and oeste is not None:
            filtros.append(
                "ST_Intersects(p.localizacao::geometry, "
                "ST_MakeEnvelope(:oeste, :sul, :este, :norte, 4326))"
            )
            params.update(norte=norte, sul=sul, este=este, oeste=oeste)
        if data_inicio:
            filtros.append("p.data_avistamento >= CAST(:data_inicio AS date)")
            params["data_inicio"] = data_inicio
        if data_fim:
            filtros.append(
                "p.data_avistamento < CAST(:data_fim AS date) + INTERVAL '1 day'"
            )
            params["data_fim"] = data_fim
        onde = ("WHERE " + " AND ".join(filtros)) if filtros else ""
        params["limite"] = max(1, min(limite, 100))
        params["offset"] = max(0, pagina - 1) * params["limite"]
        linhas = self.sessao.execute(
            text(
                f"""
                SELECT p.id, pub.public_id::text AS public_id, p.animal_id, p.titulo,
                       p.data_avistamento, {_LOCAL},
                       EXISTS (
                           SELECT 1 FROM publicacao_ligacoes l
                           WHERE l.publicacao_id = p.id OR l.ligada_id = p.id
                       ) AS agrupado,
                       COALESCE(perfil.nome_exibicao, u.username::text) AS autor,
                       u.username::text AS autor_username,
                       perfil.avatar_caminho AS autor_avatar,
                       e.nome AS especie, a.nome AS animal_nome, a.cor,
                       a.porte::text AS porte, a.estado::text AS estado,
                       CASE WHEN rel.adocao_confirmada THEN 'adotado'
                            WHEN rel.resgate_confirmado THEN 'resgatado'
                            WHEN rel.tem_relatorio THEN 'pendente'
                            ELSE NULL END AS estado_relatorio,
                       {_PRIMEIRA_FOTO}, {_PONTOS}
                FROM publicacoes p
                JOIN publicacoes pub ON pub.id = p.id
                JOIN animais a ON a.id = p.animal_id
                JOIN especies e ON e.id = a.especie_id
                JOIN utilizadores u ON u.id = p.utilizador_id
                LEFT JOIN perfis perfil ON perfil.utilizador_id = u.id
                {_RELATORIO_STATUS}
                {onde}
                ORDER BY p.data_avistamento DESC
                LIMIT :limite OFFSET :offset
                """
            ),
            params,
        )
        return [dict(linha._mapping) for linha in linhas]

    def listar_ligacoes(self) -> list[dict]:
        linhas = self.sessao.execute(
            text(
                """
                SELECT l.id, l.publicacao_id, l.ligada_id,
                       a.public_id::text AS public_id_a,
                       b.public_id::text AS public_id_b,
                       ST_Y(a.localizacao::geometry) AS latitude_a,
                       ST_X(a.localizacao::geometry) AS longitude_a,
                       ST_Y(b.localizacao::geometry) AS latitude_b,
                       ST_X(b.localizacao::geometry) AS longitude_b,
                       count(v.valor) FILTER (WHERE v.valor = 1) AS confirmacoes,
                       count(v.valor) FILTER (WHERE v.valor = -1) AS disputas
                FROM publicacao_ligacoes l
                JOIN publicacoes a ON a.id = l.publicacao_id
                JOIN publicacoes b ON b.id = l.ligada_id
                LEFT JOIN votos_ligacoes v ON v.ligacao_id = l.id
                GROUP BY l.id, a.public_id, b.public_id, a.localizacao, b.localizacao
                """
            )
        )
        resultado = []
        for linha in linhas:
            confirmacoes = int(linha.confirmacoes)
            disputas = int(linha.disputas)
            estado = "pendente"
            if confirmacoes >= 2 and confirmacoes > disputas:
                estado = "valida"
            elif disputas >= 2 and disputas >= confirmacoes:
                estado = "disputada"
            resultado.append({
                **dict(linha._mapping),
                "estado": estado,
                "confirmacoes": confirmacoes,
                "disputas": disputas,
            })
        return resultado

    def contar_ligacoes_da_publicacao(self, publicacao_id: int) -> int:
        return int(
            self.sessao.execute(
                text(
                    """
                    SELECT count(*)
                    FROM publicacao_ligacoes
                    WHERE publicacao_id = :id OR ligada_id = :id
                    """
                ),
                {"id": publicacao_id},
            ).scalar_one()
        )

    def listar_ligacoes_da_publicacao(
        self, publicacao_id: int, limite: int = 5, pagina: int = 1
    ) -> list[dict]:
        limite = max(1, min(limite, 5))
        offset = (max(1, pagina) - 1) * limite
        linhas = self.sessao.execute(
            text(
                """
                SELECT l.id, l.publicacao_id, l.ligada_id,
                       CAST(a.public_id AS TEXT) AS public_id_a,
                       CAST(b.public_id AS TEXT) AS public_id_b,
                       a.titulo AS titulo_a, b.titulo AS titulo_b,
                       count(v.valor) FILTER (WHERE v.valor = 1) AS confirmacoes,
                       count(v.valor) FILTER (WHERE v.valor = -1) AS disputas
                FROM publicacao_ligacoes l
                JOIN publicacoes a ON a.id = l.publicacao_id
                JOIN publicacoes b ON b.id = l.ligada_id
                LEFT JOIN votos_ligacoes v ON v.ligacao_id = l.id
                WHERE l.publicacao_id = :id OR l.ligada_id = :id
                GROUP BY l.id, a.public_id, b.public_id, a.titulo, b.titulo
                ORDER BY l.id DESC
                LIMIT :limite OFFSET :offset
                """
            ),
            {"id": publicacao_id, "limite": limite, "offset": offset},
        )
        resultado = []
        for linha in linhas:
            confirmacoes = int(linha.confirmacoes)
            disputas = int(linha.disputas)
            estado = "pendente"
            if confirmacoes >= 2 and confirmacoes > disputas:
                estado = "valida"
            elif disputas >= 2 and disputas >= confirmacoes:
                estado = "disputada"
            resultado.append({
                **dict(linha._mapping),
                "estado": estado,
                "confirmacoes": confirmacoes,
                "disputas": disputas,
            })
        return resultado

    def criar_ligacao(self, publicacao_id: int, ligada_id: int, utilizador_id: int) -> int:
        origem, destino = sorted((publicacao_id, ligada_id))
        return self.sessao.execute(
            text(
                """
                INSERT INTO publicacao_ligacoes (publicacao_id, ligada_id, criada_por)
                VALUES (:origem, :destino, :utilizador)
                ON CONFLICT (publicacao_id, ligada_id) DO UPDATE SET criada_em = now()
                RETURNING id
                """
            ),
            {"origem": origem, "destino": destino, "utilizador": utilizador_id},
        ).scalar_one()

    def votar_ligacao(self, ligacao_id: int, utilizador_id: int, valor: int) -> None:
        self.sessao.execute(
            text(
                """
                INSERT INTO votos_ligacoes (ligacao_id, utilizador_id, valor)
                VALUES (:ligacao, :utilizador, :valor)
                ON CONFLICT (ligacao_id, utilizador_id)
                DO UPDATE SET valor = EXCLUDED.valor, criado_em = now()
                """
            ),
            {"ligacao": ligacao_id, "utilizador": utilizador_id, "valor": valor},
        )

    def existe(self, publicacao_id: int) -> bool:
        return (
            self.sessao.execute(
                text("SELECT 1 FROM publicacoes WHERE id = :id"), {"id": publicacao_id}
            ).first()
            is not None
        )

    def obter_id_por_public_id(self, public_id: str) -> int | None:
        return self.sessao.execute(
            text("SELECT id FROM publicacoes WHERE public_id = CAST(:public_id AS uuid)"),
            {"public_id": public_id},
        ).scalar()

    def obter_public_id(self, publicacao_id: int) -> str | None:
        return self.sessao.execute(
            text("SELECT public_id::text FROM publicacoes WHERE id = :id"),
            {"id": publicacao_id},
        ).scalar()

    def obter_detalhe(self, publicacao_id: int) -> dict | None:
        linha = self.sessao.execute(
            text(
                f"""
                SELECT p.id, p.public_id::text AS public_id, p.utilizador_id,
                       COALESCE(perfil.nome_exibicao, u.username::text) AS autor,
                       u.username::text AS autor_username,
                       perfil.avatar_caminho AS autor_avatar, p.animal_id,
                       p.titulo, p.descricao, p.data_avistamento, p.criado_em,
                       p.atualizado_em, {_LOCAL},
                       a.especie_id, e.nome AS especie, a.nome AS animal_nome, a.cor,
                       a.porte::text AS porte, a.sexo::text AS sexo,
                       a.idade_aproximada, a.estado_saude, a.estado::text AS estado,
                       CASE WHEN rel.adocao_confirmada THEN 'adotado'
                            WHEN rel.resgate_confirmado THEN 'resgatado'
                            WHEN rel.tem_relatorio THEN 'pendente'
                            ELSE NULL END AS estado_relatorio,
                       {_PONTOS}
                FROM publicacoes p
                JOIN utilizadores u ON u.id = p.utilizador_id
                LEFT JOIN perfis perfil ON perfil.utilizador_id = u.id
                {_RELATORIO_STATUS}
                JOIN animais a ON a.id = p.animal_id
                JOIN especies e ON e.id = a.especie_id
                WHERE p.id = :id
                """
            ),
            {"id": publicacao_id},
        ).first()
        return dict(linha._mapping) if linha else None

    def listar_avistamentos_do_animal(self, animal_id: int) -> list[dict]:
        """Mantido para compatibilidade com chamadas antigas."""
        linhas = self.sessao.execute(
            text(
                f"""
                SELECT p.id, p.public_id::text AS public_id, p.titulo, p.data_avistamento, {_LOCAL}
                FROM publicacoes p
                WHERE p.animal_id = :animal_id
                ORDER BY p.data_avistamento, p.id
                """
            ),
            {"animal_id": animal_id},
        )
        return [dict(linha._mapping) for linha in linhas]

    def contar_pins_relacionados(self, publicacao_id: int, animal_id: int) -> int:
        return int(
            self.sessao.execute(
                text(
                    """
                    WITH RECURSIVE pins_ligados(id) AS (
                        SELECT p.id FROM publicacoes p WHERE p.id = :publicacao_id
                        UNION
                        SELECT CASE
                                   WHEN l.publicacao_id = pl.id THEN l.ligada_id
                                   ELSE l.publicacao_id
                               END
                        FROM pins_ligados pl
                        JOIN publicacao_ligacoes l
                          ON l.publicacao_id = pl.id OR l.ligada_id = pl.id
                    ),
                    relacionados(id) AS (
                        SELECT id FROM pins_ligados
                        UNION
                        SELECT p.id FROM publicacoes p
                        WHERE p.animal_id = :animal_id
                    )
                    SELECT count(*) FROM relacionados WHERE id <> :publicacao_id
                    """
                ),
                {"publicacao_id": publicacao_id, "animal_id": animal_id},
            ).scalar_one()
        )

    def listar_pins_relacionados(
        self, publicacao_id: int, animal_id: int, limite: int = 5, pagina: int = 1
    ) -> list[dict]:
        limite = max(1, min(limite, 5))
        offset = (max(1, pagina) - 1) * limite
        linhas = self.sessao.execute(
            text(
                """
                WITH RECURSIVE pins_ligados(id, ligacao_id) AS (
                    SELECT p.id, CAST(NULL AS BIGINT)
                    FROM publicacoes p WHERE p.id = :publicacao_id
                    UNION
                    SELECT CASE
                               WHEN l.publicacao_id = pl.id THEN l.ligada_id
                               ELSE l.publicacao_id
                           END, l.id
                    FROM pins_ligados pl
                    JOIN publicacao_ligacoes l
                      ON l.publicacao_id = pl.id OR l.ligada_id = pl.id
                ),
                relacionados AS (
                    SELECT id, 'ligacao' AS relacao, ligacao_id FROM pins_ligados
                    UNION ALL
                    SELECT p.id, 'mesmo_animal' AS relacao, CAST(NULL AS BIGINT)
                    FROM publicacoes p
                    WHERE p.animal_id = :animal_id
                ),
                unicos AS (
                    SELECT id,
                           CASE WHEN MAX(CASE WHEN relacao = 'ligacao' THEN 1 ELSE 0 END) = 1
                                THEN 'ligacao' ELSE 'mesmo_animal' END AS relacao,
                           MAX(ligacao_id) AS ligacao_id
                    FROM relacionados
                    GROUP BY id
                )
                SELECT p.id, CAST(p.public_id AS TEXT) AS public_id, p.titulo,
                       p.data_avistamento, u.relacao,
                       (SELECT f.caminho FROM fotografias f
                        WHERE f.publicacao_id = p.id
                        ORDER BY f.ordem, f.id LIMIT 1) AS foto,
                       l.id AS ligacao_id,
                       count(v.valor) FILTER (WHERE v.valor = 1) AS confirmacoes,
                       count(v.valor) FILTER (WHERE v.valor = -1) AS disputas
                FROM unicos u
                JOIN publicacoes p ON p.id = u.id
                LEFT JOIN publicacao_ligacoes l
                  ON l.id = u.ligacao_id
                LEFT JOIN votos_ligacoes v ON v.ligacao_id = l.id
                WHERE p.id <> :publicacao_id
                GROUP BY p.id, u.relacao, l.id
                ORDER BY p.data_avistamento DESC, p.id DESC
                LIMIT :limite OFFSET :offset
                """
            ),
            {
                "publicacao_id": publicacao_id,
                "animal_id": animal_id,
                "limite": limite,
                "offset": offset,
            },
        )
        resultado = []
        for linha in linhas:
            pin = dict(linha._mapping)
            confirmacoes = int(pin["confirmacoes"])
            disputas = int(pin["disputas"])
            estado = None
            if pin["ligacao_id"] is not None:
                estado = "pendente"
                if confirmacoes >= 2 and confirmacoes > disputas:
                    estado = "valida"
                elif disputas >= 2 and disputas >= confirmacoes:
                    estado = "disputada"
            pin["estado_ligacao"] = estado
            pin["confirmacoes"] = confirmacoes
            pin["disputas"] = disputas
            resultado.append(pin)
        return resultado

    def animais_proximos(
        self, latitude: float, longitude: float, raio_m: int, especie_id: int | None = None
    ) -> list[dict]:
        """Animais ainda 'avistados' perto de um ponto (para evitar duplicados)."""
        extra = "AND a.especie_id = :especie_id" if especie_id is not None else ""
        params = {"lat": latitude, "lon": longitude, "raio": raio_m}
        if especie_id is not None:
            params["especie_id"] = especie_id
        linhas = self.sessao.execute(
            text(
                f"""
                WITH ponto AS (
                    SELECT CAST(ST_SetSRID(ST_MakePoint(CAST(:lon AS double precision),
                                                        CAST(:lat AS double precision)), 4326)
                                AS geography) AS g
                )
                SELECT p.animal_id, p.id AS publicacao_id, p.titulo, e.nome AS especie,
                       a.cor, a.porte::text AS porte,
                       ST_Distance(p.localizacao, ponto.g) AS distancia_m,
                       {_PRIMEIRA_FOTO}
                FROM ponto
                CROSS JOIN ultimos_avistamentos p
                JOIN animais a ON a.id = p.animal_id
                JOIN especies e ON e.id = a.especie_id
                WHERE a.estado = 'avistado'
                  AND ST_DWithin(p.localizacao, ponto.g, :raio)
                  {extra}
                ORDER BY distancia_m
                LIMIT 10
                """
            ),
            params,
        )
        return [dict(linha._mapping) for linha in linhas]

    def criar(self, publicacao: Publicacao) -> int:
        if publicacao.animal_id is None:
            raise ValueError("A publicação precisa de um animal_id antes de ser gravada.")
        return self.sessao.execute(
            text(
                """
                INSERT INTO publicacoes (utilizador_id, animal_id, titulo, descricao,
                                         localizacao, data_avistamento)
                VALUES (:utilizador_id, :animal_id, :titulo, :descricao,
                        CAST(ST_SetSRID(ST_MakePoint(CAST(:lon AS double precision),
                                                     CAST(:lat AS double precision)), 4326)
                             AS geography),
                        :data)
                RETURNING id
                """
            ),
            {
                "utilizador_id": publicacao.utilizador_id,
                "animal_id": publicacao.animal_id,
                "titulo": publicacao.titulo,
                "descricao": publicacao.descricao,
                "lat": publicacao.latitude,
                "lon": publicacao.longitude,
                "data": publicacao.data_avistamento,
            },
        ).scalar_one()

    def atualizar(self, publicacao_id: int, utilizador_id: int, dados: dict) -> bool:
        resultado = self.sessao.execute(
            text(
                """
                UPDATE publicacoes
                SET titulo = :titulo, descricao = :descricao, localizacao =
                    CAST(ST_SetSRID(ST_MakePoint(:lon, :lat), 4326) AS geography),
                    data_avistamento = :data, atualizado_em = now()
                WHERE id = :id AND utilizador_id = :uid
                """
            ),
            {"id": publicacao_id, "uid": utilizador_id, **dados},
        )
        return resultado.rowcount == 1

    def apagar(self, publicacao_id: int) -> bool:
        resultado = self.sessao.execute(
            text("DELETE FROM publicacoes WHERE id = :id"), {"id": publicacao_id}
        )
        return resultado.rowcount == 1

    def autoriza(self, publicacao_id: int, utilizador_id: int) -> bool:
        return self.sessao.execute(
            text("SELECT 1 FROM publicacoes WHERE id = :id AND utilizador_id = :uid"),
            {"id": publicacao_id, "uid": utilizador_id},
        ).first() is not None
