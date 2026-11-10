"""Reset and populate the local Anicare database with development fixtures."""

from __future__ import annotations

import argparse
import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from werkzeug.security import generate_password_hash


ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")

USERS = [
    ("admin.debug", "admin.debug@example.test", "Administrador Debug"),
    ("ana.voluntaria", "ana@example.test", "Ana Voluntária"),
    ("bruno.resgate", "bruno@example.test", "Bruno Resgate"),
    ("carla.adocao", "carla@example.test", "Carla Adoção"),
    ("diogo.mapa", "diogo@example.test", "Diogo Mapa"),
    ("ines.animais", "ines@example.test", "Inês Animais"),
    ("joao.vizinho", "joao@example.test", "João Vizinho"),
    ("lara.fotografia", "lara@example.test", "Lara Fotografia"),
    ("miguel.voluntario", "miguel@example.test", "Miguel Voluntário"),
    ("noa.ajuda", "noa@example.test", "Noa Ajuda"),
    ("rui.cidade", "rui@example.test", "Rui Cidade"),
    ("sofia.pet", "sofia@example.test", "Sofia Pet"),
    ("tiago.resgate", "tiago@example.test", "Tiago Resgate"),
    ("vitoria.adota", "vitoria@example.test", "Vitória Adota"),
    ("inespectador", "inespectador@example.test", "Observador Debug"),
]

PHOTOS = [
    "fotos/6ff0c524b5634652b771b63a00222404.webp",
    "fotos/33a114039a124ec5bb1875f99e5c988d.webp",
    "fotos/252c173e2e40427491aab9a58557e6cb.webp",
    "fotos/8247e28811774eb9857f35cd59a97d52.webp",
    "fotos/d0cf6e01b18c4ce19d96dd06a63f15ae.webp",
    "fotos/da113c1606804955a84f1385d0d23178.webp",
    "fotos/ea3dc13a1e824a218ccb60121748748d.webp",
]


def insert_user(connection, role_id: int, username: str, email: str, name: str, password: str) -> int:
    user_id = connection.execute(
        text(
            """
            INSERT INTO utilizadores (role_id, username, email, password_hash)
            VALUES (:role_id, :username, :email, :password_hash)
            RETURNING id
            """
        ),
        {
            "role_id": role_id,
            "username": username,
            "email": email,
            "password_hash": generate_password_hash(password),
        },
    ).scalar_one()
    connection.execute(
        text(
            """
            INSERT INTO perfis (utilizador_id, nome_exibicao, bio)
            VALUES (:id, :name, :bio)
            """
        ),
        {"id": user_id, "name": name, "bio": f"Conta de teste para o cenário {username}."},
    )
    return user_id


def insert_animal(connection, especie_id: int, name: str, color: str, size: str, sex: str) -> int:
    return connection.execute(
        text(
            """
            INSERT INTO animais
                (especie_id, nome, cor, porte, sexo, idade_aproximada, estado_saude)
            VALUES
                (:especie_id, :name, :color, CAST(:size AS porte_animal),
                 CAST(:sex AS sexo_animal), :age, :health)
            RETURNING id
            """
        ),
        {
            "especie_id": especie_id,
            "name": name,
            "color": color,
            "size": size,
            "sex": sex,
            "age": "2 anos",
            "health": "Sem avaliação veterinária",
        },
    ).scalar_one()


