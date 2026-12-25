"""Limpieza de datos: hace lo mismo que Power Query y las columnas DAX del .pbix.

Lee los CSV originales de la ENAHO 2025 y guarda tablas limpias en datos/*.parquet.
Solo hay que ejecutarlo otra vez si cambian los CSV:   python limpieza.py
"""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pandas as pd

MODULOS = Path(r"D:\CCS\Modulos")
EXCEL_UBIGEO = Path.home() / "Downloads" / "UBIGEO 2022_1891 distritos.xlsx"
SALIDA = Path(__file__).parent / "datos"

DOMINIO = {1: "Costa Norte", 2: "Costa Centro", 3: "Costa Sur", 4: "Sierra Norte", 5: "Sierra Centro",
           6: "Sierra Sur", 7: "Selva", 8: "Lima Metropolitana"}
ESTRATO = {1: "De 500 mil a más hab.", 2: "De 100 mil a 499 mil hab.", 3: "De 50 mil a 99 mil hab.",
           4: "De 20 mil a 49 mil hab.", 5: "De 2 mil a 19 mil hab.", 6: "De 500 a 1,999 hab.",
           7: "Rural (Área Compuesta)", 8: "Rural (Área Simple)"}
PAREDES = {1: "Ladrillo/Cemento", 2: "Piedra/Sillar", 3: "Adobe", 4: "Tapia", 5: "Quincha",
           6: "Piedra/Barro", 7: "Madera", 8: "Triplay/Estera"}
NIVEL = {1: "1. Sin Nivel", 2: "2. Inicial", 3: "3. Primaria", 4: "3. Primaria", 5: "4. Secundaria",
         6: "4. Secundaria", 7: "5. Sup. No Univ.", 8: "5. Sup. No Univ.", 9: "6. Sup. Univ.",
         10: "6. Sup. Univ.", 11: "7. Postgrado"}
POBREZA = {1: "Pobre Extremo", 2: "Pobre", 3: "No Pobre"}


def leer(ruta, columnas, enteros, decimales):
    """Lee un CSV, se queda con las columnas pedidas (ya renombradas) y corrige los tipos."""
    df = pd.read_csv(ruta, sep=";", encoding="cp1252", dtype=str,
                     keep_default_na=False, usecols=list(columnas))
    df = df[list(columnas)].rename(columns=columnas)
    for c in enteros + decimales:
        # Coma decimal -> punto. Los espacios en blanco quedan como vacío (null).
        texto = df[c].str.strip().str.replace(",", ".", regex=False).replace("", pd.NA)
        df[c] = pd.to_numeric(texto).astype("Int64" if c in enteros else "Float64")
    return df


def tabla_100():  # Vivienda y hogar
    enteros = {"DOMINIO": "Dominio Geografico", "ESTRATO": "Estrato Poblacional", "P101": "Tipo de Vivienda",
               "P102": "Material de Paredes", "P103": "Material de Pisos", "P103A": "Material de Techos",
               "P110": "Fuente de Agua", "P111A": "Tipo de Desague", "P1121": "Alumbrado Electrico",
               "P113A": "Combustible para Cocinar", "P1144": "Conexion a Internet",
               "NBI1": "NBI 1 - Vivienda Inadecuada", "NBI2": "NBI 2 - Hacinamiento", "NBI3": "NBI 3 - Sin Baño",
               "NBI4": "NBI 4 - Inasistencia Escolar", "NBI5": "NBI 5 - Dependencia Economica"}
    textos = {c: c for c in ["CONGLOME", "VIVIENDA", "HOGAR", "UBIGEO", "LONGITUD", "LATITUD", "ALTITUD"]}
    df = leer(MODULOS / "1031-Modulo01/1031-Modulo01/Enaho01-2025-100.csv",
              {**textos, **enteros, "FACTOR07": "Factor Expansion"}, list(enteros.values()), ["Factor Expansion"])
    df["ID_Hogar"] = df["CONGLOME"] + df["VIVIENDA"] + df["HOGAR"]
    df["Material Paredes Texto"] = df["Material de Paredes"].map(PAREDES).fillna("Otro")
    return df


