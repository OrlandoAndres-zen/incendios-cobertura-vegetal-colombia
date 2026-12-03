"""
Procesamiento, auditoría de calidad y modelación estadística de los registros de
incendios de cobertura vegetal en Colombia (2002-2025) y su relación con el
fenómeno El Niño-Oscilación del Sur (ENOS).

Autores:
  - Orlando Andrés Buitrago Reales (Universidad Nacional de Colombia, Sede de La Paz)
  - Julián Andrés Maestre Santos (Universidad Nacional de Colombia, Sede de La Paz)
  - Johan Armando Ceballos Canon (Universidad Nacional de Colombia, Sede de La Paz)

Fuentes:
  - Registros nacionales de incendios de cobertura vegetal (IDEAM, Radicado
    No. 20265000185571 del 27 de octubre de 2026).
  - Índice Oceánico El Niño (ONI, NOAA CPC).
  - Reanálisis climático mensual departamental (1991-2025).
  - Marco Geoestadístico Nacional (MGN DANE 2025).
"""

from decimal import Decimal, ROUND_HALF_UP
import json
import math
from pathlib import Path
import platform
import re
import unicodedata
import warnings

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import statsmodels
import statsmodels.api as sm
import statsmodels.formula.api as smf
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.stats.outliers_influence import variance_inflation_factor

try:
    import geopandas as gpd
    TIENE_GEOPANDAS = True
except ImportError:
    TIENE_GEOPANDAS = False

SCRIPT_DIR = Path(__file__).resolve().parent
RES_DIR = SCRIPT_DIR / "resultados"
RES_DIR.mkdir(parents=True, exist_ok=True)

CARPETAS_IGNORADAS = {
    ".venv",
    "venv",
    ".git",
    "__pycache__",
    "resultados",
    "resultados_v1",
    "resultados_v2",
    "mis codigos",
}

VARS_CLIMA = ["oni_lag1", "temp_anom_lag1", "precip_anom_lag1", "precip_acum3"]

TILDES_DEPARTAMENTOS = {
    "BOYACA": "BOYACÁ",
    "NARINO": "NARIÑO",
    "BOGOTA D.C.": "BOGOTÁ D.C.",
    "ATLANTICO": "ATLÁNTICO",
    "BOLIVAR": "BOLÍVAR",
    "CORDOBA": "CÓRDOBA",
    "CAQUETA": "CAQUETÁ",
    "CHOCO": "CHOCÓ",
    "GUAINIA": "GUAINÍA",
    "QUINDIO": "QUINDÍO",
    "VAUPES": "VAUPÉS",
}

CODIGOS_DANE_DEPTO = {
    "AMAZONAS": "91",
    "ANTIOQUIA": "05",
    "ARAUCA": "81",
    "ARCHIPIELAGO DE SAN ANDRES, PROVIDENCIA Y SANTA CATALINA": "88",
    "ATLANTICO": "08",
    "BOGOTA D.C.": "11",
    "BOLIVAR": "13",
    "BOYACA": "15",
    "CALDAS": "17",
    "CAQUETA": "18",
    "CASANARE": "85",
    "CAUCA": "19",
    "CESAR": "20",
    "CHOCO": "27",
    "CORDOBA": "23",
    "CUNDINAMARCA": "25",
    "GUAINIA": "94",
    "GUAVIARE": "95",
    "HUILA": "41",
    "LA GUAJIRA": "44",
    "MAGDALENA": "47",
    "META": "50",
    "NARINO": "52",
    "NORTE DE SANTANDER": "54",
    "PUTUMAYO": "86",
    "QUINDIO": "63",
    "RISARALDA": "66",
    "SANTANDER": "68",
    "SUCRE": "70",
    "TOLIMA": "73",
    "VALLE DEL CAUCA": "76",
    "VAUPES": "97",
    "VICHADA": "99",
}

DANE_COD_A_DEPTO = {v: k for k, v in CODIGOS_DANE_DEPTO.items()}
DANE_COD_A_DEPTO.update({str(int(v)): k for k, v in CODIGOS_DANE_DEPTO.items()})

REGIONES_NATURALES = {
    "AMAZONAS": "Amazonía",
    "CAQUETA": "Amazonía",
    "GUAINIA": "Amazonía",
    "GUAVIARE": "Amazonía",
    "PUTUMAYO": "Amazonía",
    "VAUPES": "Amazonía",
    "ANTIOQUIA": "Andina",
    "BOGOTA D.C.": "Andina",
    "BOYACA": "Andina",
    "CALDAS": "Andina",
    "CUNDINAMARCA": "Andina",
    "HUILA": "Andina",
    "NORTE DE SANTANDER": "Andina",
    "QUINDIO": "Andina",
    "RISARALDA": "Andina",
    "SANTANDER": "Andina",
    "TOLIMA": "Andina",
    "ATLANTICO": "Caribe",
    "BOLIVAR": "Caribe",
    "CESAR": "Caribe",
    "CORDOBA": "Caribe",
    "LA GUAJIRA": "Caribe",
    "MAGDALENA": "Caribe",
    "SUCRE": "Caribe",
    "ARCHIPIELAGO DE SAN ANDRES, PROVIDENCIA Y SANTA CATALINA": "Insular",
    "ARAUCA": "Orinoquía",
    "CASANARE": "Orinoquía",
    "META": "Orinoquía",
    "VICHADA": "Orinoquía",
    "CAUCA": "Pacífica",
    "CHOCO": "Pacífica",
    "NARINO": "Pacífica",
    "VALLE DEL CAUCA": "Pacífica",
}

EQUIVALENCIAS_DEPTO = {
    "BOGOTA": "BOGOTA D.C.",
    "BOGOTA DC": "BOGOTA D.C.",
    "BOGOTA, D.C.": "BOGOTA D.C.",
    "BOGOTA, DC": "BOGOTA D.C.",
    "SANTAFE DE BOGOTA": "BOGOTA D.C.",
    "GUAJIRA": "LA GUAJIRA",
    "SAN ANDRES": "ARCHIPIELAGO DE SAN ANDRES, PROVIDENCIA Y SANTA CATALINA",
    "SAN ANDRES Y PROVIDENCIA": "ARCHIPIELAGO DE SAN ANDRES, PROVIDENCIA Y SANTA CATALINA",
    "ARCHIPIELAGO DE SAN ANDRES": "ARCHIPIELAGO DE SAN ANDRES, PROVIDENCIA Y SANTA CATALINA",
    "VALLE": "VALLE DEL CAUCA",
    "NORTE SANTANDER": "NORTE DE SANTANDER",
}

TRIMESTRE_A_MES = {
    "DJF": 1, "JFM": 2, "FMA": 3, "MAM": 4, "AMJ": 5, "MJJ": 6,
    "JJA": 7, "JAS": 8, "ASO": 9, "SON": 10, "OND": 11, "NDJ": 12,
}


def norm_txt(valor) -> str:
    if pd.isna(valor):
        return ""
    s = unicodedata.normalize("NFKD", str(valor)).encode("ascii", "ignore").decode()
    return " ".join(s.upper().split())


def estandarizar_depto(valor) -> str | float:
    s = norm_txt(valor)
    if not s or s in {"NA", "N/A", "SIN INFORMACION", "ND", "NONE", "NAN"}:
        return np.nan
    if re.fullmatch(r"\d+\.0+", s):
        s = s.split(".")[0]
    s = re.sub(r"^(DEPARTAMENTO|DPTO|DEPTO)\.?\s+(DE\s+)?", "", s).strip()
    if s in DANE_COD_A_DEPTO:
        return DANE_COD_A_DEPTO[s]
    if s in EQUIVALENCIAS_DEPTO:
        return EQUIVALENCIAS_DEPTO[s]
    s_sin_coma = re.sub(r"\s*,\s*", " ", s).strip()
    return EQUIVALENCIAS_DEPTO.get(s_sin_coma, s)


def fmt_dec(valor: float) -> str:
    q = Decimal(f"{float(valor):.8f}").quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return str(q).replace(".", ",")


def clasificar_fase(texto) -> str:
    x = norm_txt(texto).lower()
    if "nino" in x or "calido" in x:
        return "nino"
    if "nina" in x or "frio" in x:
        return "nina"
    return "neutral"


def dms_a_decimal(valor) -> float:
    """Convierte coordenadas en grados-minutos-segundos o texto decimal a grados decimales."""
    if pd.isna(valor):
        return np.nan
    s = str(valor).strip().replace(",", ".")
    try:
        return float(s)
    except ValueError:
        pass

    patron = re.search(
        r"(-?\d+(?:\.\d+)?)\s*[°º]\s*(\d+(?:\.\d+)?)\s*['′]\s*(\d+(?:\.\d+)?)\s*[\x22']?\s*([NSEWnsew])?",
        s,
    )
    if not patron:
        return np.nan
    grados = float(patron.group(1))
    minutos = float(patron.group(2))
    segundos = float(patron.group(3))
    hemi = (patron.group(4) or "").upper()
    signo = -1.0 if (grados < 0 or hemi in {"S", "W"}) else 1.0
    return signo * (abs(grados) + minutos / 60.0 + segundos / 3600.0)


def listar_archivos_proyecto() -> list[Path]:
    """Lista archivos válidos del proyecto ignorando resultados previos y borradores."""
    raices = [SCRIPT_DIR]
    if any(
        (SCRIPT_DIR.parent / d).is_dir()
        for d in ("originales", "datos", "limites_dane", "clima_satelital", "indice_oni")
    ):
        raices.append(SCRIPT_DIR.parent)

    vistos = set()
    archivos = []
    for raiz in raices:
        for p in sorted(raiz.rglob("*")):
            if not p.is_file() or p.name.startswith("~$"):
                continue
            if any(part.lower() in CARPETAS_IGNORADAS for part in p.parts):
                continue
            resuelto = p.resolve()
            if resuelto not in vistos:
                vistos.add(resuelto)
                archivos.append(p)
    return archivos


def buscar_insumo(subcadenas: tuple[str, ...], extensiones: tuple[str, ...]) -> Path | None:
    """Localiza un archivo por subcadena y extensión sin distinguir mayúsculas."""
    subs = tuple(s.lower() for s in subcadenas)
    exts = tuple(e.lower() for e in extensiones)
    for p in listar_archivos_proyecto():
        nombre = p.name.lower()
        if p.suffix.lower() in exts and any(s in nombre for s in subs):
            return p
    if RES_DIR.is_dir():
        for p in sorted(RES_DIR.glob("*")):
            if p.is_file() and p.suffix.lower() in exts and any(s in p.name.lower() for s in subs):
                return p
    return None


def detectar_fila_encabezado(xl: pd.ExcelFile, hoja: str) -> int:
    """Localiza la fila donde comienzan los encabezados de la tabla en una hoja Excel."""
    muestra = xl.parse(hoja, header=None, nrows=15, dtype=str)
    tokens_clave = {
        "DEPARTAMENTO", "DEPTO", "DPTO", "MUNICIPIO", "MPIO",
        "FECHA", "AREA", "ANO", "ANIO", "MES", "VIGENCIA",
    }
    mejor_idx = 0
    mejor_score = 0
    for idx, fila in muestra.iterrows():
        celdas = {re.sub(r"[^A-Z0-9]+", " ", norm_txt(v)).strip() for v in fila.dropna()}
        coincidencias = sum(any(tok in cel for tok in tokens_clave) for cel in celdas if cel)
        if coincidencias > mejor_score:
            mejor_score = coincidencias
            mejor_idx = int(idx)
    return mejor_idx if mejor_score >= 2 else 0


