"""Tablero de Pobreza e Indicadores - ENAHO 2025 (versión Python del informe VDatos.pbix).

Ejecutar:  python app.py      y abrir  http://127.0.0.1:8050
"""
import json
import os
import socket
from math import asinh, log2, pi, radians, tan
from pathlib import Path

import plotly.graph_objects as go
from dash import ClientsideFunction, Dash, Input, Output, State, ctx, dcc, html, no_update

import medidas as m

# ---------- Colores del tema "Azul Ejecutivo" del .pbix ----------
AZUL, AZUL_OSCURO = "#168BFA", "#172B9B"
TINTA, TINTA_2, REJILLA = "#243247", "#52647A", "#E8EEF5"
ESCALA_MAPA = [[0, "#414fb1"], [1, "#e669b9"]]

DEPARTAMENTO_INICIAL = ["ANCASH"]  # el filtro con el que se guardó el .pbix; usa [] para todo el Perú

MAPAS = Path(__file__).parent / "mapas"
GEO = {"dep": json.loads((MAPAS / "departamentos.geojson").read_text("utf-8")),
       "prov": json.loads((MAPAS / "provincias.geojson").read_text("utf-8"))}
CLAVE_GEO = {"dep": "FIRST_IDDP", "prov": "FIRST_IDPR"}


def _caja(geometria):
    """Límites (oeste, este, sur, norte) de una geometría, para hacer zoom."""
    poligonos = [geometria["coordinates"]] if geometria["type"] == "Polygon" else geometria["coordinates"]
    puntos = [q for pol in poligonos for q in pol[0]]
    xs, ys = [q[0] for q in puntos], [q[1] for q in puntos]
    return min(xs), max(xs), min(ys), max(ys)


CAJAS = {n: {f["properties"][CLAVE_GEO[n]]: _caja(f["geometry"]) for f in GEO[n]["features"]} for n in GEO}

RANGO_NACIONAL = {n: m.por_territorio(m.HOGARES, m.PERSONAS, n)["pobreza"] for n in GEO}
NOMBRES = {**dict(zip(m.HOGARES["cod_dep"], m.HOGARES["NOMBDEP"])),
           **dict(zip(m.HOGARES["cod_prov"], m.HOGARES["NOMBPROV"]))}
CODIGO_PROVINCIA = {NOMBRES[c]: c for c in NOMBRES if isinstance(c, str) and len(c) == 4}
AMARILLO = "#FFD400"  # perímetro del departamento

# ---------- Diseño común ----------
def base(titulo, **extra):
    diseno = dict(title=dict(text=titulo, x=0.5, xanchor="center", y=0.95, yref="container", yanchor="top", font=dict(size=14, color=AZUL_OSCURO, weight=600)),
                  font=dict(family="Segoe UI, sans-serif", size=12, color=TINTA_2),
                  paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
                  margin=dict(l=10, r=16, t=44, b=10), hoverlabel=dict(bgcolor="white", font_color=TINTA),
                  legend=dict(orientation="h", y=1.0, yanchor="bottom", x=0.5, xanchor="center"),
                  barcornerradius=4, separators=".,")
    diseno.update(extra)
    return diseno


def opacidad(categorias, elegida):
    return [1 if elegida in (None, c) else 0.3 for c in categorias]


def vacio(titulo):
    return go.Figure(layout=base(titulo, xaxis_visible=False, yaxis_visible=False, annotations=[
        dict(text="Sin datos para estos filtros", showarrow=False, x=0.5, y=0.5, xref="paper", yref="paper")]))


# ---------- Gráficos ----------
def fig_paredes(h, elegida):
    titulo = "Distribución de Hogares según<br>Material Predominante en Paredes"
    t = m.hogares_por_pared(h)
    if t.empty:
        return vacio(titulo)
    f = go.Figure(go.Bar(y=t.index, x=t.values, orientation="h", marker_color=AZUL,
                         marker_opacity=opacidad(t.index, elegida), texttemplate="%{x:.3s}", textposition="outside",
                         cliponaxis=False, hovertemplate="%{y}<br>Total de Hogares: %{x:,.0f}<extra></extra>"))
    f.update_layout(base(titulo, margin=dict(l=10, r=50, t=60, b=10)))
    f.update_xaxes(gridcolor=REJILLA, nticks=5)
    f.update_yaxes(automargin=True, ticksuffix="  ")
    return f


