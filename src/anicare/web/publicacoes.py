from datetime import datetime
from urllib.parse import urlparse
from uuid import UUID

from flask import (
    Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for,
)
from flask_login import current_user, login_required

from anicare.database import sessao
from anicare.erros import ErroNegocio
from anicare.services.comentario_service import ComentarioService
from anicare.services.adocao_service import AdocaoService
from anicare.services.publicacao_service import PublicacaoService
from anicare.services.voto_service import VotoService
from anicare.repositories.voto_repository import VotoRepository

bp = Blueprint("publicacoes", __name__, url_prefix="/publicacoes")

PORTES = [("pequeno", "Pequeno"), ("medio", "Médio"), ("grande", "Grande")]
SEXOS = [("desconhecido", "Não sei"), ("macho", "Macho"), ("femea", "Fêmea")]


def _converter(valor, tipo, mensagem: str):
    try:
        return tipo(valor)
    except (TypeError, ValueError):
        raise ErroNegocio(mensagem) from None


def _opcional_int(valor, mensagem: str):
    valor = (valor or "").strip()
    return _converter(valor, int, mensagem) if valor else None


def _pedido_ajax() -> bool:
    return request.headers.get("X-Requested-With") == "XMLHttpRequest"


def _formulario(form, estado: int = 200):
    with sessao() as s:
        especies = PublicacaoService.com_sessao(s).listar_especies()
    agora = datetime.now().strftime("%Y-%m-%dT%H:%M")
    return (
        render_template(
            "publicacoes/formulario.html",
            form=form, especies=especies, portes=PORTES, sexos=SEXOS, agora=agora,
        ),
        estado,
    )


def _id_interno(public_id: str) -> int:
    try:
        public_id = str(UUID(public_id))
    except ValueError:
        abort(404)
    with sessao() as s:
        publicacao_id = PublicacaoService.com_sessao(s).publicacoes.obter_id_por_public_id(public_id)
    if publicacao_id is None:
        abort(404)
    return publicacao_id


def _public_id_from_link(valor: str) -> str:
    valor = (valor or "").strip()
    if "/" in valor:
        valor = urlparse(valor).path.rstrip("/").split("/")[-1]
    return valor


@bp.get("/<public_id>")
def detalhe(public_id: str):
    publicacao_id = _id_interno(public_id)
    paginas = {
        "pins": request.args.get("pins", default=1, type=int),
        "adocao_revisao": request.args.get("adocao_revisao", default=1, type=int),
        "adocao_confirmado": request.args.get("adocao_confirmado", default=1, type=int),
    }
    with sessao() as s:
        publicacao = PublicacaoService.com_sessao(s).obter_detalhe(
            publicacao_id, paginas=paginas
        )
        if publicacao:
            publicacao["voto_utilizador"] = (
                VotoRepository(s).obter("publicacao", current_user.id, publicacao_id)
                if current_user.is_authenticated else None
            )
        comentarios = (
            ComentarioService.com_sessao(s).listar(
                publicacao_id, current_user.id if current_user.is_authenticated else None
            )
            if publicacao else []
        )
    if publicacao is None:
        abort(404)
    return render_template("publicacoes/detalhe.html", p=publicacao, comentarios=comentarios)


@bp.route("/nova", methods=["GET", "POST"])
@login_required
def nova():
    if request.method == "GET":
        return _formulario({})

    form = request.form
    try:
        dados = {
            "animal_id": _opcional_int(form.get("animal_id"), "Animal inválido."),
            "especie_id": _opcional_int(form.get("especie_id"), "Espécie inválida."),
            "cor": form.get("cor"),
            "porte": form.get("porte"),
            "sexo": form.get("sexo"),
            "nome": form.get("nome"),
            "idade_aproximada": form.get("idade_aproximada"),
            "estado_saude": form.get("estado_saude"),
            "titulo": form.get("titulo"),
            "descricao": form.get("descricao"),
            "latitude": _converter(form.get("latitude"), float, "Escolhe o local no mapa."),
            "longitude": _converter(form.get("longitude"), float, "Escolhe o local no mapa."),
            "data_avistamento": _converter(
                form.get("data_avistamento"), datetime.fromisoformat, "Data inválida."
            ),
        }
        with sessao() as s:
            publicacao_id = PublicacaoService.com_sessao(s).criar_avistamento(
                current_user.id, dados, request.files.get("fotografia")
            )
    except ErroNegocio as erro:
        flash(str(erro), "erro")
        return _formulario(form, 400)

    with sessao() as s:
        publicacao_public_id = PublicacaoService.com_sessao(s).publicacoes.obter_public_id(publicacao_id)
    flash("Pin adicionado.", "ok")
    return redirect(url_for("publicacoes.detalhe", public_id=publicacao_public_id))


