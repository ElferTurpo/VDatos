// Animación de las tarjetas y resaltado de barras y puntos al pasar el cursor.
window.dash_clientside = window.dash_clientside || {};
const _previo = {};
const _formato = (id, v) => id === "k-pob"
  ? Math.round(v).toLocaleString("en-US") : (v * 100).toFixed(2) + "%";

window.dash_clientside.tablero = {
  animar: function (datos) {
    if (!datos) return window.dash_clientside.no_update;
    const quieto = matchMedia("(prefers-reduced-motion: reduce)").matches;
    Object.entries(datos).forEach(([id, fin]) => {
      const caja = document.getElementById(id), barra = document.getElementById(id + "-barra");
      if (barra) barra.style.width = Math.min(fin * 100, 100) + "%";
      if (!caja) return;
      const actual = _previo[id] || { valor: 0 };
      cancelAnimationFrame(actual.cuadro);
      clearTimeout(actual.reloj);
      const ini = actual.valor, t0 = performance.now(), dura = quieto ? 0 : 700;
      const paso = (t) => {
        const k = dura ? Math.min(Math.max((t - t0) / dura, 0), 1) : 1;
        const v = k === 1 ? fin : ini + (fin - ini) * (1 - Math.pow(1 - k, 3));
        caja.textContent = _formato(id, v);
        _previo[id] = { valor: v, reloj, cuadro: k < 1 ? requestAnimationFrame(paso) : 0 };
      };
      // Respaldo: si el equipo va lento o la pestaña está oculta, el valor final se escribe igual.
      const reloj = setTimeout(() => {
        cancelAnimationFrame((_previo[id] || {}).cuadro);
        caja.textContent = _formato(id, fin);
        _previo[id] = { valor: fin };
      }, dura + 100);
      paso(t0);
    });
    return window.dash_clientside.no_update;
  }
};

// Al pasar el cursor, la barra o el punto señalado se ilumina.
setInterval(() => document.querySelectorAll(".js-plotly-plot").forEach((g) => {
  if (g._resaltado || !g.on || g.closest("#g-mapa")) return;
  g._resaltado = true;
  const quitar = () => g.querySelectorAll(".encima").forEach((e) => e.classList.remove("encima"));
  g.on("plotly_hover", (ev) => {
    quitar();
    ev.points.forEach((p) => {
      const tipo = p.data.type === "bar" ? ".trace.bars" : ".trace.scatter";
      const mismas = g.data.filter((d, i) => i < p.curveNumber && d.type === p.data.type).length;
      const traza = g.querySelectorAll(tipo)[mismas];
      const punto = traza && traza.querySelectorAll(".point")[p.pointNumber];
      if (punto) punto.classList.add("encima");
    });
  });
  g.on("plotly_unhover", quitar);
}), 800);