def fig_nivel(p, elegida):
    titulo = "Nivel Educativo Alcanzado por la Población,<br>segmentado por Género"
    t = m.poblacion_por_nivel(p)
    if t.empty:
        return vacio(titulo)
    f = go.Figure()
    for sexo, color in (("Hombre", AZUL), ("Mujer", AZUL_OSCURO)):
        if sexo in t:
            f.add_bar(y=t.index, x=t[sexo], name=sexo, orientation="h", marker_color=color,
                      marker_line=dict(color="white", width=1), marker_opacity=opacidad(t.index, elegida),
                      hovertemplate="%{y} · " + sexo + "<br>Población: %{x:,.0f}<extra></extra>")
    f.update_layout(base(titulo, barmode="stack", margin=dict(l=10, r=16, t=86, b=10)))
    f.update_legends(traceorder="normal")
    f.update_xaxes(gridcolor=REJILLA, nticks=5)
    f.update_yaxes(automargin=True, ticksuffix="  ")  # "7. Postgrado" arriba, como en Power BI
    return f


def fig_brecha(h, elegida):
    titulo = "Brecha Económica: Ingreso vs. Gasto Promedio Anual<br>según Condición de Pobreza"
    t = m.ingreso_gasto(h)
    if t.empty:
        return vacio(titulo)
    f = go.Figure()
    for col, nombre, color in (("Ingreso Total del Hogar", "Promedio de Ingreso", AZUL),
                               ("Gasto Total del Hogar", "Promedio de Gasto", AZUL_OSCURO)):
        f.add_bar(x=t.index, y=t[col], name=nombre, marker_color=color, marker_opacity=opacidad(t.index, elegida),
                  texttemplate="%{y:.3s}", textposition="outside", cliponaxis=False,
                  hovertemplate="%{x}<br>" + nombre + ": S/ %{y:,.0f}<extra></extra>")
    f.update_layout(base(titulo, bargroupgap=0.05, margin=dict(l=10, r=16, t=100, b=10)))
    f.update_yaxes(gridcolor=REJILLA, nticks=5, automargin=True)
    return f


def fig_dispersion(t, elegida):
    titulo = "Matriz de Correlación: Analfabetismo<br>frente a Pobreza Provincial"
    if t.empty:
        return vacio(titulo)
    f = go.Figure(go.Scatter(
        x=t["analfabetismo"], y=t["pobreza"], mode="markers",
        customdata=t[["codigo", "nombre", "departamento", "poblacion"]],
        marker=dict(color=AZUL, size=t["poblacion"], sizemode="area", sizemin=4,
                    sizeref=2 * t["poblacion"].max() / 38 ** 2, line=dict(color="white", width=1),
                    opacity=[0.75 if elegida in (None, c) else 0.2 for c in t["codigo"]]),
        hovertemplate="<b>%{customdata[1]}</b> (%{customdata[2]})<br>Analfabetismo: %{x:.2%}<br>"
                      "Pobreza total: %{y:.2%}<br>Población: %{customdata[3]:,.0f}<extra></extra>"))
    f.update_layout(base(titulo, margin=dict(l=10, r=16, t=60, b=10)))
    f.update_xaxes(title="Tasa de Analfabetismo (%)", tickformat=".0%", gridcolor=REJILLA, zeroline=False)
    f.update_yaxes(title="Tasa de Pobreza Total (%)", tickformat=".0%", gridcolor=REJILLA, zeroline=False)
    if len(t) == 1:  # con un solo punto, Plotly mostraría porcentajes negativos
        f.update_xaxes(range=[0, max(2 * t["analfabetismo"].iloc[0], 0.1)])
        f.update_yaxes(range=[0, max(2 * t["pobreza"].iloc[0], 0.1)])
    return f


def fig_edad(p, elegida):
    titulo = "Ciclo de Vida Económico: Evolución del Ingreso Promedio por Rango de Edad"
    t = m.ciclo_de_vida(p)
    if t.empty:
        return vacio(titulo)
    f = go.Figure()
    f.add_bar(x=t.index, y=t["poblacion"], name="Población Total", marker_color=AZUL,
              marker_opacity=opacidad(t.index, elegida),
              hovertemplate="%{x}<br>Población Total: %{y:,.0f}<extra></extra>")
    f.add_scatter(x=t.index, y=t["ingreso"], name="Promedio de Ingreso Total del Hogar", yaxis="y2",
                  mode="lines+markers", line=dict(color=AZUL_OSCURO, width=2), marker_size=8,
                  hovertemplate="%{x}<br>Ingreso promedio: S/ %{y:,.0f}<extra></extra>")
    f.update_layout(base(titulo, margin=dict(l=10, r=10, t=66, b=10),
                         yaxis=dict(title="Población Total", gridcolor=REJILLA, nticks=5, rangemode="tozero"),
                         yaxis2=dict(title="Ingreso promedio (S/)", overlaying="y", side="right", showgrid=False,
                                     tickmode="auto", nticks=5, tickformat="~s", rangemode="tozero")))
    return f