@bp.post("/<public_id>/comentarios")
@login_required
def comentar(public_id: str):
    publicacao_id = _id_interno(public_id)
    try:
        with sessao() as s:
            ComentarioService.com_sessao(s).comentar(
                publicacao_id, current_user.id, request.form.get("texto"),
                request.files.get("fotografia"),
                _opcional_int(request.form.get("parent_id"), "Comentário inválido."),
            )
        flash("Comentário publicado.", "ok")
    except ErroNegocio as erro:
        flash(str(erro), "erro")
    return redirect(url_for("publicacoes.detalhe", public_id=public_id) + "#comentarios")


@bp.post("/<public_id>/ligacoes")
@login_required
def ligar(public_id: str):
    destino_public_id = _public_id_from_link(request.form.get("public_id"))
    origem_id = _id_interno(public_id)
    destino_id = _id_interno(destino_public_id)
    if origem_id == destino_id:
        flash("Escolhe uma publicação diferente.", "erro")
    else:
        with sessao() as s:
            PublicacaoService.com_sessao(s).publicacoes.criar_ligacao(
                origem_id, destino_id, current_user.id
            )
        flash("Pin adicionado. A comunidade pode confirmar a ligação.", "ok")
    return redirect(url_for("publicacoes.detalhe", public_id=public_id) + "#mais-avistamentos")


@bp.post("/ligacoes/<int:ligacao_id>/voto")
@login_required
def votar_ligacao(ligacao_id: int):
    try:
        valor = int(request.form.get("valor", "0"))
        if valor not in (-1, 1):
            raise ValueError
        with sessao() as s:
            PublicacaoService.com_sessao(s).publicacoes.votar_ligacao(
                ligacao_id, current_user.id, valor
            )
        flash("Voto registado.", "ok")
    except ValueError:
        flash("Voto inválido.", "erro")
    origem = request.form.get("public_id", "")
    try:
        origem = str(UUID(origem))
    except ValueError:
        return redirect(request.referrer or url_for("mapa.inicio"))
    return redirect(
        url_for("publicacoes.detalhe", public_id=origem) + "#mais-avistamentos"
    )


@bp.post("/<public_id>/adocao")
@login_required
def reportar_adocao(public_id: str):
    publicacao_id = _id_interno(public_id)
    try:
        with sessao() as s:
            AdocaoService.com_sessao(s).reportar(
                publicacao_id, current_user.id, request.form.get("tipo"),
                request.form.get("texto"),
                request.files.get("fotografia"),
            )
        flash("Confirmação de adoção ou resgate publicada.", "ok")
    except ErroNegocio as erro:
        flash(str(erro), "erro")
    return redirect(url_for("publicacoes.detalhe", public_id=public_id) + "#adocao")


@bp.post("/adocao/<int:relatorio_id>/voto")
@login_required
def votar_relatorio_adocao(relatorio_id: int):
    try:
        valor = int(request.form.get("valor", "0"))
        with sessao() as s:
            AdocaoService.com_sessao(s).votar(relatorio_id, current_user.id, valor)
        flash("Voto registado.", "ok")
    except (ValueError, ErroNegocio) as erro:
        flash(str(erro), "erro")
    if request.referrer:
        return redirect(request.referrer.split("#", 1)[0] + "#publicacao")
    return redirect(url_for("mapa.inicio"))


@bp.route("/<public_id>/editar", methods=["GET", "POST"])
@login_required
def editar(public_id: str):
    publicacao_id = _id_interno(public_id)
    with sessao() as s:
        service = PublicacaoService.com_sessao(s)
        atual = service.obter_detalhe(publicacao_id)
        if atual is None:
            abort(404)
        if atual["utilizador_id"] != current_user.id:
            abort(403)
        if request.method == "POST":
            try:
                dados = {
                    "titulo": request.form.get("titulo"),
                    "descricao": request.form.get("descricao"),
                    "animal_id": atual["animal_id"],
                    "especie_id": _opcional_int(request.form.get("especie_id"), "Espécie inválida."),
                    "cor": request.form.get("cor"),
                    "porte": request.form.get("porte"),
                    "sexo": request.form.get("sexo"),
                    "nome": request.form.get("nome"),
                    "idade_aproximada": request.form.get("idade_aproximada"),
                    "estado_saude": request.form.get("estado_saude"),
                    "latitude": atual["latitude"],
                    "longitude": atual["longitude"],
                    "data_avistamento": _converter(
                        request.form.get("data_avistamento"), datetime.fromisoformat, "Data inválida."
                    ),
                }
                service.atualizar(
                    publicacao_id, current_user.id, dados, request.files.get("fotografia")
                )
            except ErroNegocio as erro:
                flash(str(erro), "erro")
            else:
                flash("Publicação atualizada.", "ok")
                return redirect(url_for("publicacoes.detalhe", public_id=public_id))
    return render_template("publicacoes/editar.html", p=atual)


