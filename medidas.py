"""Modelo de datos: relaciones, filtros y medidas DAX traducidas a pandas."""
from pathlib import Path

import numpy as np
import pandas as pd

DATOS = Path(__file__).parent / "datos"


def _tabla(nombre, columnas):
    return pd.read_parquet(DATOS / f"{nombre}.parquet", columns=columnas)


def _cargar():
    """Une las tablas por sus relaciones: una tabla de hogares y otra de personas."""
    h100 = _tabla("Enaho01-2025-100", ["ID_Hogar", "Material Paredes Texto", "Fuente de Agua", "Factor Expansion"])
    suma = _tabla("Sumaria-2025", ["ID_Hogar", "UBIGEO", "Miembros del Hogar", "Ingreso Total del Hogar",
                                   "Gasto Total del Hogar", "Nivel de Pobreza", "Condicion Pobreza",
                                   "Factor Hogares"])
    geo = _tabla("Ubigeo_Geografia", ["IDDIST", "NOMBDEP", "NOMBPROV"])
    p200 = _tabla("Enaho01-2025-200", ["ID_Hogar", "ID_Persona", "CODPERSO", "Sexo Texto", "Rango de Edad",
                                       "Dominio Texto", "Estrato Texto", "Factor Personas"])
    p300 = _tabla("Enaho01A-2025-300", ["ID_Persona", "Nivel Educativo Texto", "Sabe Leer y Escribir",
                                        "Factor Educacion"])

    suma["en_sumaria"] = True
    hogares = (h100.merge(suma, on="ID_Hogar", how="left", validate="1:1")
                   .merge(geo, left_on="UBIGEO", right_on="IDDIST", how="left", validate="m:1"))
    hogares["en_sumaria"] = hogares["en_sumaria"].eq(True)
    hogares["cod_dep"] = hogares["UBIGEO"].str[:2]
    hogares["cod_prov"] = hogares["UBIGEO"].str[:4]
    for c in ["Miembros del Hogar", "Ingreso Total del Hogar", "Gasto Total del Hogar", "Nivel de Pobreza",
              "Factor Hogares", "Fuente de Agua", "Factor Expansion"]:
        hogares[c] = hogares[c].astype("float64")
    # Columnas auxiliares: con ellas cada medida es una simple división de sumas.
    hogares["pob"] = hogares["Factor Hogares"] * hogares["Miembros del Hogar"]
    hogares["pob_pobre"] = hogares["pob"].where(hogares["Nivel de Pobreza"].isin([1, 2]), 0)
    hogares["pob_extrema"] = hogares["pob"].where(hogares["Nivel de Pobreza"].eq(1), 0)
    hogares["fac_agua"] = hogares["Factor Expansion"].where(hogares["Fuente de Agua"].eq(1), 0)

    personas = p200.merge(p300, on="ID_Persona", how="left", validate="1:1")
    personas["Factor Educacion"] = personas["Factor Educacion"].astype("float64")
    personas["Factor Personas"] = personas["Factor Personas"].astype("float64")
    personas["fac_analf"] = personas["Factor Educacion"].where(
        personas["Sabe Leer y Escribir"].eq(2).fillna(False), 0)
    # Posición del hogar de cada persona dentro de la tabla de hogares
    personas["pos"] = pd.Index(hogares["ID_Hogar"]).get_indexer(personas["ID_Hogar"])
    assert (personas["pos"] >= 0).all(), "Hay personas sin hogar"
    for c in ["NOMBDEP", "NOMBPROV", "cod_dep", "cod_prov"]:
        personas[c] = hogares[c].to_numpy()[personas["pos"]]
    return hogares, personas


HOGARES, PERSONAS = _cargar()
FILTROS_HOGAR = ["NOMBDEP", "NOMBPROV", "Condicion Pobreza", "Material Paredes Texto"]
FILTROS_PERSONA = ["Dominio Texto", "Estrato Texto", "Nivel Educativo Texto", "Rango de Edad"]