def contorno_departamento(provincias):
    """Capas del mapa: departamento aclarado, sus provincias en línea fina y su perímetro en amarillo."""
    deps = {c[:2] for c in provincias}

    def zona(nivel):
        return {"type": "FeatureCollection", "features": [
            f for f in GEO[nivel]["features"] if f["properties"][CLAVE_GEO[nivel]][:2] in deps]}
    return [dict(sourcetype="geojson", source=zona("dep"), type="fill", color="white", opacity=0.35, below="traces"),
            dict(sourcetype="geojson", source=zona("prov"), type="line", color="white", line_width=1, below="traces"),
            dict(sourcetype="geojson", source=zona("dep"), type="line", color=AMARILLO, line_width=4)]


def fig_mapa(t, nivel, elegida, provincias=()):
    """`provincias`: códigos de las provincias elegidas; se marca el perímetro de su departamento."""
    titulo = "Incidencia de Pobreza y Brechas Socioeconómicas por " + (
        "Departamento" if nivel == "dep" else "Provincia")
    if t.empty:
        return vacio(titulo)
    # El clic pudo hacerse en el otro nivel: un departamento incluye a sus provincias y al revés.
    visible = lambda c: not elegida or c.startswith(elegida) or elegida.startswith(c)
    # El color va del mínimo al máximo visible; con un solo territorio se usa la escala nacional.
    escala = t["pobreza"] if len(t) > 1 else RANGO_NACIONAL[nivel]
    f = go.Figure(go.Choroplethmap(
        zmin=escala.min(), zmax=escala.max(),
        geojson=GEO[nivel], featureidkey="properties." + CLAVE_GEO[nivel], locations=t["codigo"], z=t["pobreza"],
        colorscale=ESCALA_MAPA, marker=dict(line=dict(color="white", width=1),
                                            opacity=[0.85 if visible(c) else 0.3 for c in t["codigo"]]),
        customdata=t[["nombre", "departamento", "extrema", "analfabetismo", "agua", "ingreso"]],
        hovertemplate="<b>%{customdata[0]}</b> (%{customdata[1]})<br>Pobreza Total: %{z:.2%}<br>"
                      "Pobreza Extrema: %{customdata[2]:.2%}<br>Analfabetismo: %{customdata[3]:.2%}<br>"
                      "Acceso a Agua: %{customdata[4]:.2%}<br>Ingreso Promedio Anual: S/ %{customdata[5]:,.0f}"
                      "<extra></extra>",
        colorbar=dict(title="Pobreza", tickformat=".0%", thickness=12, len=0.5, x=0.99, xanchor="right",
                      bgcolor="rgba(255,255,255,.85)")))
    # Con provincias elegidas se encuadra el departamento completo, para ver dónde está cada una.
    cajas = [CAJAS[nivel][c] for c in t["codigo"]] + [CAJAS["dep"][c[:2]] for c in provincias]
    o, e = min(c[0] for c in cajas), max(c[1] for c in cajas)
    s, n = min(c[2] for c in cajas), max(c[3] for c in cajas)
    mx, my = (e - o) * .06, (n - s) * .06
    # Fondo satelital como el estilo "aerial" de Power BI (necesita internet; sin él se ve solo el mapa).
    satelite = dict(sourcetype="raster", below="traces", sourceattribution="Imágenes © Esri", source=[
        "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}"])
    # Zoom que encuadra la zona visible en un panel de aprox. 800 x 480 px
    merc = lambda lat: asinh(tan(radians(lat))) / (2 * pi)
    zoom = min(log2(800 / 512 / ((e - o + 2 * mx) / 360)), log2(480 / 512 / (merc(n + my) - merc(s - my))), 9)
    f.update_layout(base(titulo, margin=dict(l=8, r=8, t=44, b=8)),
                    map=dict(style="white-bg", layers=[satelite] + (contorno_departamento(provincias) if provincias else []), center=dict(lon=(o + e) / 2, lat=(s + n) / 2),
                             zoom=zoom))
    if provincias:
        nombres = [NOMBRES[c] for c in provincias]
        texto = ", ".join(nombres[:3]) + (f" y {len(nombres) - 3} más" if len(nombres) > 3 else "")
        deps = ", ".join(sorted({NOMBRES[c[:2]] for c in provincias}))
        f.add_annotation(text=f"Provincia: <b>{texto}</b><br>Departamento: <b>{deps}</b>", x=0.012, y=0.02,
                         xref="paper", yref="paper", xanchor="left", yanchor="bottom", align="left", showarrow=False,
                         bgcolor="rgba(255,255,255,.94)", bordercolor=AMARILLO, borderwidth=3, borderpad=7,
                         font=dict(size=13, color=TINTA))
    return f