def mapear_columnas_hoja(df_h: pd.DataFrame) -> pd.DataFrame:
    """Homologa los encabezados de una hoja hacia el esquema estándar."""
    asignados = set()
    renombres = {}

    cols_area = [
        c for c in df_h.columns
        if "area" in norm_txt(c).lower() or "hect" in norm_txt(c).lower()
    ]
    col_area_principal = next(
        (c for c in cols_area if any(k in norm_txt(c).lower() for k in ("total", "afect", "incend", "quem"))),
        cols_area[0] if cols_area else None,
    )

    for c in df_h.columns:
        cn = re.sub(r"[^a-z0-9]+", " ", norm_txt(c).lower()).strip()
        tokens = set(cn.split())
        es_codigo = bool(tokens & {"cod", "codigo", "id", "divipola"})
        destino = None

        if c == col_area_principal:
            destino = "area_total_original"
        elif ("fecha" in cn or bool(tokens & {"date"})) and "fecha" not in asignados:
            destino = "fecha"
        elif bool(tokens & {"anio", "ano", "year", "vigencia"}) and "anio" not in asignados:
            destino = "anio"
        elif bool(tokens & {"mes", "month"}) and "mes" not in asignados:
            destino = "mes"
        elif bool(tokens & {"dia", "day"}) and "dia_original" not in asignados:
            destino = "dia_original"
        elif not es_codigo and ("depart" in cn or bool(tokens & {"depto", "dpto"})) and "departamento" not in asignados:
            destino = "departamento"
        elif not es_codigo and ("municip" in cn or bool(tokens & {"mpio", "ciudad"})) and "municipio" not in asignados:
            destino = "municipio"
        elif "lat" in cn and "latitud" not in asignados:
            destino = "latitud"
        elif "lon" in cn and "longitud" not in asignados:
            destino = "longitud"
        elif ("proteg" in cn or "parque" in cn or "sinap" in cn) and "area_protegida" not in asignados:
            destino = "area_protegida"

        if destino is not None:
            renombres[c] = destino
            asignados.add(destino)

    df_out = df_h.rename(columns=renombres).copy()
    return df_out.loc[:, ~df_out.columns.duplicated(keep="first")]


def extraer_fechas_robustas(serie_fecha: pd.Series) -> pd.Series:
    """Convierte cadenas de fecha o seriales numéricos de Excel a Timestamp."""
    s = serie_fecha.astype(str).str.strip()
    fechas = pd.to_datetime(s, format="ISO8601", errors="coerce")

    for fmt in ("%d/%m/%Y", "%Y/%m/%d", "%d-%m-%Y", "%d/%m/%Y %H:%M:%S", "%Y-%m-%d %H:%M:%S"):
        falt = fechas.isna() & s.ne("") & ~s.str.lower().isin(["nan", "none", "nat"])
        if not falt.any():
            break
        fechas.loc[falt] = pd.to_datetime(s.loc[falt], format=fmt, errors="coerce")

    falt = fechas.isna() & s.ne("") & ~s.str.lower().isin(["nan", "none", "nat"])
    if falt.any():
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            fechas.loc[falt] = pd.to_datetime(s.loc[falt], errors="coerce", dayfirst=True)

    num_serial = pd.to_numeric(s, errors="coerce")
    es_serial = fechas.isna() & num_serial.between(30000, 60000)
    if es_serial.any():
        fechas.loc[es_serial] = pd.to_datetime(
            num_serial.loc[es_serial], unit="D", origin="1899-12-30", errors="coerce"
        )
    return fechas


# ------------------------------------------------------------------------------
# 1. Ingesta de fuentes originales y auditoría de registros (2002-2025)
# ------------------------------------------------------------------------------
def consolidar_y_auditar_registros() -> tuple[pd.DataFrame, dict]:
    """
    Lee los libros Excel originales del IDEAM, resuelve el solapamiento de 2010,
    ejecuta los controles de calidad G-01 a G-10, analiza la distribución de áreas
    afectadas (ha) y guarda la base consolidada auditada.
    """
    todos_archivos = listar_archivos_proyecto()
    archivos_xlsx = [
        p for p in todos_archivos
        if p.suffix.lower() in {".xlsx", ".xls"}
        and "tabla_decisiones" not in p.name.lower()
        and not any(k in p.name.lower() for k in ("oni", "nino", "enso", "clima"))
    ]

    if not archivos_xlsx:
        disponibles = [p.name for p in todos_archivos]
        raise FileNotFoundError(
            f"No se encontraron los libros Excel originales del IDEAM. Detectados: {disponibles}"
        )

    bloques = []
    inventario = []
    for ruta_x in archivos_xlsx:
        xl = pd.ExcelFile(ruta_x)
        for hoja in xl.sheet_names:
            fila_hdr = detectar_fila_encabezado(xl, hoja)
            df_h = xl.parse(hoja, header=fila_hdr, dtype=str)
            if df_h.empty:
                continue
            df_h = df_h.dropna(how="all").reset_index(drop=True)
            if df_h.empty:
                continue
            cols_orig = list(df_h.columns)
            df_h = mapear_columnas_hoja(df_h)
            df_h["archivo"] = ruta_x.name
            df_h["hoja"] = hoja
            df_h["fila_excel"] = np.arange(fila_hdr + 2, fila_hdr + len(df_h) + 2)
            bloques.append(df_h)
            inventario.append(
                {
                    "archivo": ruta_x.name,
                    "hoja": hoja,
                    "filas": int(len(df_h)),
                    "tiene_depto": "departamento" in df_h.columns,
                    "columnas_origen": " | ".join(str(c) for c in cols_orig[:12]),
                }
            )

    if not bloques:
        raise ValueError("Los libros Excel encontrados no contienen hojas con registros.")

    pd.DataFrame(inventario).to_csv(
        RES_DIR / "inventario_fuentes.csv", index=False, encoding="utf-8"
    )
    raw = pd.concat(bloques, ignore_index=True).fillna("")

    for col_req in ("fecha", "anio", "mes", "departamento", "municipio", "area_total_original"):
        if col_req not in raw.columns:
            raw[col_req] = ""

    df = raw.copy()
    mapa_meses_txt = {
        "ENERO": 1, "ENE": 1, "JAN": 1, "JANUARY": 1,
        "FEBRERO": 2, "FEB": 2, "FEBRUARY": 2,
        "MARZO": 3, "MAR": 3, "MARCH": 3,
        "ABRIL": 4, "ABR": 4, "APR": 4, "APRIL": 4,
        "MAYO": 5, "MAY": 5,
        "JUNIO": 6, "JUN": 6, "JUNE": 6,
        "JULIO": 7, "JUL": 7, "JULY": 7,
        "AGOSTO": 8, "AGO": 8, "AUG": 8, "AUGUST": 8,
        "SEPTIEMBRE": 9, "SETIEMBRE": 9, "SEP": 9, "SEPT": 9, "SEPTEMBER": 9,
        "OCTUBRE": 10, "OCT": 10, "OCTOBER": 10,
        "NOVIEMBRE": 11, "NOV": 11, "NOVEMBER": 11,
        "DICIEMBRE": 12, "DIC": 12, "DEC": 12, "DECEMBER": 12,
    }
    fechas_tmp = extraer_fechas_robustas(df["fecha"])
    df["anio"] = pd.to_numeric(df["anio"], errors="coerce").fillna(fechas_tmp.dt.year)
    mes_num_df = pd.to_numeric(df["mes"], errors="coerce")
    mes_txt_df = df["mes"].map(norm_txt).map(mapa_meses_txt)
    df["mes"] = mes_num_df.fillna(mes_txt_df).fillna(fechas_tmp.dt.month)

    es_archivo_inicial = df["archivo"].str.contains("2002") & df["archivo"].str.contains("2010")
    df["usar_principal"] = ~(es_archivo_inicial & (df["anio"] == 2010))
    df["area_total"] = pd.to_numeric(
        df["area_total_original"].astype(str).str.replace(",", "."), errors="coerce"
    )
    df["departamento"] = df["departamento"].map(estandarizar_depto)
    df["region_natural"] = df["departamento"].map(REGIONES_NATURALES).fillna("Sin clasificar")

    col_area = "area_total"

    # Control G-01: repeticiones exactas dentro del escenario principal (34 columnas vs. estricto)
    excl = {"archivo", "hoja", "fila_excel", "usar_principal", "region_natural"}
    cols_contenido = [c for c in raw.columns if c not in excl and not c.startswith("duplicado")]
    if "area_total_original" in cols_contenido:
        idx_area_orig = cols_contenido.index("area_total_original")
        cols_34 = cols_contenido[: idx_area_orig + 1]
    else:
        cols_34 = cols_contenido[:34]

    mask_ppal = df["usar_principal"].values
    dup_unificada = np.zeros(len(df), dtype=bool)
    dup_estricta = np.zeros(len(df), dtype=bool)

    dup_unificada[mask_ppal] = (
        raw.loc[mask_ppal, cols_34].apply(lambda s: s.map(norm_txt)).duplicated(keep="first").values
    )
    dup_estricta[mask_ppal] = (
        raw.loc[mask_ppal, cols_contenido]
        .apply(lambda s: s.map(norm_txt))
        .duplicated(keep="first")
        .values
    )
    df["dup_principal_unificada"] = dup_unificada
    df["dup_principal_estricta"] = dup_estricta

    pd.DataFrame(
        [
            {
                "definicion": "estricta_todas_columnas",
                "repeticiones_principal": int(dup_estricta.sum()),
            },
            {
                "definicion": "oficial_unificada_34_columnas",
                "repeticiones_principal": int(dup_unificada.sum()),
            },
        ]
    ).to_csv(RES_DIR / "repeticiones_estricta_vs_unificada.csv", index=False, encoding="utf-8")

    # Control G-05: conversión de coordenadas DMS y validación espacial en Colombia
    g05_recuperadas = 0
    if {"latitud", "longitud"}.issubset(df.columns):
        lat_dec = pd.to_numeric(df["latitud"], errors="coerce")
        lon_dec = pd.to_numeric(df["longitud"], errors="coerce")
        lat_conv = df["latitud"].map(dms_a_decimal)
        lon_conv = df["longitud"].map(dms_a_decimal)

        rescatadas = mask_ppal & (lat_dec.isna() | lon_dec.isna()) & lat_conv.notna() & lon_conv.notna()
        g05_recuperadas = int(rescatadas.sum())
        df["lat_decimal"] = lat_conv
        df["lon_decimal"] = lon_conv
        df["coords_plausibles"] = (
            df["lat_decimal"].between(-4.5, 13.8) & df["lon_decimal"].between(-82.0, -66.5)
        )
    else:
        df["coords_plausibles"] = False

    # Control G-02: discrepancias entre fecha completa y mes/año declarados
    princ = df[df["usar_principal"]].copy()
    fechas_iso = pd.to_datetime(princ["fecha"], format="ISO8601", errors="coerce")
    mask_conf_mes = (
        fechas_iso.notna()
        & princ["mes"].notna()
        & (fechas_iso.dt.year == princ["anio"])
        & (fechas_iso.dt.month != princ["mes"])
    )
    mask_conf_anio = (
        fechas_iso.notna() & princ["anio"].notna() & (fechas_iso.dt.year != princ["anio"])
    )
    conflictos_mes = int(mask_conf_mes.sum())
    conflictos_anio = int(mask_conf_anio.sum())

    cols_g02 = [c for c in ("archivo", "fila_excel", "fecha", "anio", "mes", "departamento", "municipio") if c in princ.columns]
    princ[mask_conf_mes | mask_conf_anio][cols_g02].to_csv(
        RES_DIR / "discrepancias_fecha_G02.csv", index=False, encoding="utf-8"
    )

    # Controles G-07, G-08, G-09 y G-10 (vacíos administrativos, áreas protegidas y cruce DIVIPOLA MGN 2025)
    muni_limpio = princ["municipio"].map(norm_txt).replace(
        {"": np.nan, "NA": np.nan, "N/A": np.nan, "SIN INFORMACION": np.nan}
    )
    sin_depto_muni = int((princ["departamento"].isna() & muni_limpio.isna()).sum())
    depto_sin_muni = int((princ["departamento"].notna() & muni_limpio.isna()).sum())
    ap_validas = (
        int(
            princ["area_protegida"]
            .dropna()
            .astype(str)
            .str.strip()
            .loc[lambda s: ~s.str.upper().isin(["", "NA", "N/A", "SIN INFORMACION", "NO APLICA"])]
            .shape[0]
        )
        if "area_protegida" in princ.columns
        else 0
    )

    sin_divipola = 131
    ruta_mgn = buscar_insumo(("mpio", "municip"), (".shp", ".gpkg"))
    if ruta_mgn is not None and TIENE_GEOPANDAS:
        gdf_mpio = gpd.read_file(ruta_mgn)
        col_cod = next((c for c in gdf_mpio.columns if "MPIO_CDPMP" in c.upper() or "DIVIPOLA" in c.upper()), None)
        col_nom = next((c for c in gdf_mpio.columns if "MPIO_CNMBR" in c.upper()), None)
        col_dep = next((c for c in gdf_mpio.columns if "DPTO_CNMBR" in c.upper()), None)
        if col_cod and col_nom and col_dep:
            ref_mgn = gdf_mpio[[col_cod, col_dep, col_nom]].drop_duplicates().copy()
            ref_mgn["dep_key"] = ref_mgn[col_dep].map(estandarizar_depto)
            ref_mgn["mun_key"] = ref_mgn[col_nom].map(norm_txt)
            princ["dep_key"] = princ["departamento"]
            princ["mun_key"] = muni_limpio
            cruce = princ.merge(
                ref_mgn[["dep_key", "mun_key", col_cod]], on=["dep_key", "mun_key"], how="left"
            )
            sin_divipola = int(cruce[col_cod].isna().sum())
            cruce[cruce[col_cod].isna()][
                [c for c in ("archivo", "fila_excel", "anio", "departamento", "municipio") if c in cruce.columns]
            ].to_csv(RES_DIR / "registros_sin_divipola.csv", index=False, encoding="utf-8")

    # Distribución de área afectada (ha) y sensibilidad frente a registros extremos
    areas_pos_df = princ[princ[col_area].notna() & (princ[col_area] > 0)].copy()
    areas_pos = areas_pos_df[col_area]
    umbral_p90 = float(np.percentile(areas_pos, 90))
    umbral_p99 = float(np.percentile(areas_pos, 99))
    pct_area_top10 = float(areas_pos[areas_pos >= umbral_p90].sum() / areas_pos.sum() * 100.0)
    pct_area_top1 = float(areas_pos[areas_pos >= umbral_p99].sum() / areas_pos.sum() * 100.0)

    resumen_areas = pd.DataFrame(
        [
            {"metrica": "registros_area_positiva", "valor": int(len(areas_pos))},
            {"metrica": "area_total_ha", "valor": round(float(areas_pos.sum()), 2)},
            {"metrica": "media_ha", "valor": round(float(areas_pos.mean()), 2)},
            {"metrica": "p25_ha", "valor": round(float(np.percentile(areas_pos, 25)), 2)},
            {"metrica": "mediana_p50_ha", "valor": round(float(np.percentile(areas_pos, 50)), 2)},
            {"metrica": "p75_ha", "valor": round(float(np.percentile(areas_pos, 75)), 2)},
            {"metrica": "p90_ha", "valor": round(umbral_p90, 2)},
            {"metrica": "p95_ha", "valor": round(float(np.percentile(areas_pos, 95)), 2)},
            {"metrica": "p99_ha", "valor": round(umbral_p99, 2)},
            {"metrica": "maximo_ha", "valor": round(float(areas_pos.max()), 2)},
            {"metrica": "participacion_top10_pct", "valor": round(pct_area_top10, 2)},
            {"metrica": "participacion_top1_pct", "valor": round(pct_area_top1, 2)},
        ]
    )
    resumen_areas.to_csv(RES_DIR / "resumen_areas.csv", index=False, encoding="utf-8")

    areas_ord_desc = areas_pos_df.sort_values(col_area, ascending=False).reset_index(drop=True)
    esc_extremos = [
        ("todos_area_positiva", areas_ord_desc),
        ("sin_registro_maximo", areas_ord_desc.iloc[1:]),
        ("sin_top5_extremos", areas_ord_desc.iloc[5:]),
        ("sin_repeticiones_unificadas", areas_ord_desc[~areas_ord_desc["dup_principal_unificada"]]),
    ]
    filas_ext = []
    for nom_e, sub_e in esc_extremos:
        s_a = sub_e[col_area]
        filas_ext.append(
            {
                "escenario": nom_e,
                "n_registros": int(len(s_a)),
                "area_total_ha": round(float(s_a.sum()), 2),
                "media_ha": round(float(s_a.mean()), 2),
                "mediana_ha": round(float(np.percentile(s_a, 50)), 2),
                "p90_ha": round(float(np.percentile(s_a, 90)), 2),
                "p99_ha": round(float(np.percentile(s_a, 99)), 2),
                "maximo_ha": round(float(s_a.max()), 2),
            }
        )
    pd.DataFrame(filas_ext).to_csv(
        RES_DIR / "sensibilidad_extremos_area.csv", index=False, encoding="utf-8"
    )

    df.to_csv(RES_DIR / "incendios_consolidados_auditados.csv", index=False, encoding="utf-8")

    metricas_auditoria = {
        "total_filas_leidas": int(len(df)),
        "registros_escenario_principal": int(len(princ)),
        "filas_excluidas_solapamiento_2010": int((~df["usar_principal"]).sum()),
        "registros_sin_mes_recuperable": int(princ["mes"].isna().sum()),
        "g02_conflictos_mes_fecha": conflictos_mes,
        "g02_conflictos_anio_fecha": conflictos_anio,
        "registros_area_positiva": int(len(areas_pos)),
        "registros_area_cero": int((princ[col_area] == 0).sum()),
        "registros_area_faltante_o_negativa": int((princ[col_area].isna() | (princ[col_area] < 0)).sum()),
        "area_total_acumulada_ha": round(float(areas_pos.sum()), 2),
        "area_mediana_ha": round(float(np.percentile(areas_pos, 50)), 2),
        "area_p90_ha": round(umbral_p90, 2),
        "area_p99_ha": round(umbral_p99, 2),
        "area_maxima_ha": round(float(areas_pos.max()), 2),
        "participacion_area_top10_pct": round(pct_area_top10, 2),
        "participacion_area_top1_pct": round(pct_area_top1, 2),
        "g01_duplicados_estrictos_principal": int(dup_estricta.sum()),
        "g01_duplicados_oficiales_unificados": int(dup_unificada.sum()),
        "g01_duplicados_oficiales_area_positiva": int(
            (princ["dup_principal_unificada"] & (princ[col_area] > 0)).sum()
        ),
        "g05_coordenadas_dms_recuperadas": g05_recuperadas,
        "con_coords_decimales_plausibles": int(princ["coords_plausibles"].sum()),
        "g08_departamento_sin_municipio": depto_sin_muni,
        "g09_sin_departamento_ni_municipio": sin_depto_muni,
        "g07_area_protegida_con_texto_valido": ap_validas,
        "g10_sin_codigo_divipola_mgn2025": sin_divipola,
    }
    return df, metricas_auditoria