def tabla_200():  # Miembros del hogar
    enteros = {"DOMINIO": "Dominio Geografico", "ESTRATO": "Estrato Poblacional", "P204": "Es Miembro",
               "P207": "Sexo", "P208A": "Edad", "P209": "Estado Civil"}
    textos = {c: c for c in ["CONGLOME", "VIVIENDA", "HOGAR", "CODPERSO", "UBIGEO"]}
    df = leer(MODULOS / "1031-Modulo02/1031-Modulo02/Enaho01-2025-200.csv",
              {**textos, **enteros, "FACPOB07": "Factor Personas"}, list(enteros.values()), ["Factor Personas"])
    df["ID_Hogar"] = df["CONGLOME"] + df["VIVIENDA"] + df["HOGAR"]
    df["ID_Persona"] = df["ID_Hogar"] + df["CODPERSO"]
    # Igual que en DAX: IF(Sexo = 1, "Hombre", "Mujer"); un vacío cae en "Mujer".
    df["Sexo Texto"] = df["Sexo"].eq(1).fillna(False).map({True: "Hombre", False: "Mujer"})
    # Igual que en DAX: una edad vacía cuenta como 0 y cae en el primer rango.
    df["Rango de Edad"] = pd.cut(
        df["Edad"].fillna(0).astype(int), [-1, 25, 35, 45, 55, 65, 200],
        labels=["1. 18-25 años", "2. 26-35 años", "3. 36-45 años", "4. 46-55 años", "5. 56-65 años",
                "6. Más de 65 años"]).astype(str)
    df["Dominio Texto"] = df["Dominio Geografico"].map(DOMINIO).fillna("Otro")
    df["Estrato Texto"] = df["Estrato Poblacional"].map(ESTRATO).fillna("Otro")
    return df


def tabla_300():  # Educación
    enteros = {"DOMINIO": "Dominio Geografico", "ESTRATO": "Estrato Poblacional", "P301A": "Nivel Educativo",
               "P302": "Sabe Leer y Escribir", "P307": "Asistencia Escolar", "P314A": "Uso de Internet"}
    textos = {c: c for c in ["CONGLOME", "VIVIENDA", "HOGAR", "CODPERSO", "UBIGEO"]}
    df = leer(MODULOS / "1031-Modulo03/1031-Modulo03/Enaho01A-2025-300.csv",
              {**textos, **enteros, "FACTOR07": "Factor Educacion"}, list(enteros.values()), ["Factor Educacion"])
    df["ID_Persona"] = df["CONGLOME"] + df["VIVIENDA"] + df["HOGAR"] + df["CODPERSO"]
    df["Nivel Educativo Texto"] = df["Nivel Educativo"].map(NIVEL).fillna("Otro")
    return df


def tabla_sumaria():  # Ingresos, gastos y pobreza
    textos = {c: c for c in ["CONGLOME", "VIVIENDA", "HOGAR", "UBIGEO"]}
    decimales = {"INGHOG2D": "Ingreso Total del Hogar", "GASHOG2D": "Gasto Total del Hogar",
                 "LINPE": "Linea de Pobreza Extrema", "LINEA": "Linea de Pobreza Total",
                 "FACTOR07": "Factor Hogares"}
    enteros = {"MIEPERHO": "Miembros del Hogar", "POBREZA": "Nivel de Pobreza"}
    df = leer(MODULOS / "1031-Modulo34/1031-Modulo34/Sumaria-2025.csv",
              {**textos, **enteros, **decimales}, list(enteros.values()), list(decimales.values()))
    df["ID_Hogar"] = df["CONGLOME"] + df["VIVIENDA"] + df["HOGAR"]
    df["Condicion Pobreza"] = df["Nivel de Pobreza"].map(POBREZA)
    return df


def tabla_ubigeo():  # Distritos, provincias y departamentos
    df = pd.read_excel(EXCEL_UBIGEO, sheet_name="UBIGEO", dtype=str)
    # Sin código de distrito = nota al pie del Excel
    df = df.dropna(subset=["IDDIST"]).drop_duplicates("IDDIST").reset_index(drop=True)
    df["COD_ REG_NAT"] = pd.to_numeric(df["COD_ REG_NAT"]).astype("Int64")
    dep, prov = df["NOMBDEP"], df["NOMBPROV"]
    df["Ubicacion Mapa"] = df["NOMBDIST"] + ", " + prov + ", " + dep + ", Perú"
    df["Depa Mapa"] = "Departamento de " + dep + ", Perú"
    df["Provincia Mapa"] = "Provincia de " + prov + ", Departamento de " + dep + ", Perú"
    return df


TABLAS = {"Enaho01-2025-100": tabla_100, "Enaho01-2025-200": tabla_200, "Enaho01A-2025-300": tabla_300,
          "Sumaria-2025": tabla_sumaria, "Ubigeo_Geografia": tabla_ubigeo}


def main():
    SALIDA.mkdir(exist_ok=True)
    with ThreadPoolExecutor(3) as hilos:
        resultados = {nombre: hilos.submit(f) for nombre, f in TABLAS.items()}
        for nombre, r in resultados.items():
            df = r.result()
            df.to_parquet(SALIDA / f"{nombre}.parquet", index=False)
            print(f"{nombre}: {len(df):,} filas, {df.shape[1]} columnas")


if __name__ == "__main__":
    main()