# ---------- Página ----------
valores = lambda tabla, c: sorted(tabla[c].dropna().unique())
FILTROS = {"f-dep": "NOMBDEP", "f-prov": "NOMBPROV", "f-dom": "Dominio Texto", "f-est": "Estrato Texto"}
TODAS = {f: valores(m.HOGARES if c in m.FILTROS_HOGAR else m.PERSONAS, c) for f, c in FILTROS.items()}

TEXTOS = {"select_all": "Marcar todo", "deselect_all": "Desmarcar todo", "search": "Buscar...",
          "selected_count": "{num_selected} elegidos", "clear_search": "Borrar búsqueda",
          "clear_selection": "Quitar selección", "no_options_found": "No hay opciones"}


def lista(texto, id_, vacio_, valor=None):
    return html.Div(className="filtro " + id_, children=[
        html.Div(texto, className="titulo-filtro"),
        dcc.Dropdown(id=id_, options=TODAS[id_], value=valor or [], multi=True, placeholder=vacio_, labels=TEXTOS,
                     maxHeight=340, optionHeight="auto")])


def tarjeta(texto, id_, porcentaje=True):
    return html.Div(className="tarjeta t-" + id_, children=[
        html.Div(className="dato", children=[
            html.Div(id=id_, className="valor"), html.Div(texto, className="nombre"),
            html.Div(html.Div(id=id_ + "-barra", className="relleno"), className="barra") if porcentaje else None])])


def grafico(id_, clase=""):
    return html.Div(className="panel " + clase, children=dcc.Graph(
        id=id_, responsive=True, config={"displaylogo": False, "displayModeBar": False, "scrollZoom": id_ == "g-mapa"}))


app = Dash(__name__, title="Pobreza e Indicadores - ENAHO 2025", update_title=None)
app.layout = html.Div(className="pagina", children=[
    dcc.Store(id="seleccion", data={}), dcc.Store(id="indicadores"), dcc.Store(id="animado"),
    html.Header(className="cabecera", children=[
        html.Div([html.H1("Pobreza e Indicadores Socioeconómicos del Perú"),
                  html.Div("Encuesta Nacional de Hogares (ENAHO) 2025", className="subtitulo")]),
        html.Div(id="estado", className="estado"),
        html.Button("Quitar filtros", id="limpiar")]),
    html.Div(className="filtros", children=[
        lista("DEPARTAMENTO", "f-dep", "Todos", DEPARTAMENTO_INICIAL),
        lista("PROVINCIA", "f-prov", "Todas"),
        lista("DOMINIO", "f-dom", "Todos"),
        lista("ESTRATO", "f-est", "Todos")]),
    html.Div(id="aviso"),
    html.Div(className="cuerpo", children=[
        html.Div(className="tarjetas", children=[
            tarjeta("Población Total", "k-pob", False), tarjeta("Tasa de Pobreza Total", "k-pobreza"),
            tarjeta("Tasa de Analfabetismo", "k-analf"), tarjeta("Cobertura de Agua", "k-agua")]),
        html.Div(className="panel mapa", children=[
            dcc.RadioItems(id="nivel-mapa", className="nivel", value="dep", inline=True,
                           options=[{"label": "Departamento", "value": "dep"}, {"label": "Provincia", "value": "prov"}]),
            dcc.Graph(id="g-mapa", responsive=True, config={"displaylogo": False, "scrollZoom": True,
                                                            "displayModeBar": False})]),
        grafico("g-paredes", "paredes"), grafico("g-nivel", "nivel-edu"),
        grafico("g-brecha", "brecha"), grafico("g-disp", "disp"), grafico("g-edad", "edad")])])


# ---------- Filtros coordinados ----------


