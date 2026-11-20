// Mapa principal: apresenta os pins num mapa escuro com um painel lateral de detalhes.
(function () {
  "use strict";

  const mapa = L.map("mapa", { zoomControl: true }).setView([39.5, -8.0], 6);
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; OpenStreetMap",
  }).addTo(mapa);

  const camada = L.layerGroup().addTo(mapa);
  const camadaLigacoes = L.layerGroup().addTo(mapa);
  const formulario = document.getElementById("filtros");
  const contagem = document.getElementById("contagem");
  const painelDetalhe = document.getElementById("painel-detalhe");
  const conteudoDetalhe = document.getElementById("conteudo-detalhe");
  const painelFiltros = document.getElementById("painel-filtros");
  const parametrosPagina = new URLSearchParams(window.location.search);
  const pinInicial = parametrosPagina.get("pin");
  const animalInicial = parametrosPagina.get("animal");
  let temporizadorPesquisa = null;
  let pedidoAtual = 0;
  let dadosCache = null;
  let pinInicialAplicado = false;

  function tempoRelativo(data) {
    const segundos = Math.max(0, Math.floor((Date.now() - new Date(data).getTime()) / 1000));
    if (segundos < 60) return "agora";
    const minutos = Math.floor(segundos / 60);
    if (minutos < 60) return "há " + minutos + " minuto" + (minutos === 1 ? "" : "s");
    const horas = Math.floor(minutos / 60);
    if (horas < 24) return "há " + horas + " hora" + (horas === 1 ? "" : "s");
    const dias = Math.floor(horas / 24);
    return "há " + dias + " dia" + (dias === 1 ? "" : "s");
  }

  function nomeEstado(estado) {
    return {
      avistado: "Avistado",
      resgatado: "Resgatado",
      adotado: "Adotado",
      pendente: "Pendente",
    }[estado] || estado;
  }

  function classeEstado(estado, agrupado) {
    if (agrupado) return " agrupado";
    if (estado === "resgatado" || estado === "adotado") return " seguro";
    if (estado === "avistado") return " avistado";
    return "";
  }

  function fecharDetalhe() {
    painelDetalhe.classList.remove("aberto");
    painelDetalhe.setAttribute("aria-hidden", "true");
  }

  function mostrarDetalhe(p) {
    painelDrawer.classList.remove("aberto");
    painelDrawer.setAttribute("aria-hidden", "true");
    drawerAlertas.hidden = true;
    drawerConteudo.hidden = true;
    drawerConteudo.replaceChildren();
    conteudoDetalhe.replaceChildren();

    if (p.foto) {
      const imagem = document.createElement("img");
      imagem.className = "detalhe-imagem";
      imagem.src = "/media/" + p.foto;
      imagem.alt = "Fotografia de " + p.titulo;
      conteudoDetalhe.appendChild(imagem);
    } else {
      const semImagem = document.createElement("div");
      semImagem.className = "detalhe-sem-imagem";
      semImagem.textContent = "Sem fotografia";
      conteudoDetalhe.appendChild(semImagem);
    }

    const cabecalho = document.createElement("div");
    cabecalho.className = "detalhe-cabecalho";
    const titulo = document.createElement("h2");
    titulo.textContent = p.titulo;
    const meta = document.createElement("p");
    meta.className = "meta";
    meta.textContent = "Reportado " + tempoRelativo(p.data) + " · " + nomeEstado(p.estado);
    cabecalho.append(titulo, meta);
    conteudoDetalhe.appendChild(cabecalho);

    if (p.autor) {
      const autor = document.createElement("p");
      autor.className = "meta";
      autor.textContent = "Por @" + p.autor;
      conteudoDetalhe.appendChild(autor);
    }

    const ficha = document.createElement("dl");
    ficha.className = "detalhe-ficha";
    [
      ["Espécie", p.especie || "Não indicada"],
      ["Cor", p.cor || "Não indicada"],
      ["Porte", p.porte || "Não indicado"],
      ["Situação", nomeEstado(p.estado)],
    ].forEach(function (item) {
      const bloco = document.createElement("div");
      const termo = document.createElement("dt");
      termo.textContent = item[0];
      const descricao = document.createElement("dd");
      descricao.textContent = item[1];
      bloco.append(termo, descricao);
      ficha.appendChild(bloco);
    });
    conteudoDetalhe.appendChild(ficha);

    const acoes = document.createElement("div");
    acoes.className = "detalhe-acoes";
    const detalhes = document.createElement("a");
    detalhes.href = "/publicacoes/" + encodeURIComponent(p.public_id);
    detalhes.textContent = "Ver detalhes";
    const mapaLink = document.createElement("a");
    mapaLink.href = "?pin=" + encodeURIComponent(p.public_id);
    mapaLink.textContent = "Centrar pin";
    mapaLink.addEventListener("click", function (evento) {
      evento.preventDefault();
      const feature = dadosCache && dadosCache.features.find(function (item) {
        return String(item.properties.public_id) === String(p.public_id);
      });
      if (feature) {
        const [lon, lat] = feature.geometry.coordinates;
        const centroAtual = mapa.getCenter();
        if (Math.abs(centroAtual.lat - lat) > 0.000001 ||
            Math.abs(centroAtual.lng - lon) > 0.000001 ||
            mapa.getZoom() < 16) {
          mapa.setView([lat, lon], Math.max(mapa.getZoom(), 16));
        }
      }
      painelDetalhe.classList.add("aberto");
      painelDetalhe.setAttribute("aria-hidden", "false");
    });
    acoes.append(detalhes, mapaLink);
    conteudoDetalhe.appendChild(acoes);

    painelDetalhe.classList.add("aberto");
    painelDetalhe.setAttribute("aria-hidden", "false");
  }

  async function carregar() {
    const pedido = ++pedidoAtual;
    const params = new URLSearchParams(new FormData(formulario));
    for (const [chave, valor] of Array.from(params)) {
      if (!valor) params.delete(chave);
    }
    contagem.textContent = "A atualizar...";
    let resposta;
    try {
      resposta = await fetch("/api/pins?" + params.toString());
    } catch (erro) {
      if (pedido !== pedidoAtual) return;
      contagem.textContent = "Não foi possível carregar os animais.";
      return;
    }
    if (pedido !== pedidoAtual) return;
    if (!resposta.ok) {
      contagem.textContent = "Não foi possível carregar os animais.";
      return;
    }
    const dados = await resposta.json();
    if (pedido !== pedidoAtual) return;
    dadosCache = dados;
    renderizarZona();
  }

  function renderizarZona() {
    if (!dadosCache) return;
    const limites = mapa.getBounds();
    const dadosVisiveis = {
      type: "FeatureCollection",
      features: dadosCache.features.filter(function (feature) {
        const [lon, lat] = feature.geometry.coordinates;
        return limites.contains(L.latLng(lat, lon));
      }),
      links: dadosCache.links || [],
    };
    camada.clearLayers();
    camadaLigacoes.clearLayers();

    L.geoJSON(dadosVisiveis, {
      pointToLayer: function (feature, latlng) {
        const p = feature.properties;
        const classe = "pin-mapa" + classeEstado(p.estado, p.agrupado);
        const icone = L.divIcon({
          className: "",
          html: '<div class="' + classe + '" aria-hidden="true"><span>●</span></div>',
          iconSize: [30, 30],
          iconAnchor: [15, 30],
        });
        return L.marker(latlng, { icon: icone });
      },
      onEachFeature: function (feature, marcador) {
        marcador.on("click", function () { mostrarDetalhe(feature.properties); });
      },
    }).addTo(camada);

    const pinsVisiveis = new Set(dadosVisiveis.features.map(function (feature) {
      return feature.properties.public_id;
    }));
    for (const ligacao of (dadosVisiveis.links || [])) {
      if (!pinsVisiveis.has(ligacao.public_id_a) || !pinsVisiveis.has(ligacao.public_id_b)) continue;
      L.polyline([
        [ligacao.latitude_a, ligacao.longitude_a],
        [ligacao.latitude_b, ligacao.longitude_b],
      ], {
        color: ligacao.estado === "valida" ? "#63c5a7" : "#e3b45d",
        weight: ligacao.estado === "valida" ? 3 : 2,
        dashArray: ligacao.estado === "valida" ? null : "7 7",
        opacity: 0.8,
      }).addTo(camadaLigacoes);
    }

    const n = dadosVisiveis.features.length;
    contagem.textContent = n === 1 ? "1 animal encontrado" : n + " animais encontrados";
    if (!pinInicialAplicado && (pinInicial || animalInicial)) {
      const feature = dadosCache.features.find(function (item) {
        return (pinInicial && String(item.properties.public_id) === pinInicial) ||
          (animalInicial && String(item.properties.animal_id) === animalInicial);
      });
      if (feature) {
        const [lon, lat] = feature.geometry.coordinates;
        mapa.setView([lat, lon], 16);
        mostrarDetalhe(feature.properties);
        pinInicialAplicado = true;
      }
    }
  }

  formulario.addEventListener("change", carregar);
  document.getElementById("pesquisa-mapa").addEventListener("input", function () {
    window.clearTimeout(temporizadorPesquisa);
    temporizadorPesquisa = window.setTimeout(carregar, 350);
  });
  formulario.addEventListener("submit", function (evento) {
    evento.preventDefault();
    carregar();
  });
  formulario.addEventListener("reset", function () {
    window.setTimeout(carregar, 0);
  });
  mapa.on("moveend zoomend", function () {
    renderizarZona();
  });
  document.getElementById("fechar-detalhe").addEventListener("click", fecharDetalhe);
  const botaoAbrirFiltros = document.getElementById("abrir-filtros");
  if (window.matchMedia("(max-width: 600px)").matches) {
    painelFiltros.classList.add("fechado");
    botaoAbrirFiltros.setAttribute("aria-expanded", "false");
  } else {
    painelFiltros.classList.add("aberto");
    botaoAbrirFiltros.setAttribute("aria-expanded", "true");
  }
  botaoAbrirFiltros.addEventListener("click", function () {
    const aberto = painelFiltros.classList.contains("aberto");
    if (aberto) {
      painelFiltros.classList.remove("aberto");
      painelFiltros.classList.add("fechado");
      botaoAbrirFiltros.setAttribute("aria-expanded", "false");
    } else {
      painelFiltros.classList.remove("fechado");
      painelFiltros.classList.add("aberto");
      botaoAbrirFiltros.setAttribute("aria-expanded", "true");
    }
  });
  document.getElementById("fechar-filtros").addEventListener("click", function () {
    painelFiltros.classList.remove("aberto");
    painelFiltros.classList.add("fechado");
    botaoAbrirFiltros.setAttribute("aria-expanded", "false");
  });
  const painelDrawer = document.getElementById("painel-drawer");
  const drawerTitulo = document.getElementById("drawer-titulo");
  const drawerAlertas = document.getElementById("drawer-alertas");
  const drawerConteudo = document.getElementById("drawer-conteudo");
  let drawerRequest = 0;

  function abrirDrawer(titulo, url) {
    const requestAtual = ++drawerRequest;
    fecharDetalhe();
    drawerTitulo.textContent = titulo;
    drawerAlertas.hidden = true;
    drawerConteudo.hidden = false;
    drawerConteudo.textContent = "A carregar...";
    painelDrawer.classList.add("aberto");
    painelDrawer.setAttribute("aria-hidden", "false");
    fetch(url, { credentials: "same-origin", headers: { "X-Requested-With": "XMLHttpRequest" } })
      .then(function (resposta) {
        if (!resposta.ok) throw new Error("Não foi possível abrir este painel.");
        return resposta.text();
      })
      .then(function (html) {
        if (requestAtual !== drawerRequest || !painelDrawer.classList.contains("aberto")) return;
        const documento = new DOMParser().parseFromString(html, "text/html");
        const conteudo = documento.querySelector("main");
        drawerConteudo.replaceChildren();
        if (conteudo) {
          while (conteudo.firstChild) drawerConteudo.appendChild(conteudo.firstChild);
        } else {
          drawerConteudo.textContent = "Não foi possível carregar este painel.";
        }
      })
      .catch(function () {
        drawerConteudo.textContent = "Não foi possível carregar este painel.";
      });
  }

  function fecharDrawer() {
    drawerRequest++;
    painelDrawer.classList.remove("aberto");
    painelDrawer.setAttribute("aria-hidden", "true");
    drawerAlertas.hidden = true;
    drawerConteudo.hidden = true;
    drawerConteudo.replaceChildren();
  }

  document.getElementById("fechar-drawer").addEventListener("click", fecharDrawer);
  ["abrir-perfil", "abrir-mensagens"].forEach(function (id) {
    const botao = document.getElementById(id);
    if (!botao) return;
    botao.addEventListener("click", function () {
      const url = botao.dataset.url;
      if (url) {
        abrirDrawer(
          id === "abrir-mensagens" ? "Mensagens" : "Perfil",
          url
        );
      }
    });
  });
  const botaoAlertas = document.getElementById("abrir-alertas");
  if (botaoAlertas) {
    botaoAlertas.addEventListener("click", function () {
      fecharDetalhe();
      drawerTitulo.textContent = "Notificações";
      drawerConteudo.hidden = true;
      drawerConteudo.replaceChildren();
      drawerAlertas.hidden = false;
      painelDrawer.classList.add("aberto");
      painelDrawer.setAttribute("aria-hidden", "false");
    });
  }
  document.querySelectorAll(".alerta-drawer").forEach(function (botao) {
    botao.addEventListener("click", function () {
      abrirDrawer("Mensagens", botao.dataset.url);
    });
  });
  document.getElementById("ir-localizacao").addEventListener("click", function () {
    if (!navigator.geolocation) return;
    navigator.geolocation.getCurrentPosition(function (posicao) {
      mapa.setView([posicao.coords.latitude, posicao.coords.longitude], 14);
    });
  });
  carregar();
})();