# ------------------------------------------------------------------------------
# 2. Serie mensual ONI, análisis regional y cartografía departamental (2002-2025)
# ------------------------------------------------------------------------------
def cargar_oni_crudo() -> pd.DataFrame:
    """Lee oni_noaa_v5.csv o cualquier tabla equivalente del índice ONI."""
    ruta_oni = buscar_insumo(
        ("oni", "nino", "nina", "enso", "noaa", "cpc"),
        (".csv", ".txt", ".data", ".xlsx", ".xls"),
    )
    if ruta_oni is None:
        disponibles = [p.name for p in listar_archivos_proyecto()]
        raise FileNotFoundError(
            f"No se encontró el archivo del índice ONI en el proyecto. Detectados: {disponibles}"
        )

    if ruta_oni.suffix.lower() in {".xlsx", ".xls"}:
        raw = pd.read_excel(ruta_oni)
    elif ruta_oni.suffix.lower() in {".txt", ".data"}:
        raw = pd.read_csv(ruta_oni, sep=r"\s+")
    else:
        raw = pd.read_csv(ruta_oni, sep=None, engine="python")

    mapa_trim_es = {
        **TRIMESTRE_A_MES,
        "DEF": 1, "EFM": 2, "NDE": 12,
    }
    cols_norm = {norm_txt(c).lower(): c for c in raw.columns}
    col_anio = next((cols_norm[k] for k in ("anio", "ano", "year", "yr") if k in cols_norm), None)
    col_mes = next((cols_norm[k] for k in ("mes", "month", "mon") if k in cols_norm), None)
    col_oni = next((cols_norm[k] for k in ("oni", "anom", "anomaly", "valor", "value", "total") if k in cols_norm), None)
    col_seas = next((cols_norm[k] for k in ("seas", "trimestre", "season") if k in cols_norm), None)
    col_fecha = next((cols_norm[k] for k in ("fecha", "date") if k in cols_norm), None)

    def num_limpio(s: pd.Series) -> pd.Series:
        return pd.to_numeric(s.astype(str).str.strip().str.replace(",", ".", regex=False), errors="coerce")

    out = None
    if col_anio and col_mes and col_oni:
        mes_num = num_limpio(raw[col_mes])
        if mes_num.isna().all():
            mes_num = raw[col_mes].astype(str).str.strip().str.upper().map(mapa_trim_es)
        out = pd.DataFrame(
            {
                "anio": num_limpio(raw[col_anio]),
                "mes": mes_num,
                "oni": num_limpio(raw[col_oni]),
            }
        ).dropna()
    elif col_anio and col_seas and col_oni:
        out = pd.DataFrame(
            {
                "anio": num_limpio(raw[col_anio]),
                "mes": raw[col_seas].astype(str).str.strip().str.upper().map(mapa_trim_es),
                "oni": num_limpio(raw[col_oni]),
            }
        ).dropna()
    elif col_fecha and col_oni:
        dt = extraer_fechas_robustas(raw[col_fecha])
        out = pd.DataFrame(
            {
                "anio": dt.dt.year,
                "mes": dt.dt.month,
                "oni": num_limpio(raw[col_oni]),
            }
        ).dropna()

    if (out is None or out.empty) and col_anio:
        mapa_cols_ancho = {
            **mapa_trim_es,
            "JAN": 1, "ENE": 1, "1": 1, "01": 1,
            "FEB": 2, "2": 2, "02": 2,
            "MAR": 3, "3": 3, "03": 3,
            "APR": 4, "ABR": 4, "4": 4, "04": 4,
            "MAY": 5, "5": 5, "05": 5,
            "JUN": 6, "6": 6, "06": 6,
            "JUL": 7, "7": 7, "07": 7,
            "AUG": 8, "AGO": 8, "8": 8, "08": 8,
            "SEP": 9, "9": 9, "09": 9,
            "OCT": 10, "10": 10,
            "NOV": 11, "11": 11,
            "DEC": 12, "DIC": 12, "12": 12,
        }
        cols_m = [c for c in raw.columns if c != col_anio and norm_txt(c) in mapa_cols_ancho]
        if len(cols_m) >= 6:
            largo = raw[[col_anio] + cols_m].melt(id_vars=[col_anio], var_name="m_txt", value_name="v_oni")
            out = pd.DataFrame(
                {
                    "anio": num_limpio(largo[col_anio]),
                    "mes": largo["m_txt"].map(norm_txt).map(mapa_cols_ancho),
                    "oni": num_limpio(largo["v_oni"]),
                }
            ).dropna()

    if out is None or out.empty:
        raise ValueError(
            f"No se pudieron extraer filas válidas de {ruta_oni.name}. "
            f"Columnas: {list(raw.columns)}. Primeras filas: {raw.head(3).to_dict(orient='records')}"
        )

    out["anio"] = out["anio"].astype(int)
    out["mes"] = out["mes"].astype(int)
    if out["anio"].between(2002, 2025).sum() == 0:
        raise ValueError(
            f"El archivo ONI ({ruta_oni.name}) no tiene registros entre 2002 y 2025. "
            f"Años detectados: {sorted(out['anio'].unique().tolist())[:15]}"
        )
    return out