def insert_post(connection, user_id: int, animal_id: int, title: str, description: str,
                latitude: float, longitude: float, days_ago: int) -> int:
    return connection.execute(
        text(
            """
            INSERT INTO publicacoes
                (utilizador_id, animal_id, titulo, descricao, localizacao, data_avistamento)
            VALUES
                (:user_id, :animal_id, :title, :description,
                 CAST(ST_SetSRID(ST_MakePoint(:longitude, :latitude), 4326) AS geography),
                 :seen_at)
            RETURNING id
            """
        ),
        {
            "user_id": user_id,
            "animal_id": animal_id,
            "title": title,
            "description": description,
            "latitude": latitude,
            "longitude": longitude,
            "seen_at": datetime.now(timezone.utc) - timedelta(days=days_ago),
        },
    ).scalar_one()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--password", default="DevAnicare2026!",
                        help="Password shared by all generated accounts.")
    args = parser.parse_args()
    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        raise SystemExit("DATABASE_URL não está definido no .env.")

    engine = create_engine(database_url)
    with engine.begin() as connection:
        connection.execute(
            text(
                """
                TRUNCATE TABLE
                    votos_relatorios_adocao, relatorios_adocao,
                    votos_ligacoes, publicacao_ligacoes,
                    votos_comentarios, comentarios,
                    votos_publicacoes, fotografias, mensagens,
                    publicacoes, animais, perfis, utilizadores,
                    bloqueios
                RESTART IDENTITY CASCADE
                """
            )
        )

        roles = {
            row.nome: row.id
            for row in connection.execute(text("SELECT id, nome FROM roles"))
        }
        users = {
            username: insert_user(
                connection, roles["administrador" if username == "admin.debug" else "utilizador"],
                username, email, name, args.password,
            )
            for username, email, name in USERS
        }

        animals = [
            insert_animal(connection, 1, "Castanho", "castanho", "medio", "macho"),
            insert_animal(connection, 1, "Branquinha", "branco", "pequeno", "femea"),
            insert_animal(connection, 2, "Tigre", "tigrado", "medio", "macho"),
            insert_animal(connection, 1, None, "preto", "grande", "desconhecido"),
            insert_animal(connection, 3, "Coelho", "cinzento", "pequeno", "desconhecido"),
            insert_animal(connection, 1, "Pintas", "malhado", "medio", "femea"),
        ]
        posts = [
            insert_post(connection, users["ana.voluntaria"], animals[0], "Cão castanho na Estrela",
                        "Visto junto ao jardim, parecia assustado mas sem ferimentos visíveis.", 38.7167, -9.1600, 16),
            insert_post(connection, users["bruno.resgate"], animals[0], "Mesmo cão junto ao Príncipe Real",
                        "Voltou a ser visto a algumas ruas de distância.", 38.7168, -9.1475, 14),
            insert_post(connection, users["carla.adocao"], animals[1], "Cadela branca perto da escola",
                        "Aceita água, mas afasta-se quando alguém se aproxima.", 38.7280, -9.1450, 5),
            insert_post(connection, users["diogo.mapa"], animals[2], "Gato tigrado no passeio",
                        "Gato aparentemente perdido junto a uma paragem.", 38.7350, -9.1500, 8),
            insert_post(connection, users["ines.animais"], animals[3], "Cão preto junto ao mercado",
                        "Precisa de avaliação e não tem coleira.", 38.7100, -9.1350, 3),
            insert_post(connection, users["joao.vizinho"], animals[4], "Coelho encontrado no parque",
                        "Está num local seguro enquanto se procura o responsável.", 38.7500, -9.1700, 2),
            insert_post(connection, users["lara.fotografia"], animals[5], "Pintas perto do rio",
                        "Animal dócil visto ao final da tarde.", 38.7050, -9.1750, 1),
            insert_post(connection, users["miguel.voluntario"], animals[0], "Nova observação do cão castanho",
                        "Observado perto da zona ribeirinha.", 38.7040, -9.1600, 1),
        ]

        for index, post_id in enumerate(posts):
            connection.execute(
                text("INSERT INTO fotografias (publicacao_id, caminho, ordem) VALUES (:post, :path, 0)"),
                {"post": post_id, "path": PHOTOS[index % len(PHOTOS)]},
            )

        connection.execute(
            text(
                """
                INSERT INTO publicacao_ligacoes (publicacao_id, ligada_id, criada_por)
                VALUES (:a, :b, :user), (:c, :d, :user), (:e, :f, :user)
                """
            ),
            {"a": posts[0], "b": posts[1], "c": posts[2], "d": posts[3],
             "e": posts[4], "f": posts[5], "user": users["admin.debug"]},
        )
        links = connection.execute(
            text("SELECT id FROM publicacao_ligacoes ORDER BY id")
        ).scalars().all()
        for link_id, voters in zip(
            links,
            [
                ["ana.voluntaria", "bruno.resgate"],
                ["carla.adocao"],
                ["diogo.mapa", "ines.animais", "joao.vizinho"],
            ],
        ):
            for username in voters:
                connection.execute(
                    text(
                        """
                        INSERT INTO votos_ligacoes (ligacao_id, utilizador_id, valor)
                        VALUES (:link, :user, 1)
                        """
                    ),
                    {"link": link_id, "user": users[username]},
                )

        reports = [
            (posts[0], "adotar", "Conheço esta zona e tenho condições para acolher o animal."),
            (posts[2], "resgatar", "Posso transportar o animal para um abrigo parceiro."),
            (posts[4], "resgatar", "Tenho contacto com uma associação que pode ajudar."),
            (posts[5], "adotar", "O animal está comigo e foi entregue a uma família responsável."),
        ]
        report_ids = []
        for post_id, report_type, description in reports:
            report_ids.append(
                connection.execute(
                    text(
                        """
                        INSERT INTO relatorios_adocao
                            (publicacao_id, utilizador_id, tipo, texto, foto_caminho)
                        VALUES (:post, :user, :type, :description, :photo)
                        RETURNING id
                        """
                    ),
                    {
                        "post": post_id,
                        "user": users["vitoria.adota" if report_type == "adotar" else "tiago.resgate"],
                        "type": report_type,
                        "description": description,
                        "photo": PHOTOS[len(report_ids) % len(PHOTOS)],
                    },
                ).scalar_one()
            )
        votes = [
            (report_ids[0], ["ana.voluntaria", "bruno.resgate"], []),
            (report_ids[1], ["carla.adocao"], []),
            (report_ids[2], ["diogo.mapa", "ines.animais"], ["joao.vizinho"]),
            (report_ids[3], [], ["rui.cidade", "sofia.pet"]),
        ]
        for report_id, confirms, disputes in votes:
            for username in confirms:
                connection.execute(
                    text("INSERT INTO votos_relatorios_adocao (relatorio_id, utilizador_id, valor) VALUES (:report, :user, 1)"),
                    {"report": report_id, "user": users[username]},
                )
            for username in disputes:
                connection.execute(
                    text("INSERT INTO votos_relatorios_adocao (relatorio_id, utilizador_id, valor) VALUES (:report, :user, -1)"),
                    {"report": report_id, "user": users[username]},
                )

        comments = [
            (posts[0], "ines.animais", "Parece ser o mesmo cão da fotografia publicada ontem."),
            (posts[0], "joao.vizinho", "Posso passar no local ao fim do dia."),
            (posts[2], "sofia.pet", "Partilhei com uma associação da zona."),
            (posts[4], "bruno.resgate", "É importante confirmar se tem chip."),
        ]
        for post_id, username, body in comments:
            connection.execute(
                text("INSERT INTO comentarios (publicacao_id, utilizador_id, texto) VALUES (:post, :user, :body)"),
                {"post": post_id, "user": users[username], "body": body},
            )

        for post_id, voter_names, value in [
            (posts[0], ["carla.adocao", "diogo.mapa"], 1),
            (posts[2], ["ana.voluntaria"], 1),
            (posts[4], ["rui.cidade"], -1),
        ]:
            for username in voter_names:
                connection.execute(
                    text("INSERT INTO votos_publicacoes (publicacao_id, utilizador_id, valor) VALUES (:post, :user, :value)"),
                    {"post": post_id, "user": users[username], "value": value},
                )

        for sender, recipient, body, read in [
            ("ana.voluntaria", "bruno.resgate", "Conseguiste confirmar o cão castanho?", False),
            ("bruno.resgate", "ana.voluntaria", "Sim, parece ser o mesmo animal.", True),
            ("carla.adocao", "vitoria.adota", "A confirmação de adoção ficou pendente.", False),
            ("admin.debug", "ana.voluntaria", "Mensagem de teste do administrador.", False),
        ]:
            connection.execute(
                text(
                    """
                    INSERT INTO mensagens
                        (remetente_id, destinatario_id, texto, lida_em)
                    VALUES (:sender, :recipient, :body, :read_at)
                    """
                ),
                {
                    "sender": users[sender],
                    "recipient": users[recipient],
                    "body": body,
                    "read_at": datetime.now(timezone.utc) if read else None,
                },
            )

    print("Base local resetada e preenchida.")
    print("Utilizadores de teste (a password é a mesma para todos):")
    for username, email, _ in USERS:
        role = "administrador" if username == "admin.debug" else "utilizador"
        print(f"- {username:<20} {email:<36} {role}")
    print(f"Password: {args.password}")


if __name__ == "__main__":
    main()