def filtrar(filtros):
    """Aplica {columna: [valores]} y lo propaga entre tablas como las relaciones de Power BI."""
    filtros = {c: v for c, v in filtros.items() if v}
    mh = np.ones(len(HOGARES), bool)
    mp = np.ones(len(PERSONAS), bool)
    for c in FILTROS_HOGAR:
        if c in filtros:
            mh &= HOGARES[c].isin(filtros[c]).to_numpy()
    for c in FILTROS_PERSONA:
        if c in filtros:
            mp &= PERSONAS[c].isin(filtros[c]).to_numpy()
    pos = PERSONAS["pos"].to_numpy()
    if any(c in filtros for c in FILTROS_PERSONA):  # personas -> hogares
        con_personas = np.zeros(len(HOGARES), bool)
        con_personas[pos[mp]] = True
        mh &= con_personas
    mp &= mh[pos]                                   # hogares -> personas
    return HOGARES[mh], PERSONAS[mp]


def dividir(a, b):
    """DIVIDE(a, b, 0) de DAX."""
    return a / b if b else 0.0


# ---------- Medidas DAX ----------
def poblacion_total(p):
    return p["Factor Personas"].sum()


def tasa_analfabetismo(p):
    return dividir(p["fac_analf"].sum(), p["Factor Educacion"].sum())


def tasa_pobreza(h):
    return dividir(h["pob_pobre"].sum(), h["pob"].sum())


def tasa_pobreza_extrema(h):
    return dividir(h["pob_extrema"].sum(), h["pob"].sum())


def cobertura_agua(h):
    return dividir(h["fac_agua"].sum(), h["Factor Expansion"].sum())


# ---------- Tablas de cada gráfico ----------
def por_territorio(h, p, nivel="dep"):
    """Indicadores por departamento o provincia (mapa y gráfico de dispersión)."""
    claves = ["cod_dep", "NOMBDEP"] if nivel == "dep" else ["cod_prov", "NOMBPROV", "NOMBDEP"]
    h = h[h["en_sumaria"]]
    a = h.groupby(claves).agg(pob=("pob", "sum"), pobre=("pob_pobre", "sum"), extrema=("pob_extrema", "sum"),
                              agua=("fac_agua", "sum"), factor=("Factor Expansion", "sum"),
                              ingreso=("Ingreso Total del Hogar", "mean"))
    b = p.groupby(claves).agg(poblacion=("Factor Personas", "sum"), analf=("fac_analf", "sum"),
                              educ=("Factor Educacion", "sum"))
    t = a.join(b).reset_index()
    return pd.DataFrame({
        "codigo": t[claves[0]], "nombre": t[claves[1]], "departamento": t["NOMBDEP"],
        "pobreza": t["pobre"] / t["pob"], "extrema": t["extrema"] / t["pob"],
        "analfabetismo": (t["analf"] / t["educ"]).fillna(0), "agua": t["agua"] / t["factor"],
        "ingreso": t["ingreso"], "poblacion": t["poblacion"]})


def hogares_por_pared(h):
    return h[h["en_sumaria"]].groupby("Material Paredes Texto")["Factor Hogares"].sum().sort_values()


def poblacion_por_nivel(p):
    p = p[p["Nivel Educativo Texto"].notna() & (p["Nivel Educativo Texto"] != "Otro")]
    return p.groupby(["Nivel Educativo Texto", "Sexo Texto"])["Factor Personas"].sum().unstack(fill_value=0)


def ingreso_gasto(h):
    t = h[h["en_sumaria"]].groupby("Condicion Pobreza")[["Ingreso Total del Hogar", "Gasto Total del Hogar"]].mean()
    return t.sort_values("Ingreso Total del Hogar", ascending=False)


def ciclo_de_vida(p):
    """Filtro propio del visual: CODPERSO = 01 (jefe o jefa del hogar)."""
    jefes = p[p["CODPERSO"] == "01"]
    ingreso = HOGARES["Ingreso Total del Hogar"].to_numpy()[jefes["pos"]]
    return (jefes.assign(ingreso=ingreso).groupby("Rango de Edad")
                 .agg(poblacion=("Factor Personas", "sum"), ingreso=("ingreso", "mean")))