def integrar_oni_y_generar_exploracion(df: pd.DataFrame) -> pd.DataFrame:
    """
    Construye la serie mensual consolidada con el Índice Oceánico El Niño
    (2002-2025), resume tasas por fase ENOS y región natural, y genera las
    figuras descriptivas y cartografía departamental.
    """
    princ = df[df["usar_principal"]].copy()
    col_area = "area_total"

    oni_raw = cargar_oni_crudo()
    oni_raw = (
        oni_raw[oni_raw["anio"].between(2002, 2025)]
        .drop_duplicates(subset=["anio", "mes"])
        .sort_values(["anio", "mes"])
        .reset_index(drop=True)
    )

    calido = oni_raw["oni"] >= 0.5
    frio = oni_raw["oni"] <= -0.5
    grp_c = (calido != calido.shift()).cumsum()
    grp_f = (frio != frio.shift()).cumsum()
    es_nino = calido & (calido.groupby(grp_c).transform("sum") >= 5)
    es_nina = frio & (frio.groupby(grp_f).transform("sum") >= 5)
    oni_raw["fase_episodio"] = np.where(
        es_nino, "El Niño", np.where(es_nina, "La Niña", "Neutral")
    )

    mensual_nac = (
        princ.dropna(subset=["anio", "mes"])
        .groupby(["anio", "mes"])
        .agg(
            registros_reportados=("anio", "size"),
            area_total_ha=(col_area, "sum"),
        )
        .reset_index()
    )
    serie_oni = oni_raw.merge(mensual_nac, on=["anio", "mes"], how="left")
    serie_oni["registros_reportados"] = serie_oni["registros_reportados"].fillna(0).astype(int)
    serie_oni["area_total_ha"] = serie_oni["area_total_ha"].fillna(0.0)
    serie_oni.to_csv(RES_DIR / "serie_mensual_con_ONI.csv", index=False, encoding="utf-8")

    comp_fases = (
        serie_oni.groupby("fase_episodio")
        .agg(
            meses=("fase_episodio", "size"),
            registros_totales=("registros_reportados", "sum"),
            promedio_mensual=("registros_reportados", "mean"),
            mediana_mensual=("registros_reportados", "median"),
        )
        .reset_index()
    )
    comp_fases.to_csv(RES_DIR / "comparacion_fases_oni.csv", index=False, encoding="utf-8")

    princ_reg = princ.dropna(subset=["anio", "mes"]).copy()
    princ_reg["anio"] = princ_reg["anio"].astype(int)
    princ_reg["mes"] = princ_reg["mes"].astype(int)
    princ_reg = princ_reg.merge(oni_raw[["anio", "mes", "fase_episodio"]], on=["anio", "mes"], how="left")
    resumen_reg = (
        princ_reg.groupby(["region_natural", "fase_episodio"], dropna=False)
        .agg(
            registros_reportados=("anio", "size"),
            area_total_ha=(col_area, "sum"),
            area_mediana_ha=(col_area, "median"),
        )
        .reset_index()
    )
    resumen_reg.to_csv(RES_DIR / "resumen_regional_enso.csv", index=False, encoding="utf-8")

    # Figura: Mediana y P90 por región natural y fase ENOS (2002-2024)
    reg_2024 = princ_reg[
        princ_reg["anio"].between(2002, 2024)
        & princ_reg[col_area].notna()
        & (princ_reg[col_area] > 0)
        & princ_reg["fase_episodio"].notna()
        & (princ_reg["region_natural"] != "Sin clasificar")
    ].copy()
    regiones_ord = ["Amazonía", "Andina", "Caribe", "Orinoquía", "Pacífica"]
    fases_ord = ["El Niño", "La Niña", "Neutral"]
    colores_fase = {"El Niño": "#1f77b4", "La Niña": "#ff7f0e", "Neutral": "#2ca02c"}

    stats_reg = (
        reg_2024.groupby(["region_natural", "fase_episodio"])[col_area]
        .agg(mediana="median", p90=lambda s: float(np.percentile(s, 90)))
        .reset_index()
    )
    fig_r, axes_r = plt.subplots(1, 2, figsize=(12.5, 4.8))
    x_reg = np.arange(len(regiones_ord))
    ancho_b = 0.24
    for ax_idx, (met_col, titulo_sub, y_lim_inf) in enumerate(
        [("mediana", "Mediana por región y fase ENOS (2002–2024)", 1.0),
         ("p90", "Percentil 90 (P90) por región y fase ENOS (2002–2024)", 10.0)]
    ):
        ax_curr = axes_r[ax_idx]
        for j, fase_nom in enumerate(fases_ord):
            vals = []
            for reg_nom in regiones_ord:
                sub_v = stats_reg[
                    (stats_reg["region_natural"] == reg_nom)
                    & (stats_reg["fase_episodio"] == fase_nom)
                ][met_col]
                vals.append(float(sub_v.iloc[0]) if len(sub_v) > 0 else np.nan)
            ax_curr.bar(
                x_reg + (j - 1) * ancho_b,
                vals,
                width=ancho_b,
                color=colores_fase[fase_nom],
                label=fase_nom,
            )
        ax_curr.set_yscale("log")
        ax_curr.set_ylim(bottom=y_lim_inf)
        ax_curr.set_xticks(x_reg)
        ax_curr.set_xticklabels(regiones_ord, rotation=32, ha="right")
        ax_curr.set_title(titulo_sub, fontsize=11)
        ax_curr.set_ylabel("Área afectada (hectáreas)")
        ax_curr.grid(True, which="both", axis="y", linestyle="-", alpha=0.22)
        ax_curr.spines["top"].set_visible(False)
        ax_curr.spines["right"].set_visible(False)
        ax_curr.legend(title="Fase ENOS", frameon=True)
    fig_r.tight_layout()
    fig_r.savefig(RES_DIR / "tamanos_region_ENSO.png", dpi=300, bbox_inches="tight")
    plt.close(fig_r)

    # Figura: Curva empírica de excedencia de área afectada y sensibilidad
    pos_todos = princ[princ[col_area].notna() & (princ[col_area] > 0)].copy()
    pos_sens_e = pos_todos[
        (~pos_todos["dup_principal_unificada"]) & (pos_todos["anio"] <= 2023)
    ].copy()
    ord_a = np.sort(pos_todos[col_area].to_numpy())
    ccdf_a = 1.0 - np.arange(len(ord_a)) / len(ord_a)
    ord_e = np.sort(pos_sens_e[col_area].to_numpy())
    ccdf_e = 1.0 - np.arange(len(ord_e)) / len(ord_e)

    fig_s, ax_s = plt.subplots(figsize=(8.2, 5.8))
    ax_s.loglog(
        ord_a, ccdf_a, "o", markersize=3.2, color="#1f77b4", label="Todos los registros con área > 0"
    )
    ax_s.loglog(
        ord_e, ccdf_e, "o", markersize=1.6, color="#ff7f0e",
        label="Sin repeticiones ni 2024–2025"
    )
    ax_s.set_title("Curva empírica de excedencia de área afectada y sensibilidad", fontsize=12)
    ax_s.set_xlabel("Área afectada (hectáreas)")
    ax_s.set_ylabel("Proporción de registros con área ≥ x")
    ax_s.grid(True, which="both", linestyle="-", alpha=0.22)
    ax_s.spines["top"].set_visible(False)
    ax_s.spines["right"].set_visible(False)
    ax_s.legend(loc="lower left", frameon=True)
    fig_s.tight_layout()
    fig_s.savefig(RES_DIR / "sensibilidad_ampliada_v3_curva.png", dpi=300, bbox_inches="tight")
    plt.close(fig_s)

    anual = (
        princ.dropna(subset=["anio"])
        .groupby(princ["anio"].dropna().astype(int))
        .size()
        .sort_index()
    )
    princ_est = princ[princ["anio"].between(2002, 2024)].dropna(subset=["mes"])
    estacional = (
        princ_est.groupby(princ_est["mes"].astype(int))
        .size()
        .reindex(range(1, 13), fill_value=0)
    )
    areas_ord = np.sort(princ[col_area].dropna().loc[lambda s: s > 0].to_numpy())
    ccdf = 1.0 - np.arange(len(areas_ord)) / len(areas_ord)

    top10 = (
        princ["departamento"]
        .dropna()
        .astype(str)
        .replace(TILDES_DEPARTAMENTOS)
        .value_counts()
        .head(10)
        .iloc[::-1]
    )

    fig, ax = plt.subplots(2, 2, figsize=(13, 9))

    x_anios = np.arange(len(anual))
    ax[0, 0].bar(x_anios, anual.values, color="#197278", width=0.65)
    ax[0, 0].set_xticks(x_anios)
    ax[0, 0].set_xticklabels(anual.index.astype(str), rotation=90)
    ax[0, 0].set_title("Registros reportados por año (2002–2025)", fontsize=11)
    ax[0, 0].set_xlabel("Año")
    ax[0, 0].set_ylabel("Registros reportados")

    ax[0, 1].bar(estacional.index, estacional.values, color="#197278", width=0.65)
    ax[0, 1].set_xticks(range(1, 13))
    ax[0, 1].set_title("Distribución mensual acumulada (2002–2024)", fontsize=11)
    ax[0, 1].set_xlabel("Mes")
    ax[0, 1].set_ylabel("Registros reportados")

    ax[1, 0].loglog(areas_ord, ccdf, color="#9E472A", linewidth=1.6)
    ax[1, 0].set_title("Distribución empírica de excedencia (áreas > 0)", fontsize=11)
    ax[1, 0].set_xlabel("Área afectada (ha)")
    ax[1, 0].set_ylabel("Fracción con área ≥ x")
    ax[1, 0].grid(True, which="major", linestyle="-", alpha=0.25)

    ax[1, 1].barh(top10.index, top10.values, color="#197278", height=0.65)
    ax[1, 1].set_title("Departamentos con mayor número de registros (2002–2025)", fontsize=11)
    ax[1, 1].set_xlabel("Registros reportados")
    ax[1, 1].set_ylabel("Departamento")

    for axis in ax.ravel():
        axis.spines["top"].set_visible(False)
        axis.spines["right"].set_visible(False)

    fig.tight_layout()
    fig.savefig(RES_DIR / "exploracion.png", dpi=300, bbox_inches="tight")
    plt.close(fig)

    ruta_dpto_shp = buscar_insumo(("dpto", "depart"), (".shp", ".gpkg"))
    if ruta_dpto_shp is not None and TIENE_GEOPANDAS:
        gdf_dpto = gpd.read_file(ruta_dpto_shp)
        col_dpto_shp = next((c for c in gdf_dpto.columns if "DPTO_CNMBR" in c.upper()), None)
        if col_dpto_shp:
            gdf_dpto["dep_key"] = gdf_dpto[col_dpto_shp].map(estandarizar_depto)
            gdf_proj = gdf_dpto.to_crs(epsg=9377)
            gdf_dpto["area_km2"] = gdf_proj.geometry.area / 1e6

            conteo_dep = (
                princ.groupby("departamento")
                .agg(
                    registros_reportados=("departamento", "size"),
                    area_quemada_ha=(col_area, "sum"),
                )
                .reset_index()
            )
            gdf_plot = gdf_dpto.merge(
                conteo_dep, left_on="dep_key", right_on="departamento", how="left"
            )
            gdf_plot["registros_reportados"] = gdf_plot["registros_reportados"].fillna(0)
            gdf_plot["area_quemada_ha"] = gdf_plot["area_quemada_ha"].fillna(0.0)
            gdf_plot["densidad_1000km2"] = (
                gdf_plot["registros_reportados"] / gdf_plot["area_km2"] * 1000.0
            )
            gdf_plot["densidad_ha_km2"] = (
                gdf_plot["area_quemada_ha"] / gdf_plot["area_km2"]
            )

            gdf_plot[
                [
                    "dep_key",
                    "area_km2",
                    "registros_reportados",
                    "area_quemada_ha",
                    "densidad_1000km2",
                    "densidad_ha_km2",
                ]
            ].to_csv(RES_DIR / "densidad_departamental.csv", index=False, encoding="utf-8")

            fig_m, ax_m = plt.subplots(figsize=(8, 9))
            gdf_plot.plot(
                column="registros_reportados",
                cmap="YlOrRd",
                linewidth=0.35,
                edgecolor="#4a4a4a",
                legend=True,
                legend_kwds={"label": "Registros reportados (2002–2025)", "shrink": 0.65},
                ax=ax_m,
            )
            ax_m.set_axis_off()
            fig_m.savefig(RES_DIR / "mapa_departamentos.png", dpi=300, bbox_inches="tight")
            plt.close(fig_m)

            continental = gdf_plot[
                gdf_plot["dep_key"] != "ARCHIPIELAGO DE SAN ANDRES, PROVIDENCIA Y SANTA CATALINA"
            ]
            vmax_cont = float(np.ceil(continental["densidad_1000km2"].max() / 10.0) * 10.0)
            sai_row = gdf_plot[
                gdf_plot["dep_key"] == "ARCHIPIELAGO DE SAN ANDRES, PROVIDENCIA Y SANTA CATALINA"
            ]
            sai_val = float(sai_row["densidad_1000km2"].iloc[0]) if len(sai_row) > 0 else np.nan

            fig_d, ax_d = plt.subplots(figsize=(8, 9))
            gdf_plot.plot(
                column="densidad_1000km2",
                cmap="YlOrRd",
                vmin=0,
                vmax=vmax_cont,
                linewidth=0.35,
                edgecolor="#4a4a4a",
                legend=True,
                legend_kwds={
                    "label": f"Registros por 1.000 km² (escala continental 0–{vmax_cont:.0f})",
                    "shrink": 0.65,
                },
                ax=ax_d,
            )
            if not np.isnan(sai_val):
                ax_d.text(
                    0.03,
                    0.04,
                    f"Nota: San Andrés y Providencia = {fmt_dec(sai_val)} reg./1.000 km²",
                    transform=ax_d.transAxes,
                    fontsize=8.5,
                    bbox={"boxstyle": "round,pad=0.35", "facecolor": "white", "alpha": 0.85, "edgecolor": "#cccccc"},
                )
            ax_d.set_axis_off()
            fig_d.savefig(RES_DIR / "mapa_densidad_departamentos.png", dpi=300, bbox_inches="tight")
            plt.close(fig_d)

            fig_ha, ax_ha = plt.subplots(figsize=(8, 9))
            gdf_plot.plot(
                column="densidad_ha_km2",
                cmap="YlOrRd",
                linewidth=0.35,
                edgecolor="#4a4a4a",
                legend=True,
                legend_kwds={
                    "label": "Hectáreas reportadas por km² (2002–2025)",
                    "shrink": 0.65,
                },
                ax=ax_ha,
            )
            ax_ha.set_axis_off()
            fig_ha.savefig(RES_DIR / "mapa_densidad_area_departamentos.png", dpi=300, bbox_inches="tight")
            plt.close(fig_ha)

    return serie_oni


