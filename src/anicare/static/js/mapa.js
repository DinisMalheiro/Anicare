// Mapa principal: mostra um pin por animal (último avistamento) e respeita os filtros.
(function () {
  "use strict";

  const mapa = L.map("mapa").setView([39.5, -8.0], 6); // centro de Portugal
  L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
    maxZoom: 19,
    attribution: "&copy; contribuidores do OpenStreetMap",
  }).addTo(mapa);

  const camada = L.layerGroup().addTo(mapa);
  const camadaLigacoes = L.layerGroup().addTo(mapa);
  const formulario = document.getElementById("filtros");
  const contagem = document.getElementById("contagem");
  const parametrosPagina = new URLSearchParams(window.location.search);
  const pinInicial = parametrosPagina.get("pin");
  const animalInicial = parametrosPagina.get("animal");
  let primeiraVez = true;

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

  // O popup é construído com textContent (nunca innerHTML): os títulos vêm dos utilizadores.
  function criarPopup(p) {
    const caixa = document.createElement("div");
    caixa.className = "popup-pin";

    if (p.foto) {
      const img = document.createElement("img");
      img.src = "/media/" + p.foto;
      img.alt = "Fotografia do animal";
      caixa.appendChild(img);
    } else {
      const semImagem = document.createElement("div");
      semImagem.className = "imagem-vazia popup-imagem-vazia";
      semImagem.textContent = "Sem imagem";
      caixa.appendChild(semImagem);
    }
    const titulo = document.createElement("strong");
    titulo.textContent = p.titulo;
    caixa.appendChild(titulo);

    const autor = document.createElement("a");
    const nomeAutor = p.autor || "utilizador";
    const usernameAutor = p.autor_username || nomeAutor;
    autor.href = "/perfis/" + encodeURIComponent(usernameAutor);
    autor.textContent = "@" + nomeAutor;
    const avatar = document.createElement("img");
    avatar.src = "/perfis/" + encodeURIComponent(usernameAutor) + "/avatar";
    avatar.alt = "Avatar de @" + nomeAutor;
    avatar.className = "avatar-pin";
    caixa.appendChild(avatar);
    caixa.appendChild(autor);

    const linhas = [
      [p.especie, p.cor, p.porte].filter(Boolean).join(" · "),
      "Estado: " + nomeEstado(p.estado),
      tempoRelativo(p.data),
    ];
    for (const texto of linhas) {
      const par = document.createElement("p");
      par.textContent = texto;
      caixa.appendChild(par);
    }
    const ligacao = document.createElement("a");
    ligacao.href = "/publicacoes/" + p.public_id;
    ligacao.textContent = "Ver publicação";
    caixa.appendChild(ligacao);
    return caixa;
  }

  async function carregar() {
    const params = new URLSearchParams(new FormData(formulario));
    for (const [chave, valor] of Array.from(params)) {
      if (!valor) params.delete(chave);
    }
    const resposta = await fetch("/api/pins?" + params.toString());
    if (!resposta.ok) {
      contagem.textContent = "Não foi possível carregar os animais.";
      return;
    }
    const dados = await resposta.json();
    camada.clearLayers();
    camadaLigacoes.clearLayers();
    const geojson = L.geoJSON(dados, {
      pointToLayer: (feature, latlng) => L.circleMarker(latlng, {
        radius: feature.properties.agrupado ? 9 : 7,
        color: feature.properties.agrupado ? "#7a3e9d" : "#1f4e79",
        fillColor: feature.properties.agrupado ? "#b777d1" : "#4f91c1",
        fillOpacity: 0.9,
        weight: 2,
      }),
      onEachFeature: (feature, marcador) =>
        marcador.bindPopup(criarPopup(feature.properties)),
    }).addTo(camada);
    const pinsVisiveis = new Set(
      dados.features.map((feature) => feature.properties.public_id)
    );
    for (const ligacao of (dados.links || [])) {
      if (!pinsVisiveis.has(ligacao.public_id_a) ||
          !pinsVisiveis.has(ligacao.public_id_b)) {
        continue;
      }
      const linha = L.polyline([
        [ligacao.latitude_a, ligacao.longitude_a],
        [ligacao.latitude_b, ligacao.longitude_b],
      ], {
        color: ligacao.estado === "valida" ? "#1f7a4d" : "#9b7a16",
        weight: ligacao.estado === "valida" ? 4 : 2,
        dashArray: ligacao.estado === "valida" ? null : "7 7",
        opacity: 0.8,
      });
      linha.bindTooltip(
        ligacao.estado === "valida" ? "Ligação confirmada" : "Ligação pendente"
      );
      linha.addTo(camadaLigacoes);
    }

    const n = dados.features.length;
    contagem.textContent = n === 1 ? "1 animal" : n + " animais";
    if (primeiraVez && n > 0) {
      mapa.fitBounds(geojson.getBounds(), { maxZoom: 14, padding: [30, 30] });
    }
    if (pinInicial || animalInicial) {
      const feature = dados.features.find((item) =>
        (pinInicial && String(item.properties.public_id) === pinInicial) ||
        (animalInicial && String(item.properties.animal_id) === animalInicial)
      );
      if (feature) {
        const [lon, lat] = feature.geometry.coordinates;
        mapa.setView([lat, lon], 16);
        geojson.eachLayer((layer) => {
          if (layer.feature &&
              ((pinInicial && String(layer.feature.properties.public_id) === pinInicial) ||
               (animalInicial && String(layer.feature.properties.animal_id) === animalInicial))) {
            layer.openPopup();
          }
        });
      }
    }
    primeiraVez = false;
  }

  formulario.addEventListener("change", carregar);
  formulario.addEventListener("reset", function () {
    window.setTimeout(carregar, 0);
  });
  carregar();
})();