def filtrar_todo(listas, seleccion, sin=None):
    """Aplica las listas de arriba y los clics en los gráficos, menos el clic llamado `sin`."""
    clics = {k: v for k, v in (seleccion or {}).items() if k != sin}
    h, p = m.filtrar({**listas, **{k: [v] for k, v in clics.items() if k not in ("mapa", "disp")}})
    for k in ("mapa", "disp"):
        if k in clics:
            col = "cod_dep" if len(clics[k]) == 2 else "cod_prov"
            h, p = h[h[col] == clics[k]], p[p[col] == clics[k]]
    return h, p


def disponibles(filtro, elegidos, seleccion):
    """Valores de un filtro que sí tienen datos, según lo elegido en los demás."""
    otros = {FILTROS[f]: v for f, v in elegidos.items() if f != filtro}
    _, p = filtrar_todo(otros, seleccion)
    return set(p[FILTROS[filtro]].dropna().unique())


def coordinar(elegidos, seleccion, cambiado=None):
    """Quita lo que se quedó sin datos. Lo último que tocó el usuario tiene prioridad."""
    quitados, final = [], {}
    if cambiado:
        # "Marcar todo" puede incluir opciones bloqueadas: se conservan solo las que tienen datos.
        validos = disponibles(cambiado, elegidos, seleccion)
        final[cambiado] = [v for v in elegidos[cambiado] if v in validos] or elegidos[cambiado]
    for f in FILTROS:
        if f != cambiado:
            validos = disponibles(f, final, {})
            final[f] = [v for v in elegidos[f] if v in validos]
            quitados += [v for v in elegidos[f] if v not in validos]
    clics = {}
    listas = {FILTROS[f]: v for f, v in final.items()}
    for k, v in (seleccion or {}).items():
        if len(filtrar_todo(listas, {**clics, k: v})[1]):
            clics[k] = v
    return final, clics, quitados


@app.callback(
    *[Output(f, "options") for f in FILTROS], *[Output(f, "value") for f in FILTROS],
    Output("seleccion", "data", allow_duplicate=True), Output("aviso", "children"),
    *[Input(f, "value") for f in FILTROS], Input("seleccion", "data"), prevent_initial_call="initial_duplicate")
def actualizar_filtros(*args):
    *listas, seleccion = args
    elegidos = {f: v or [] for f, v in zip(FILTROS, listas)}
    cambiado = ctx.triggered_id if ctx.triggered_id in FILTROS else None
    final, clics, quitados = coordinar(elegidos, seleccion, cambiado)
    opciones = []
    for f in FILTROS:
        validos = disponibles(f, final, clics)
        if f == "f-prov":    # son 196: se muestran solo las que se pueden elegir
            opciones.append([{"label": v, "value": v} for v in TODAS[f] if v in validos or v in final[f]])
        else:                # primero las disponibles; las demás quedan bloqueadas
            orden = sorted(TODAS[f], key=lambda v: v not in validos)
            opciones.append([{"label": v if v in validos else v + " (sin datos)", "value": v,
                              "disabled": v not in validos and v not in final[f]} for v in orden])
    if quitados:
        aviso = html.Div(className="aviso", children=[
            "Se quitó ", html.B(", ".join(quitados)), " porque no tiene datos en la nueva selección."])
    else:
        aviso = None
    return (*opciones, *[final[f] if final[f] != elegidos[f] else no_update for f in FILTROS],
            clics if clics != (seleccion or {}) else no_update, aviso)


@app.callback(*[Output(f, "value", allow_duplicate=True) for f in FILTROS],
              Output("seleccion", "data", allow_duplicate=True),
              Input("limpiar", "n_clicks"), prevent_initial_call=True)
def quitar_filtros(_):
    return *[[] for _ in FILTROS], {}


# Clic en una barra, punto o territorio = filtrar los demás gráficos. Otro clic en lo mismo lo quita.
CLICS = {"g-paredes": ("Material Paredes Texto", "y"), "g-nivel": ("Nivel Educativo Texto", "y"),
         "g-brecha": ("Condicion Pobreza", "x"), "g-edad": ("Rango de Edad", "x"),
         "g-disp": ("disp", "codigo"), "g-mapa": ("mapa", "location")}


@app.callback(Output("seleccion", "data"), *[Output(g, "clickData") for g in CLICS],
              *[Input(g, "clickData") for g in CLICS], State("seleccion", "data"),
              prevent_initial_call=True)