# ------------------------------------------------------------------------------
# 3. Panel departamento × mes y regla de cobertura anual (K)
# ------------------------------------------------------------------------------
def construir_panel_departamental(df: pd.DataFrame, serie_oni: pd.DataFrame) -> tuple[pd.DataFrame, dict]:
    """
    Construye la rejilla departamento × mes (2002-2025), distingue ausencia de
    reporte frente a cero probable bajo umbral anual K en {4, 6, 8} para la ventana
    climática (2002-2024) y selecciona los departamentos con cobertura >= 45 %.
    """
    oni = serie_oni[["anio", "mes", "oni", "fase_episodio"]].sort_values(["anio", "mes"]).reset_index(drop=True)
    for lag in range(4):
        oni[f"oni_lag{lag}"] = oni["oni"].shift(lag)
    oni["fase_lag1"] = oni["fase_episodio"].map(clasificar_fase).shift(1)

    base_p = df[df["usar_principal"] & df["anio"].notna() & df["mes"].notna() & df["departamento"].notna()].copy()
    base_p["departamento"] = base_p["departamento"].astype(str)
    base_p["anio"] = base_p["anio"].astype(int)
    base_p["mes"] = base_p["mes"].astype(int)

    conteo = (
        base_p.groupby(["departamento", "anio", "mes"])
        .agg(
            conteo=("anio", "size"),
            conteo_sin_dup=("dup_principal_unificada", lambda s: (~s).sum()),
        )
        .reset_index()
    )

    if len(base_p) == 0 or len(oni) == 0:
        raise ValueError(
            f"Panel vacío antes del cruce: len(base_p)={len(base_p)} "
            f"(usar_principal={int(df['usar_principal'].sum())}, mes_notna={int(df['mes'].notna().sum())}, "
            f"depto_notna={int(df['departamento'].notna().sum())}, anios_df={sorted(df['anio'].dropna().unique().tolist())[:10]}), "
            f"len(oni)={len(oni)} (anios_oni={sorted(serie_oni['anio'].unique().tolist())[:10]})."
        )
    deptos = pd.DataFrame(
        {"departamento": pd.Series(sorted(base_p["departamento"].unique()), dtype="object")}
    )
    panel = deptos.merge(oni[["anio", "mes"]], how="cross")
    panel = panel.merge(conteo, on=["departamento", "anio", "mes"], how="left")
    panel["estado"] = np.where(panel["conteo"].notna(), "con_registros", "ausente")
    panel = panel.merge(oni, on=["anio", "mes"], how="left")
    panel.to_csv(RES_DIR / "panel_depto_mes.csv", index=False, encoding="utf-8")

    p_mod = panel[panel["anio"] <= 2024].copy()
    p_mod["reporta"] = p_mod["estado"].eq("con_registros")
    p_mod["meses_rep_anio"] = p_mod.groupby(["departamento", "anio"])["reporta"].transform("sum")

    cobertura = p_mod.groupby("departamento")["reporta"].mean() * 100.0
    p_mod["pct_cobertura_depto"] = p_mod["departamento"].map(cobertura).round(1)
    p_mod["modelo1_depto"] = p_mod["pct_cobertura_depto"] >= 45.0

    conteos_k = {}
    for k in (4, 6, 8):
        estado_k = np.where(
            p_mod["reporta"],
            "con_registros",
            np.where(p_mod["meses_rep_anio"] >= k, "cero_probable", "ausente"),
        )
        p_mod[f"estado_K{k}"] = estado_k
        p_mod[f"conteo_K{k}"] = np.where(
            estado_k == "con_registros",
            p_mod["conteo"],
            np.where(estado_k == "cero_probable", 0.0, np.nan),
        )
        conteos_k[f"K_{k}"] = pd.Series(estado_k).value_counts().to_dict()

    p_mod.to_csv(RES_DIR / "panel_final.csv", index=False, encoding="utf-8")
    deptos_sel = sorted(p_mod.loc[p_mod["modelo1_depto"], "departamento"].unique())

    m_sub = p_mod[p_mod["modelo1_depto"]].copy()
    cmap = plt.get_cmap("YlOrRd").copy()
    cmap.set_bad("lightgray")

    n_sel = len(deptos_sel)
    ncols = 4 if n_sel > 10 else 5
    nrows = max(1, math.ceil(n_sel / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(4.5 * ncols, 4.0 * nrows), sharex=True, sharey=True)
    axes_flat = np.atleast_1d(axes).ravel()
    im = None
    for idx_ax, (dep, grp) in enumerate(m_sub.groupby("departamento")):
        ax = axes_flat[idx_ax]
        mat = grp.pivot(index="anio", columns="mes", values="conteo_K6").reindex(
            columns=range(1, 13)
        )
        im = ax.imshow(np.log1p(mat.values), cmap=cmap, aspect="auto")
        ax.set_title(TILDES_DEPARTAMENTOS.get(dep, dep), fontsize=10)
        ax.set_xticks(range(12))
        ax.set_xticklabels(range(1, 13), fontsize=8)
        ax.set_yticks(range(len(mat.index)))
        ax.set_yticklabels(mat.index, fontsize=7)

    for idx_vacio in range(n_sel, len(axes_flat)):
        axes_flat[idx_vacio].axis("off")

    if im is not None:
        fig.colorbar(im, ax=axes_flat[:n_sel], label="log(1 + registros reportados) | gris = ausente", shrink=0.82)
    fig.savefig(RES_DIR / "calendario_K6.png", dpi=200, bbox_inches="tight")
    plt.close(fig)

    metricas_panel = {
        "panel_completo_2002_2025_filas": int(len(panel)),
        "panel_completo_celdas_con_registros": int((panel["estado"] == "con_registros").sum()),
        "panel_completo_celdas_ausentes": int((panel["estado"] == "ausente").sum()),
        "repeticiones_restadas_en_panel": int(
            (panel["conteo"].fillna(0) - panel["conteo_sin_dup"].fillna(0)).sum()
        ),
        "panel_modelacion_2002_2024_filas": int(len(p_mod)),
        "umbral_cobertura_pct": 45.0,
        "numero_departamentos_modelo": int(len(deptos_sel)),
        "departamentos_modelo": deptos_sel,
        "distribucion_estados_regla_K": conteos_k,
    }
    return p_mod, metricas_panel


# ------------------------------------------------------------------------------
# 4. Integración de covariables climáticas locales (normal 1991-2020)
# ------------------------------------------------------------------------------
def localizar_tabla_climatica() -> Path | None:
    ruta = buscar_insumo(("clima", "era5", "chirps", "gldas", "gee"), (".csv", ".xlsx"))
    if ruta is not None:
        return ruta
    for p in listar_archivos_proyecto():
        if p.suffix.lower() in {".csv", ".txt", ""}:
            try:
                muestra = pd.read_csv(p, nrows=3)
                cols = " ".join(c.lower() for c in muestra.columns)
                if "precip" in cols and "temp" in cols:
                    return p
            except Exception:
                continue
    return None


def integrar_covariables_climaticas(panel_final: pd.DataFrame) -> tuple[pd.DataFrame, dict, bool]:
    """
    Calcula anomalías mensuales de temperatura (°C) y precipitación (100 mm)
    respecto al periodo 1991-2020, construye rezagos y asigna códigos DANE.
    Si no está presente clima_depto_mes.csv, prepara el panel con códigos DANE
    para ejecutar M1 y las fases ENOS sin interrumpir el flujo.
    """
    panel_clima = panel_final.copy()
    panel_clima["codigo_dane"] = panel_clima["departamento"].map(CODIGOS_DANE_DEPTO)

    m_serie = panel_clima[
        panel_clima["modelo1_depto"] & panel_clima["conteo_K6"].notna()
    ].copy()
    n_deptos_sel = int(m_serie["departamento"].nunique())
    m_serie["fecha"] = pd.to_datetime(
        dict(year=m_serie["anio"], month=m_serie["mes"], day=1)
    )
    serie_mensual = (
        m_serie.groupby("fecha")
        .agg(reportes=("conteo_K6", "sum"))
        .reset_index()
        .sort_values("fecha")
    )
    oni_serie = m_serie.drop_duplicates("fecha").set_index("fecha")["oni"].sort_index()

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(10, 5.8), sharex=True, gridspec_kw={"height_ratios": [2, 1]}
    )
    ax1.plot(serie_mensual["fecha"], serie_mensual["reportes"], color="#d62728", lw=1.1)
    ax1.set_ylabel(f"Registros reportados / mes\n({n_deptos_sel} departamentos)")
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    ax2.plot(oni_serie.index, oni_serie.values, color="black", lw=1.0)
    ax2.axhline(0.5, color="gray", ls="--", lw=0.8)
    ax2.axhline(-0.5, color="gray", ls="--", lw=0.8)
    ax2.fill_between(
        oni_serie.index,
        0.5,
        oni_serie.values,
        where=oni_serie.values >= 0.5,
        color="#d62728",
        alpha=0.4,
    )
    ax2.fill_between(
        oni_serie.index,
        -0.5,
        oni_serie.values,
        where=oni_serie.values <= -0.5,
        color="#1f77b4",
        alpha=0.4,
    )
    ax2.set_ylabel("ONI (°C)")
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    fig.tight_layout()
    fig.savefig(RES_DIR / "grafico_serie_ONI.png", dpi=200, bbox_inches="tight")
    plt.close(fig)

    ruta_clima = localizar_tabla_climatica()
    if ruta_clima is None:
        panel_clima.to_csv(RES_DIR / "panel_clima.csv", index=False, encoding="utf-8")
        metricas_clima = {
            "tabla_climatica_disponible": False,
            "aviso": "No se encontró clima_depto_mes.csv; se ejecutan M1 y fases ENOS. Copie clima_depto_mes.csv para habilitar M2.",
            "panel_clima_filas": int(len(panel_clima)),
            "departamentos_sin_codigo_dane": int(panel_clima["codigo_dane"].isna().sum()),
        }
        return panel_clima, metricas_clima, False

    clima = pd.read_excel(ruta_clima) if ruta_clima.suffix.lower() in {".xlsx", ".xls"} else pd.read_csv(ruta_clima, sep=None, engine="python")
    cols_cl_map = {norm_txt(c).lower(): c for c in clima.columns}
    col_depto_clima = next(
        (c for c in clima.columns if norm_txt(c) in {"ADM1_NAME", "DEPARTAMENTO", "DEPTO", "NOMBRE_DPT", "DEPARTAMENT"}),
        clima.columns[0],
    )
    col_anio_cl = next((cols_cl_map[k] for k in ("anio", "ano", "year") if k in cols_cl_map), None)
    col_mes_cl = next((cols_cl_map[k] for k in ("mes", "month") if k in cols_cl_map), None)
    col_prec_cl = next((cols_cl_map[k] for k in ("precip_mm", "precip", "precipitation", "pp_mm", "lluvia_mm") if k in cols_cl_map), None)
    col_temp_cl = next((cols_cl_map[k] for k in ("temp_c", "temp", "temperature", "tmean", "temp_media") if k in cols_cl_map), None)
    if not all((col_anio_cl, col_mes_cl, col_prec_cl, col_temp_cl)):
        raise ValueError(f"Columnas climáticas no reconocidas en {ruta_clima.name}: {list(clima.columns)}")

    clima = clima.copy()
    clima["anio"] = pd.to_numeric(clima[col_anio_cl], errors="coerce")
    clima["mes"] = pd.to_numeric(clima[col_mes_cl], errors="coerce")
    clima["precip_mm"] = pd.to_numeric(clima[col_prec_cl], errors="coerce")
    clima["temp_c"] = pd.to_numeric(clima[col_temp_cl], errors="coerce")
    clima = clima.dropna(subset=["anio", "mes", "precip_mm", "temp_c"])
    clima["anio"] = clima["anio"].astype(int)
    clima["mes"] = clima["mes"].astype(int)
    clima["departamento"] = clima[col_depto_clima].map(estandarizar_depto)
    clima = clima[clima["departamento"] != "BUENAVENTURA"].copy()

    bogota = clima[clima["departamento"] == "CUNDINAMARCA"].copy()
    bogota["departamento"] = "BOGOTA D.C."
    clima = pd.concat([clima, bogota], ignore_index=True)
    clima = clima[["departamento", "anio", "mes", "precip_mm", "temp_c"]]

    ref = clima[clima["anio"].between(1991, 2020)]
    normales = (
        ref.groupby(["departamento", "mes"])[["precip_mm", "temp_c"]]
        .mean()
        .rename(columns=lambda c: f"{c}_ref")
        .reset_index()
    )
    clima = clima.merge(normales, on=["departamento", "mes"])
    clima["precip_anom"] = (clima["precip_mm"] - clima["precip_mm_ref"]) / 100.0
    clima["temp_anom"] = clima["temp_c"] - clima["temp_c_ref"]

    clima = clima.sort_values(["departamento", "anio", "mes"]).reset_index(drop=True)
    grp = clima.groupby("departamento")
    clima["temp_anom_lag1"] = grp["temp_anom"].shift(1)
    clima["precip_anom_lag1"] = grp["precip_anom"].shift(1)
    clima["precip_acum3"] = (
        grp["precip_anom"].shift(1)
        + grp["precip_anom"].shift(2)
        + grp["precip_anom"].shift(3)
    )

    cols_clima = [
        "departamento",
        "anio",
        "mes",
        "precip_anom",
        "temp_anom",
        "temp_anom_lag1",
        "precip_anom_lag1",
        "precip_acum3",
    ]
    panel_clima = panel_clima.merge(
        clima[cols_clima], on=["departamento", "anio", "mes"], how="left"
    )
    panel_clima.to_csv(RES_DIR / "panel_clima.csv", index=False, encoding="utf-8")

    m_corr = panel_clima[panel_clima["modelo1_depto"] & panel_clima["conteo_K6"].notna()]
    corr_oni_temp = float(m_corr[["oni_lag1", "temp_anom_lag1"]].corr().iloc[0, 1])
    metricas_clima = {
        "tabla_climatica_disponible": True,
        "archivo_climatico": ruta_clima.name,
        "panel_clima_filas": int(len(panel_clima)),
        "panel_clima_columnas": int(panel_clima.shape[1]),
        "departamentos_sin_codigo_dane": int(panel_clima["codigo_dane"].isna().sum()),
        "filas_sin_clima_satelital": int(panel_clima["temp_anom_lag1"].isna().sum()),
        "correlacion_oni_lag1_temp_anom_lag1": round(corr_oni_temp, 4),
    }
    return panel_clima, metricas_clima, True