@bp.post("/<public_id>/voto")
@login_required
def votar(public_id: str):
    publicacao_id = _id_interno(public_id)
    try:
        valor = int(request.form.get("valor", "0"))
        with sessao() as s:
            votos = VotoRepository(s)
            VotoService(votos).votar_publicacao(current_user.id, publicacao_id, valor)
            pontos = votos.pontos_publicacao(publicacao_id)
            voto = votos.obter("publicacao", current_user.id, publicacao_id)
    except (ValueError, ErroNegocio) as erro:
        if _pedido_ajax():
            return jsonify(erro=str(erro)), 400
        flash(str(erro), "erro")
    else:
        if _pedido_ajax():
            return jsonify(pontos=pontos, voto=voto)
    return redirect(request.referrer or url_for("publicacoes.detalhe", public_id=public_id))


@bp.post("/<public_id>/apagar")
@login_required
def apagar(public_id: str):
    publicacao_id = _id_interno(public_id)
    if not current_user.e_admin:
        abort(403)
    with sessao() as s:
        if not PublicacaoService.com_sessao(s).publicacoes.apagar(publicacao_id):
            abort(404)
    flash("Publicação removida.", "ok")
    return redirect(url_for("mapa.inicio"))


@bp.post("/<public_id>/estado")
@login_required
def estado(public_id: str):
    if not current_user.e_admin:
        abort(403)
    if not current_user.e_admin:
        abort(403)
    publicacao_id = _id_interno(public_id)
    with sessao() as s:
        service = PublicacaoService.com_sessao(s)
        detalhe = service.obter_detalhe(publicacao_id)
        if detalhe is None:
            abort(404)
        if detalhe["utilizador_id"] != current_user.id and not current_user.e_admin:
            abort(403)
        service.atualizar_estado(detalhe["animal_id"], request.form.get("estado"))
    flash("Estado do animal atualizado.", "ok")
    return redirect(url_for("publicacoes.detalhe", public_id=public_id))


@bp.post("/comentarios/<int:comentario_id>/apagar")
@login_required
def apagar_comentario(comentario_id: int):
    if not current_user.e_admin:
        abort(403)
    with sessao() as s:
        ComentarioService.com_sessao(s).apagar(comentario_id)
    flash("Comentário removido.", "ok")
    return redirect(request.referrer or url_for("mapa.inicio"))


@bp.post("/<public_id>/comentarios/<int:comentario_id>/responder")
@login_required
def responder(public_id: str, comentario_id: int):
    publicacao_id = _id_interno(public_id)
    try:
        with sessao() as s:
            ComentarioService.com_sessao(s).comentar(
                publicacao_id, current_user.id, request.form.get("texto"),
                request.files.get("fotografia"), comentario_id,
            )
        flash("Resposta publicada.", "ok")
    except ErroNegocio as erro:
        flash(str(erro), "erro")
    return redirect(url_for("publicacoes.detalhe", public_id=public_id) + "#comentarios")


@bp.post("/comentarios/<int:comentario_id>/voto")
@login_required
def votar_comentario(comentario_id: int):
    try:
        valor = int(request.form.get("valor", "0"))
        with sessao() as s:
            votos = VotoRepository(s)
            VotoService(votos).votar_comentario(current_user.id, comentario_id, valor)
            pontos = votos.pontos_comentario(comentario_id)
            voto = votos.obter("comentario", current_user.id, comentario_id)
    except (ValueError, ErroNegocio) as erro:
        if _pedido_ajax():
            return jsonify(erro=str(erro)), 400
        flash(str(erro), "erro")
    else:
        if _pedido_ajax():
            return jsonify(pontos=pontos, voto=voto)
    return redirect(request.referrer or url_for("mapa.inicio"))