def guardar_clic(*args):
    seleccion, origen = dict(args[-1] or {}), ctx.triggered_id
    limpio = [None] * len(CLICS)
    clic = args[list(CLICS).index(origen)] if origen in CLICS else None
    if not clic:
        return (no_update,) * (1 + len(CLICS))
    clave, campo = CLICS[origen]
    punto = clic["points"][0]
    valor = punto["customdata"][0] if campo == "codigo" else punto[campo]
    if seleccion.get(clave) == valor:
        seleccion.pop(clave)
    else:
        seleccion[clave] = valor
    return seleccion, *limpio


@app.callback(Output("nivel-mapa", "value"), Input("f-prov", "value"), Input("seleccion", "data"),
              prevent_initial_call=True)
def mostrar_provincias(prov, seleccion):
    """Al elegir una provincia el mapa pasa solo a la vista por provincia; al quitarla, vuelve."""
    if ctx.triggered_id == "f-prov":
        return "prov" if prov else "dep"
    return "prov" if "disp" in (seleccion or {}) else no_update


def etiquetas(listas, seleccion):
    """Resumen de los filtros activos que se ve en la cabecera."""
    textos = []
    for v in listas.values():
        if v:
            textos.append(v[0] if len(v) == 1 else f"{v[0]} +{len(v) - 1}")
    textos += [NOMBRES.get(v, v) if k in ("mapa", "disp") else v for k, v in seleccion.items()]
    return [html.Span(t, className="etiqueta") for t in textos or ["Todo el Perú"]]


@app.callback(
    Output("indicadores", "data"), Output("estado", "children"), Output("g-paredes", "figure"), Output("g-nivel", "figure"),
    Output("g-brecha", "figure"), Output("g-disp", "figure"), Output("g-edad", "figure"), Output("g-mapa", "figure"),
    Input("f-dep", "value"), Input("f-prov", "value"), Input("f-dom", "value"), Input("f-est", "value"),
    Input("seleccion", "data"), Input("nivel-mapa", "value"))
def actualizar(dep, prov, dom, est, seleccion, nivel):
    seleccion = seleccion or {}
    listas = {"NOMBDEP": dep, "NOMBPROV": prov, "Dominio Texto": dom, "Estrato Texto": est}

    datos = lambda sin=None: filtrar_todo(listas, seleccion, sin)  # cada gráfico ignora su propio clic
    h, p = todo = datos()
    de = lambda clave: datos(clave) if clave in seleccion else todo
    g = seleccion.get
    provincias = {CODIGO_PROVINCIA[v] for v in prov or []}
    provincias |= {g(k) for k in ("mapa", "disp") if len(g(k) or "") == 4}
    indicadores = {"k-pob": m.poblacion_total(p), "k-pobreza": m.tasa_pobreza(h),
                   "k-analf": m.tasa_analfabetismo(p), "k-agua": m.cobertura_agua(h)}
    return (indicadores, etiquetas(listas, seleccion),
            fig_paredes(de("Material Paredes Texto")[0], g("Material Paredes Texto")),
            fig_nivel(de("Nivel Educativo Texto")[1], g("Nivel Educativo Texto")),
            fig_brecha(de("Condicion Pobreza")[0], g("Condicion Pobreza")),
            fig_dispersion(m.por_territorio(*de("disp"), "prov"), g("disp")),
            fig_edad(de("Rango de Edad")[1], g("Rango de Edad")),
            fig_mapa(m.por_territorio(*de("mapa"), nivel), nivel, g("mapa"),
                     sorted(provincias)))


# Los números de las tarjetas suben o bajan con animación (assets/dinamico.js)
app.clientside_callback(ClientsideFunction("tablero", "animar"), Output("animado", "data"), Input("indicadores", "data"))


if __name__ == "__main__":
    puerto = int(os.environ.get("PUERTO", 8050))
    # Windows deja abrir dos servidores en el mismo puerto y se mezclarían versiones: mejor avisar.
    with socket.socket() as prueba:
        prueba.settimeout(1)
        if prueba.connect_ex(("127.0.0.1", puerto)) == 0:
            raise SystemExit(f"\n  El puerto {puerto} ya está en uso: cierra el otro tablero (Ctrl+C en su "
                             "terminal) y vuelve a ejecutar.\n")
    print(f"\n  Tablero listo: abre http://127.0.0.1:{puerto}  (Ctrl+C para cerrar)\n")
    app.run(host="127.0.0.1", port=puerto, debug=False)