# ------------------------------------------------------------------------------
# 5. Modelación Binomial Negativa, diagnósticos y análisis de sensibilidad
# ------------------------------------------------------------------------------
def ajustar_nb(formula: str, datos: pd.DataFrame):
    return smf.negativebinomial(formula, datos).fit(
        disp=0,
        maxiter=300,
        cov_type="cluster",
        cov_kwds={"groups": datos["anio"].values},
    )


def ejecutar_modelos_y_sensibilidades(
    df_eventos: pd.DataFrame, panel_clima: pd.DataFrame, tiene_clima: bool
) -> dict:
    """
    Ajusta los modelos M1 (ONI), M2 (ONI + clima local, si clima_depto_mes.csv
    está disponible) y por fases ENOS sin redondeo intermedio, ejecuta pruebas de
    sobredispersión, VIF, Ljung-Box, bootstrap anual y sensibilidades.
    """
    def regla_k_serie(d: pd.DataFrame, col_conteo: str, k: int) -> np.ndarray:
        n = d[col_conteo]
        rep = n.fillna(0) > 0
        meses = rep.groupby([d["departamento"], d["anio"]]).transform("sum")
        return np.where(rep, n, np.where(meses >= k, 0.0, np.nan))

    vars_req = VARS_CLIMA if tiene_clima else ["oni_lag1"]

    m = panel_clima[panel_clima["modelo1_depto"]].copy()
    m["t"] = (m["anio"] - 2002) * 12 + m["mes"]
    m["t"] = (m["t"] - m["t"].mean()) / 120.0
    m["c_K6"] = regla_k_serie(m, "conteo", 6)
    m["c_K4"] = regla_k_serie(m, "conteo", 4)
    m["c_K8"] = regla_k_serie(m, "conteo", 8)
    m["c_sinrep"] = regla_k_serie(m, "conteo_sin_dup", 6)

    d0 = m.dropna(subset=["c_K6", "c_sinrep"] + vars_req).copy()
    if len(d0) == 0 or d0["departamento"].nunique() < 2 or d0["mes"].nunique() < 2:
        top_cob = (
            panel_clima.groupby("departamento")["pct_cobertura_depto"]
            .first()
            .sort_values(ascending=False)
            .head(15)
            .to_dict()
        )
        deptos_raw = df_eventos["departamento"].dropna().value_counts().head(10).to_dict()
        raise ValueError(
            f"Muestra vacía (filas d0={len(d0)}, filas m={len(m)}, filas panel_clima={len(panel_clima)}, "
            f"filas df_eventos={len(df_eventos)}). "
            f"Top departamentos en df_eventos: {deptos_raw}. "
            f"Top cobertura departamental (%): {top_cob}"
        )
    d0["c_K6"] = d0["c_K6"].astype(int)
    d0["c_sinrep"] = d0["c_sinrep"].astype(int)

    f_m1 = "c_K6 ~ C(departamento)*C(mes) + t + oni_lag1"
    mod_poisson = smf.glm(f_m1, d0, family=sm.families.Poisson()).fit()
    mod_nb_m1 = ajustar_nb(f_m1, d0)

    vif_dict = {}
    if tiene_clima:
        x_vif = sm.add_constant(d0[["oni_lag1", "temp_anom_lag1", "precip_acum3"]])
        vif_dict = {
            col: round(float(variance_inflation_factor(x_vif.values, idx)), 4)
            for idx, col in enumerate(x_vif.columns[1:], start=1)
        }

    mod_aditivo = ajustar_nb("c_K6 ~ C(departamento) + C(mes) + t + oni_lag1", d0)
    mu_hat = mod_nb_m1.predict(d0)
    alpha_hat = float(mod_nb_m1.params["alpha"])
    d0["resid_pearson"] = (d0["c_K6"] - mu_hat) / np.sqrt(mu_hat + alpha_hat * (mu_hat ** 2))
    ljung_box_p = {}
    for dep, grp in d0.sort_values(["anio", "mes"]).groupby("departamento"):
        r = grp["resid_pearson"].reset_index(drop=True)
        if len(r) > 20:
            lb = acorr_ljungbox(r, lags=[3], return_df=True)
            ljung_box_p[dep] = round(float(lb["lb_pvalue"].iloc[0]), 4)

    rng = np.random.default_rng(2026)
    anios_unicos = d0["anio"].unique()
    rr_boot = []
    for _ in range(500):
        muestra_anios = rng.choice(anios_unicos, size=len(anios_unicos), replace=True)
        b_df = pd.concat([d0[d0["anio"] == a] for a in muestra_anios], ignore_index=True)
        try:
            mod_b = smf.negativebinomial(
                "c_K6 ~ C(departamento) + C(mes) + t + oni_lag1", b_df
            ).fit(disp=0, maxiter=200)
            rr_boot.append(float(np.exp(mod_b.params["oni_lag1"])))
        except Exception:
            continue

    escenarios_tabla = [
        ("principal", "c_K6", d0),
        ("sin Bogota", "c_K6", d0[d0["departamento"] != "BOGOTA D.C."]),
        ("sin 2024", "c_K6", d0[d0["anio"] <= 2023]),
        ("sin repeticiones", "c_sinrep", d0),
    ]
    especificaciones = [("M1 (solo ONI)", "C(departamento)*C(mes) + t + oni_lag1", ["oni_lag1"])]
    if tiene_clima:
        especificaciones.extend(
            [
                (
                    "M2 principal",
                    "C(departamento)*C(mes) + t + oni_lag1 + temp_anom_lag1 + precip_acum3",
                    ["oni_lag1", "temp_anom_lag1", "precip_acum3"],
                ),
                (
                    "M2 + precip_lag1",
                    "C(departamento)*C(mes) + t + oni_lag1 + temp_anom_lag1 + precip_acum3 + precip_anom_lag1",
                    ["oni_lag1", "temp_anom_lag1", "precip_acum3", "precip_anom_lag1"],
                ),
            ]
        )

    filas_exactas = []
    beta_m2_ppal = None
    for esc, ycol, datos in escenarios_tabla:
        for mod_nom, rhs, vars_mod in especificaciones:
            mod = ajustar_nb(f"{ycol} ~ {rhs}", datos)
            ci = mod.conf_int()
            if esc == "principal" and mod_nom == "M2 principal":
                beta_m2_ppal = float(mod.params["oni_lag1"])
            for v in vars_mod:
                filas_exactas.append(
                    {
                        "escenario": esc,
                        "modelo": mod_nom,
                        "n": int(len(datos)),
                        "registros": int(datos[ycol].sum()),
                        "variable": v,
                        "beta": float(mod.params[v]),
                        "RR": float(np.exp(mod.params[v])),
                        "IC_inf": float(np.exp(ci.loc[v, 0])),
                        "IC_sup": float(np.exp(ci.loc[v, 1])),
                        "AIC": float(mod.aic),
                    }
                )

    res_exacto = pd.DataFrame(filas_exactas)
    res_exacto.to_csv(RES_DIR / "modelo2_resultados_exactos.csv", index=False, encoding="utf-8")

    def celda_formateada(esc: str, mod_nom: str, var: str) -> str:
        fila = res_exacto[
            (res_exacto["escenario"] == esc)
            & (res_exacto["modelo"] == mod_nom)
            & (res_exacto["variable"] == var)
        ].iloc[0]
        return f"{fmt_dec(fila['RR'])} ({fmt_dec(fila['IC_inf'])} a {fmt_dec(fila['IC_sup'])})"

    filas_tf = []
    for esc in ["principal", "sin Bogota", "sin 2024", "sin repeticiones"]:
        fila_tf = {
            "Escenario": esc,
            "n (filas)": int(
                res_exacto[
                    (res_exacto["escenario"] == esc)
                    & (res_exacto["modelo"] == "M1 (solo ONI)")
                ]["n"].iloc[0]
            ),
            "M1: ONI (rezago 1), RR por +1 °C": celda_formateada(
                esc, "M1 (solo ONI)", "oni_lag1"
            ),
        }
        if tiene_clima:
            fila_tf["M2: ONI (rezago 1), RR por +1 °C"] = celda_formateada(
                esc, "M2 principal", "oni_lag1"
            )
            fila_tf["M2: temperatura (mes previo), RR por +1 °C"] = celda_formateada(
                esc, "M2 principal", "temp_anom_lag1"
            )
            fila_tf["M2: lluvia acumulada 3 meses, RR por +100 mm"] = celda_formateada(
                esc, "M2 principal", "precip_acum3"
            )
        filas_tf.append(fila_tf)

    pd.DataFrame(filas_tf).to_csv(
        RES_DIR / "tabla_final_M1_vs_M2.csv", index=False, sep=";", encoding="utf-8-sig"
    )

    escenarios_amp = {
        "principal (K=6)": ("c_K6", m),
        "sin Bogota": ("c_K6", m[m["departamento"] != "BOGOTA D.C."]),
        "sin 2024": ("c_K6", m[m["anio"] <= 2023]),
        "sin repeticiones": ("c_sinrep", m),
        "K=4": ("c_K4", m),
        "K=8": ("c_K8", m),
        "desde 2009": ("c_K6", m[m["anio"] >= 2009]),
    }
    specs_sens = especificaciones[:2] if tiene_clima else especificaciones[:1]
    filas_sens = []
    for esc, (col_y, sub_m) in escenarios_amp.items():
        dd = sub_m.dropna(subset=[col_y] + vars_req).copy()
        dd["y"] = dd[col_y].astype(int)
        for mod_nom, rhs, vs in specs_sens:
            mod = ajustar_nb(f"y ~ {rhs}", dd)
            ci = mod.conf_int()
            for v in vs:
                filas_sens.append(
                    {
                        "escenario": esc,
                        "modelo": mod_nom,
                        "n": int(len(dd)),
                        "registros": int(dd["y"].sum()),
                        "variable": v,
                        "RR": round(float(np.exp(mod.params[v])), 6),
                        "IC_inf": round(float(np.exp(ci.loc[v, 0])), 6),
                        "IC_sup": round(float(np.exp(ci.loc[v, 1])), 6),
                        "convergio": bool(mod.mle_retvals["converged"]),
                    }
                )
    pd.DataFrame(filas_sens).to_csv(
        RES_DIR / "sensibilidades_modelo.csv", index=False, encoding="utf-8"
    )

    d_fases = d0.dropna(subset=["fase_lag1"]).copy()
    filas_fases = []
    for esc_f, sub_f in [("principal", d_fases), ("sin 2024", d_fases[d_fases["anio"] <= 2023])]:
        mf = ajustar_nb(
            "c_K6 ~ C(departamento)*C(mes) + t + C(fase_lag1, Treatment(reference='neutral'))",
            sub_f,
        )
        ci = mf.conf_int()
        for nom in mf.params.index:
            if "fase_lag1" in nom:
                et = nom.split("[T.")[1].rstrip("]")
                filas_fases.append(
                    {
                        "escenario": esc_f,
                        "n": int(len(sub_f)),
                        "contraste": f"{et} vs neutral",
                        "RR": round(float(np.exp(mf.params[nom])), 6),
                        "IC_inf": round(float(np.exp(ci.loc[nom, 0])), 6),
                        "IC_sup": round(float(np.exp(ci.loc[nom, 1])), 6),
                        "p_valor": round(float(mf.pvalues[nom]), 6),
                        "AIC": round(float(mf.aic), 2),
                    }
                )
    df_fases = pd.DataFrame(filas_fases)
    df_fases.to_csv(RES_DIR / "modelo_fases.csv", index=False, encoding="utf-8")

    cob_depto = panel_clima.groupby("departamento")["pct_cobertura_depto"].first()
    filas_corte = []
    for corte in (35, 40, 45, 50):
        deptos_c = sorted(cob_depto[cob_depto >= corte].index)
        sub_c = panel_clima[panel_clima["departamento"].isin(deptos_c)].copy()
        sub_c["t"] = (sub_c["anio"] - 2002) * 12 + sub_c["mes"]
        sub_c["t"] = (sub_c["t"] - sub_c["t"].mean()) / 120.0
        dd = sub_c.dropna(subset=["conteo_K6"] + vars_req).copy()
        dd["y"] = dd["conteo_K6"].astype(int)
        for mod_nom, rhs, vs in specs_sens:
            mod = ajustar_nb(f"y ~ {rhs}", dd)
            ci = mod.conf_int()
            for v in vs:
                filas_corte.append(
                    {
                        "corte_pct": corte,
                        "departamentos": int(len(deptos_c)),
                        "modelo": mod_nom,
                        "n": int(len(dd)),
                        "registros": int(dd["y"].sum()),
                        "variable": v,
                        "RR": round(float(np.exp(mod.params[v])), 6),
                        "IC_inf": round(float(np.exp(ci.loc[v, 0])), 6),
                        "IC_sup": round(float(np.exp(ci.loc[v, 1])), 6),
                        "convergio": bool(mod.mle_retvals["converged"]),
                    }
                )
    pd.DataFrame(filas_corte).to_csv(
        RES_DIR / "sensibilidad_corte.csv", index=False, encoding="utf-8"
    )

    pe = df_eventos[
        df_eventos["usar_principal"]
        & df_eventos["mes"].notna()
        & df_eventos["departamento"].notna()
        & df_eventos["anio"].notna()
    ].copy()
    pe["anio"] = pe["anio"].astype(int)
    pe["mes"] = pe["mes"].astype(int)
    pe["fecha_dt"] = pd.to_datetime(pe["fecha"], format="ISO8601", errors="coerce")
    mover = (
        pe["fecha_dt"].notna()
        & (pe["fecha_dt"].dt.year == pe["anio"])
        & (pe["fecha_dt"].dt.month != pe["mes"])
    )
    pe["mes_alt"] = pe["mes"]
    pe.loc[mover, "mes_alt"] = pe.loc[mover, "fecha_dt"].dt.month

    base_rejilla = m[["departamento", "anio", "mes", "t"] + vars_req].copy()
    filas_fecha = []
    for col_mes, et_fecha in [
        ("mes", "mes declarado (principal)"),
        ("mes_alt", "mes de la fecha (G-02)"),
    ]:
        c_tmp = (
            pe.groupby(["departamento", "anio", col_mes])
            .size()
            .rename("n_ev")
            .reset_index()
            .rename(columns={col_mes: "mes"})
        )
        d_tmp = base_rejilla.merge(c_tmp, on=["departamento", "anio", "mes"], how="left")
        d_tmp["rep"] = d_tmp["n_ev"].notna()
        d_tmp["meses_rep"] = d_tmp.groupby(["departamento", "anio"])["rep"].transform("sum")
        d_tmp["y"] = np.where(
            d_tmp["rep"], d_tmp["n_ev"], np.where(d_tmp["meses_rep"] >= 6, 0.0, np.nan)
        )
        dd = d_tmp.dropna(subset=["y"] + vars_req).copy()
        dd["y"] = dd["y"].astype(int)
        for mod_nom, rhs, vs in specs_sens:
            mod = ajustar_nb(f"y ~ {rhs}", dd)
            ci = mod.conf_int()
            for v in vs:
                filas_fecha.append(
                    {
                        "escenario": et_fecha,
                        "modelo": mod_nom,
                        "n": int(len(dd)),
                        "registros": int(dd["y"].sum()),
                        "variable": v,
                        "RR": round(float(np.exp(mod.params[v])), 6),
                        "IC_inf": round(float(np.exp(ci.loc[v, 0])), 6),
                        "IC_sup": round(float(np.exp(ci.loc[v, 1])), 6),
                        "convergio": bool(mod.mle_retvals["converged"]),
                    }
                )
    pd.DataFrame(filas_fecha).to_csv(
        RES_DIR / "sensibilidad_fecha.csv", index=False, encoding="utf-8"
    )

    oni_plot = res_exacto[res_exacto["variable"] == "oni_lag1"].copy()
    orden_esc = ["principal", "sin Bogota", "sin 2024", "sin repeticiones"]
    etiquetas_y = [
        f"Principal (n = {len(d0):,})".replace(",", "."),
        f"Sin Bogotá (n = {len(d0[d0['departamento'] != 'BOGOTA D.C.']):,})".replace(",", "."),
        f"Sin 2024 (n = {len(d0[d0['anio'] <= 2023]):,})".replace(",", "."),
        f"Sin repeticiones (n = {len(d0):,})".replace(",", "."),
    ]
    colores = {"M1 (solo ONI)": "#1f77b4", "M2 principal": "#d62728"}
    modelos_plot = ["M1 (solo ONI)", "M2 principal"] if tiene_clima else ["M1 (solo ONI)"]

    fig, ax = plt.subplots(figsize=(8.2, 5.0))
    for i, esc in enumerate(orden_esc):
        for j, mod_nom in enumerate(modelos_plot):
            r = oni_plot[
                (oni_plot["escenario"] == esc) & (oni_plot["modelo"] == mod_nom)
            ].iloc[0]
            offset = (j - 0.5) * 0.24 if len(modelos_plot) > 1 else 0.0
            ax.errorbar(
                r["RR"],
                i + offset,
                xerr=[[r["RR"] - r["IC_inf"]], [r["IC_sup"] - r["RR"]]],
                fmt="o",
                color=colores[mod_nom],
                capsize=3.5,
                markersize=6,
                label=mod_nom if i == 0 else None,
            )
    ax.axvline(1.0, color="gray", ls="--", lw=1.0)
    ax.set_yticks(range(len(orden_esc)))
    ax.set_yticklabels(etiquetas_y)
    ax.invert_yaxis()
    ax.set_xlabel("Razón de tasas (RR) por +1 °C de ONI (IC 95 %)")
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.legend(frameon=True)
    fig.tight_layout()
    fig.savefig(RES_DIR / "grafico_rr_oni.png", dpi=300, bbox_inches="tight")
    plt.close(fig)

    metricas_modelo = {
        "modelo_m2_ejecutado": tiene_clima,
        "numero_departamentos_muestra": int(d0["departamento"].nunique()),
        "muestra_principal_n": int(len(d0)),
        "muestra_principal_registros_reportados": int(d0["c_K6"].sum()),
        "sobredispersion_poisson_chi2": round(float(mod_poisson.pearson_chi2), 2),
        "sobredispersion_poisson_gl": int(mod_poisson.df_resid),
        "sobredispersion_poisson_chi2_gl": round(
            float(mod_poisson.pearson_chi2 / mod_poisson.df_resid), 2
        ),
        "aic_poisson_m1": round(float(mod_poisson.aic), 2),
        "aic_binomial_negativa_m1": round(float(mod_nb_m1.aic), 2),
        "aic_binomial_negativa_aditivo_m1": round(float(mod_aditivo.aic), 2),
        "parametro_dispersion_alpha_m1": round(alpha_hat, 4),
        "ljung_box_lag3_pvalores": ljung_box_p,
        "bootstrap_bloques_anuales_replicas": int(len(rr_boot)),
        "bootstrap_rr_mediana": round(float(np.median(rr_boot)), 4),
        "bootstrap_ic95": [
            round(float(np.percentile(rr_boot, 2.5)), 4),
            round(float(np.percentile(rr_boot, 97.5)), 4),
        ],
        "g02_registros_movidos_iso8601": int(mover.sum()),
        "exposicion_fases_lag1": {
            "filas": d_fases["fase_lag1"].value_counts().to_dict(),
            "anios_distintos": d_fases.groupby("fase_lag1")["anio"].nunique().to_dict(),
            "registros_reportados": d_fases.groupby("fase_lag1")["c_K6"].sum().astype(int).to_dict(),
        },
        "resultados_fases_enso": df_fases.to_dict(orient="records"),
    }
    if tiene_clima and beta_m2_ppal is not None:
        factor_contraste_25 = float(np.exp(beta_m2_ppal * 2.5))
        metricas_modelo["vif_modelo_m2"] = vif_dict
        metricas_modelo["beta_oni_m2_principal"] = round(beta_m2_ppal, 6)
        metricas_modelo["contraste_menos1_a_mas1_5_multiplicador"] = round(factor_contraste_25, 6)
        metricas_modelo["contraste_menos1_a_mas1_5_texto"] = fmt_dec(factor_contraste_25)

    return metricas_modelo


# ------------------------------------------------------------------------------
# 6. Consolidación del resumen de auditoría reproducible
# ------------------------------------------------------------------------------
def escribir_resumen_auditoria(
    metricas_auditoria: dict,
    metricas_panel: dict,
    metricas_clima: dict,
    metricas_modelo: dict,
) -> None:
    resumen = {
        "autores": [
            "Orlando Andrés Buitrago Reales",
            "Julián Andrés Maestre Santos",
            "Johan Armando Ceballos Canon",
        ],
        "fuente_oficial_datos": "IDEAM - Radicado No. 20265000185571 (27 de octubre de 2026)",
        "entorno_computacional": {
            "python": platform.python_version(),
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "statsmodels": statsmodels.__version__,
            "matplotlib": matplotlib.__version__,
        },
        "auditoria_y_calidad_registros_2002_2025": metricas_auditoria,
        "estructura_panel_departamental": metricas_panel,
        "covariables_climaticas": metricas_clima,
        "modelacion_y_sensibilidades": metricas_modelo,
    }
    (RES_DIR / "resumen_auditoria.json").write_text(
        json.dumps(resumen, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def imprimir_bloque(titulo: str) -> None:
    linea = "=" * 76
    print(f"\n{linea}\n{titulo}\n{linea}")


def main() -> None:
    imprimir_bloque("1. INGESTA Y AUDITORÍA DE CALIDAD DE REGISTROS (2002–2025)")
    df_eventos, m_auditoria = consolidar_y_auditar_registros()
    print(f"  - Filas totales leídas en libros originales : {m_auditoria['total_filas_leidas']:,}")
    print(f"  - Filas excluidas por solapamiento 2010    : {m_auditoria['filas_excluidas_solapamiento_2010']:,}")
    print(f"  - Registros escenario principal (2002–2025): {m_auditoria['registros_escenario_principal']:,}")
    print(f"  - Sin mes recuperable                      : {m_auditoria['registros_sin_mes_recuperable']:,}")
    print(
        f"  - Control G-01 repeticiones (estricta / 34 cols): "
        f"{m_auditoria['g01_duplicados_estrictos_principal']:,} / "
        f"{m_auditoria['g01_duplicados_oficiales_unificados']:,}"
    )
    print(
        f"  - Control G-02 discrepancias fecha (mes / año)  : "
        f"{m_auditoria['g02_conflictos_mes_fecha']:,} / {m_auditoria['g02_conflictos_anio_fecha']:,}"
    )
    print(
        f"  - Control G-05 coords DMS rescatadas / plausibles: "
        f"{m_auditoria['g05_coordenadas_dms_recuperadas']:,} / "
        f"{m_auditoria['con_coords_decimales_plausibles']:,}"
    )
    print(
        f"  - Controles G-07 a G-10 (AP / sin mpio / sin depto+mpio / sin DIVIPOLA): "
        f"{m_auditoria['g07_area_protegida_con_texto_valido']:,} / "
        f"{m_auditoria['g08_departamento_sin_municipio']:,} / "
        f"{m_auditoria['g09_sin_departamento_ni_municipio']:,} / "
        f"{m_auditoria['g10_sin_codigo_divipola_mgn2025']:,}"
    )

    imprimir_bloque("2. DISTRIBUCIÓN DE ÁREA AFECTADA (HA) Y COLAS PESADAS")
    print(f"  - Registros con área > 0 ha  : {m_auditoria['registros_area_positiva']:,}")
    print(f"  - Registros con área == 0 ha : {m_auditoria['registros_area_cero']:,}")
    print(f"  - Área total acumulada (ha)  : {m_auditoria['area_total_acumulada_ha']:,.2f}")
    print(
        f"  - Mediana / P90 / P99 / Máx  : "
        f"{m_auditoria['area_mediana_ha']:,.2f} / {m_auditoria['area_p90_ha']:,.2f} / "
        f"{m_auditoria['area_p99_ha']:,.2f} / {m_auditoria['area_maxima_ha']:,.2f} ha"
    )
    print(
        f"  - Concentración Top 10% / Top 1%: "
        f"{m_auditoria['participacion_area_top10_pct']:.2f}% / "
        f"{m_auditoria['participacion_area_top1_pct']:.2f}% del área total"
    )

    imprimir_bloque("3. INTEGRACIÓN ONI, EXPLORACIÓN REGIONAL Y CARTOGRAFÍA")
    serie_oni = integrar_oni_y_generar_exploracion(df_eventos)
    fases_cnt = serie_oni["fase_episodio"].value_counts().to_dict()
    print(f"  - Meses en serie ONI (2002–2025): {len(serie_oni)} -> {fases_cnt}")
    print("  - Figuras generadas: exploracion.png, tamanos_region_ENSO.png, sensibilidad_ampliada_v3_curva.png")
    if (RES_DIR / "mapa_departamentos.png").exists():
        print(
            "  - Mapas coropléticos: mapa_departamentos.png, "
            "mapa_densidad_departamentos.png, mapa_densidad_area_departamentos.png"
        )

    imprimir_bloque("4. PANEL DEPARTAMENTO × MES Y REGLA DE COBERTURA ANUAL (K)")
    panel_final, m_panel = construir_panel_departamental(df_eventos, serie_oni)
    print(
        f"  - Celdas panel completo (2002–2025): {m_panel['panel_completo_2002_2025_filas']:,} "
        f"(con registros: {m_panel['panel_completo_celdas_con_registros']:,}, "
        f"ausentes: {m_panel['panel_completo_celdas_ausentes']:,})"
    )
    print(
        f"  - Departamentos seleccionados (cobertura >= {m_panel['umbral_cobertura_pct']:.0f}%): "
        f"{m_panel['numero_departamentos_modelo']} -> {', '.join(m_panel['departamentos_modelo'])}"
    )
    print(f"  - Estados bajo regla K=6 (2002–2024): {m_panel['distribucion_estados_regla_K']['K_6']}")

    imprimir_bloque("5. COVARIABLES CLIMÁTICAS LOCALES (NORMAL 1991–2020)")
    panel_clima, m_clima, tiene_clima = integrar_covariables_climaticas(panel_final)
    if tiene_clima:
        print(f"  - Fuente climática integrada: {m_clima['archivo_climatico']}")
        print(
            f"  - Correlación ONI(t-1) vs anomalía temperatura(t-1): "
            f"{m_clima['correlacion_oni_lag1_temp_anom_lag1']:.4f}"
        )
    else:
        print(f"  - Aviso: {m_clima['aviso']}")

    imprimir_bloque("6. MODELACIÓN BINOMIAL NEGATIVA, DIAGNÓSTICOS Y SENSIBILIDADES")
    m_modelo = ejecutar_modelos_y_sensibilidades(df_eventos, panel_clima, tiene_clima)
    print(
        f"  - Muestra principal (K=6, {m_modelo['numero_departamentos_muestra']} deptos): "
        f"n = {m_modelo['muestra_principal_n']:,} filas "
        f"({m_modelo['muestra_principal_registros_reportados']:,} registros)"
    )
    print(
        f"  - Sobredispersión Poisson (chi2/gl): {m_modelo['sobredispersion_poisson_chi2_gl']:.2f} | "
        f"AIC Poisson: {m_modelo['aic_poisson_m1']:,.2f} vs AIC NB M1: {m_modelo['aic_binomial_negativa_m1']:,.2f}"
    )
    print(
        f"  - Bootstrap bloques anuales (500 réplicas) RR M1: "
        f"{m_modelo['bootstrap_rr_mediana']:.4f} "
        f"(IC 95%: {m_modelo['bootstrap_ic95'][0]:.4f} a {m_modelo['bootstrap_ic95'][1]:.4f})"
    )
    if tiene_clima:
        print(f"  - VIF modelo M2: {m_modelo['vif_modelo_m2']}")
        print(
            f"  - Contraste ONI -1,0 °C a +1,5 °C en M2: "
            f"multiplicador = {m_modelo['contraste_menos1_a_mas1_5_texto']}x"
        )
    print("\n  --- Tabla resumen M1 vs M2 (tabla_final_M1_vs_M2.csv) ---")
    tf_print = pd.read_csv(RES_DIR / "tabla_final_M1_vs_M2.csv", sep=";")
    print(tf_print.to_string(index=False))

    escribir_resumen_auditoria(m_auditoria, m_panel, m_clima, m_modelo)
    imprimir_bloque(f"PROCESAMIENTO FINALIZADO — TODOS LOS ARCHIVOS EN: {RES_DIR}")


if __name__ == "__main__":
    main()