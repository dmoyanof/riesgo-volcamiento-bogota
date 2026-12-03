"""
Descarga una muestra representativa del Censo de Arbolado Urbano de Bogotá
(Jardín Botánico de Bogotá - SIGAU / IDECA) y la guarda en arbolado_bogota.csv.

Fuentes (servicios REST públicos de ArcGIS, sin token):
  - Censo:      IDECA/CensoArbol/FeatureServer/0
  - Talas:      SIGAU/ArboladoActividad/FeatureServer/0   (talas ejecutadas; el árbol talado
                se da de baja del censo, por eso se guardan aparte en talas_bogota.csv)
  - Plantación: SIGAU/ArboladoActividad/FeatureServer/1   (solo para el diccionario de nombres científicos)
  - Amenaza:    IDECA/Arbol_amenaza_volcamiento/FeatureServer/0

IMPORTANTE: el servicio público NO publica DAP ni estado fitosanitario. Para que el
prototipo pueda mostrar esos indicadores se generan dos columnas SIMULADAS
(`dap_cm` y `estado_fitosanitario`), marcadas en la columna `dap_estado_simulados`.
Deben reemplazarse por los datos de campo del SIGAU interno antes de cualquier uso
operativo.

Salidas: arbolado_bogota.csv (muestra), talas_bogota.csv, universo_especies.csv (conteo
completo del censo por localidad y especie, para tasas).

Uso:  python descargar_datos.py [--por-localidad 6000] [--semilla 42]
"""
from __future__ import annotations

import argparse
import json
import time
import urllib.parse
import urllib.request

import numpy as np
import pandas as pd

BASE = "https://geoportal.jbb.gov.co/agc/rest/services"
CENSO = f"{BASE}/IDECA/CensoArbol/FeatureServer/0"
TALAS = f"{BASE}/SIGAU/ArboladoActividad/FeatureServer/0"
PLANTACIONES = f"{BASE}/SIGAU/ArboladoActividad/FeatureServer/1"
AMENAZA = f"{BASE}/IDECA/Arbol_amenaza_volcamiento/FeatureServer/0"

LOCALIDADES = {"02": "Chapinero", "12": "Barrios Unidos", "13": "Teusaquillo"}

CAMPOS_CENSO = [
    "Codigo_Arbol", "Nombre_Esp", "Altura_Total", "Tipo_Emplazamiento",
    "Codigo_UPZ", "Codigo_Localidad", "Fecha_Actualizacion",
    "Latitud", "Longitud", "Cod_sist_emplaz",
]

# Especies nativas de Colombia / región andina presentes en el arbolado de Bogotá
# (clasificación por nombre científico; lo no listado y conocido se marca exótica).
NATIVAS = {
    "Tecoma stans", "Lafoensia acuminata", "Salix humboldtiana", "Delostoma integrifolium",
    "Cestrum nocturnum", "Cestrum spp.", "Alnus acuminata", "Ficus soatensis",
    "Ficus americana", "Ficus tequendamae", "Oreopanax incisus", "Myrsine guianensis",
    "Myrcianthes leucoxyla", "Myrcianthes spp", "Myrcianthes rhopaloides", "Dodonaea viscosa",
    "Retrophyllum rospigliosii", "Citharexylum subflavescens", "Citharexylum montanum",
    "Citharexylum kunthianum", "Viburnum tinoides", "Quercus humboldtii", "Clusia multiflora",
    "Baccharis macrantha", "Baccharis latifolia", "Tibouchina lepidota", "Leandra subseriata",
    "Leandra subseriata Cogn", "Juglans neotropica", "Cedrela montana", "Abatia  parviflora",
    "Escallonia pendula", "Escallonia paniculata", "Escallonia myrtilloides", "Cecropia telenitida",
    "Cecropia peltata", "Billia rosea", "Myrcia popayanensis", "Myrcia splendens", "Senna viarum",
    "Senna multiglandulosa", "Senna pistaciifolia", "Ceroxylon alpinum", "Ceroxylon quindiuense",
    "Ceroxylon vogelianum", "Phyllanthus salviaefolius", "Phylantus sp", "Croton bogotanus",
    "Croton spp.", "Croton magdalenensis", "Handroanthus chrysanthus", "Handroanthus serratifolius",
    "Xylosma spiculiferum", "Morella pubescens", "Morella parvifolia", "Salvia Bogotensis",
    "Salvia tortuosa Kunth", "Dalea caerulea", "Duranta mutisii", "Vallea stipularis",
    "Caesalpinia spinosa", "Inga sp", "Inga edulis", "Inga bogotensis", "Posoqueria latifolia",
    "Geonoma undata", "Erythrina rubrinervia", "Symplocos theiformis", "Meriania nobilis",
    "Schefflera bogotensis", "Calliandra trinervia", "Podocarpus oleifolius", "Tabebuia rosea",
    "Solanum spp", "Hesperomeles heterophylla", "Bocconia frutescens", "Miconia ligustrina",
    "Prumnopitys montana", "Brunellia comocladifolia", "Cinchona pubescens", "Ilex kunthiana",
    "Smallanthus pyramidalis", "Lantana rugulosa Kunth", "Tephrosia sinapou",
    "Streptosolen jamesonii", "Ledenbergia seguierioides", "Clidemia hirta", "Tibouquina mollis",
    "Solanum oblongifolium", "Piper bogotense",
}

# Nombres comunes del censo que no aparecen en las capas de actividad.
EXTRA_CIENTIFICO = {
    "Tomatillo": "Solanum oblongifolium",
    "Cordoncillo": "Piper bogotense",
}

# Géneros con alta propensión a problemas fitosanitarios / volcamiento reportados
# en el arbolado bogotano (se usa solo para condicionar la simulación).
GENEROS_RIESGO = {
    "Acacia": 0.55, "Paraserianthes": 0.55, "Eucalyptus": 0.45, "Corymbia": 0.35,
    "Pinus": 0.45, "Cupressus": 0.40, "Fraxinus": 0.35, "Sambucus": 0.40,
    "Pittosporum": 0.20, "Prunus": 0.20, "Ficus": 0.15, "Salix": 0.30, "Populus": 0.30,
}

PALMAS = ("Ceroxylon", "Phoenix", "Washingtonia", "Archontophoenix", "Roystonea", "Yucca", "Geonoma")


# --------------------------------------------------------------------------- REST
def _post(url: str, params: dict, intentos: int = 4) -> dict:
    data = urllib.parse.urlencode({**params, "f": "json"}).encode()
    for i in range(intentos):
        try:
            req = urllib.request.Request(url, data=data, headers={"User-Agent": "arbolado-prototipo/1.0"})
            with urllib.request.urlopen(req, timeout=120) as r:
                out = json.loads(r.read().decode("utf-8"))
            if "error" in out:
                raise RuntimeError(out["error"])
            return out
        except Exception as e:  # noqa: BLE001
            if i == intentos - 1:
                raise
            print(f"  reintento {i + 1} ({e})")
            time.sleep(2 * (i + 1))
    return {}


def consultar_todo(layer: str, where: str, campos: list[str] | str = "*", lote: int = 1000) -> pd.DataFrame:
    """Pagina con resultOffset hasta traer todos los registros."""
    filas, offset = [], 0
    while True:
        out = _post(f"{layer}/query", {
            "where": where, "outFields": campos if isinstance(campos, str) else ",".join(campos),
            "returnGeometry": "false", "resultOffset": offset, "resultRecordCount": lote,
            "orderByFields": "OBJECTID",
        })
        feats = out.get("features", [])
        filas += [f["attributes"] for f in feats]
        if len(feats) < lote and not out.get("exceededTransferLimit"):
            break
        offset += len(feats)
    return pd.DataFrame(filas)


def dominio(layer: str, campo: str) -> dict:
    meta = _post(layer, {})
    for f in meta["fields"]:
        if f["name"] == campo and f.get("domain"):
            return {c["code"]: c["name"] for c in f["domain"].get("codedValues", [])}
    return {}


# ------------------------------------------------------------------------ Descarga
def diccionario_cientifico() -> dict:
    mapa = {}
    for capa in (TALAS, PLANTACIONES):
        out = _post(f"{capa}/query", {
            "where": "1=1", "groupByFieldsForStatistics": "NOMBRE_COMUN,NOMBRE_CIENTIFICO",
            "outStatistics": json.dumps([{"statisticType": "count", "onStatisticField": "OBJECTID",
                                          "outStatisticFieldName": "n"}]),
        })
        for f in out["features"]:
            a = f["attributes"]
            if a["NOMBRE_COMUN"] and a["NOMBRE_CIENTIFICO"]:
                d = mapa.setdefault(a["NOMBRE_COMUN"].strip(), {})
                d[a["NOMBRE_CIENTIFICO"].strip()] = d.get(a["NOMBRE_CIENTIFICO"].strip(), 0) + a["n"]
    return {k: max(v, key=v.get) for k, v in mapa.items()} | EXTRA_CIENTIFICO


def origen(cientifico: pd.Series) -> np.ndarray:
    conocido = cientifico.ne("Sin dato") & cientifico.ne("NN")
    return np.where(~conocido, "Sin clasificar", np.where(cientifico.isin(NATIVAS), "Nativa", "Exótica"))


def descargar_talas(cientifico: dict) -> pd.DataFrame:
    """Talas ejecutadas (reales). El árbol talado se da de baja del censo, por eso va aparte."""
    cods = ",".join(f"'{c}'" for c in LOCALIDADES)
    filas, offset = [], 0
    while True:
        out = _post(f"{TALAS}/query", {
            "where": f"CODIGO_LOCALIDAD IN ({cods})", "returnGeometry": "true", "outSR": 4326,
            "outFields": "CODIGO_ARBOL,NOMBRE_COMUN,NOMBRE_CIENTIFICO,CODIGO_LOCALIDAD,FECHA_ACTIVIDAD,ANIO_ACTIVIDAD",
            "resultOffset": offset, "resultRecordCount": 1000, "orderByFields": "OBJECTID",
        })
        for f in out["features"]:
            a = f["attributes"]
            filas.append({
                "codigo_arbol": str(a["CODIGO_ARBOL"]).strip(),
                "nombre_comun": (a["NOMBRE_COMUN"] or "Sin identificar").strip(),
                "nombre_cientifico": (a["NOMBRE_CIENTIFICO"] or "Sin dato").strip(),
                "localidad": LOCALIDADES.get(a["CODIGO_LOCALIDAD"]),
                "fecha_tala": pd.to_datetime(a["FECHA_ACTIVIDAD"], unit="ms").date() if a["FECHA_ACTIVIDAD"] else None,
                "anio_tala": a["ANIO_ACTIVIDAD"],
                "latitud": round(f["geometry"]["y"], 7), "longitud": round(f["geometry"]["x"], 7),
            })
        if not out.get("exceededTransferLimit"):
            break
        offset += len(out["features"])
    t = pd.DataFrame(filas).drop_duplicates("codigo_arbol")
    t["origen"] = origen(t["nombre_cientifico"])
    return t


def universo_especies() -> pd.DataFrame:
    """Conteo completo del censo por localidad y especie (denominador de las tasas)."""
    cods = ",".join(f"'{c}'" for c in LOCALIDADES)
    out = _post(f"{CENSO}/query", {
        "where": f"Codigo_Localidad IN ({cods})",
        "groupByFieldsForStatistics": "Codigo_Localidad,Nombre_Esp",
        "outStatistics": json.dumps([{"statisticType": "count", "onStatisticField": "OBJECTID",
                                      "outStatisticFieldName": "arboles_censo"}]),
    })
    u = pd.DataFrame([f["attributes"] for f in out["features"]])
    u["localidad"] = u.pop("Codigo_Localidad").map(LOCALIDADES)
    u["nombre_comun"] = u.pop("Nombre_Esp").fillna("Sin identificar").str.strip()
    return u.groupby(["localidad", "nombre_comun"], as_index=False)["arboles_censo"].sum()


def descargar(por_localidad: int, rng: np.random.Generator, cientifico: dict) -> pd.DataFrame:
    print("2) Muestra aleatoria estratificada por localidad…")
    partes = []
    for cod, nombre in LOCALIDADES.items():
        ids = _post(f"{CENSO}/query", {"where": f"Codigo_Localidad='{cod}'", "returnIdsOnly": "true"})["objectIds"]
        sel = rng.choice(ids, size=min(por_localidad, len(ids)), replace=False)
        print(f"   {nombre}: {len(ids):,} árboles en el censo → {len(sel):,} en la muestra")
        for i in range(0, len(sel), 500):
            out = _post(f"{CENSO}/query", {
                "objectIds": ",".join(map(str, sel[i:i + 500])),
                "outFields": ",".join(CAMPOS_CENSO), "returnGeometry": "false",
            })
            partes.append(pd.DataFrame([f["attributes"] for f in out["features"]]))
    df = pd.concat(partes, ignore_index=True)

    # Árboles en amenaza de volcamiento: capa propia (mismo esquema, con coordenadas).
    cods = ",".join(f"'{c}'" for c in LOCALIDADES)
    am = consultar_todo(AMENAZA, f"CodLocalidad IN ({cods})")
    print(f"3) Árboles en amenaza de volcamiento registrados: {len(am)}")
    if len(am):
        am = am.rename(columns={"CodUPZ": "Codigo_UPZ", "CodLocalidad": "Codigo_Localidad"})[CAMPOS_CENSO]
        am["_amenaza"] = True
        df = pd.concat([df, am], ignore_index=True)
    df["_amenaza"] = df.get("_amenaza", False)
    df["_amenaza"] = df["_amenaza"].astype("boolean").fillna(False).astype(bool)
    df["Codigo_Arbol"] = df["Codigo_Arbol"].astype(str).str.strip()
    df = df.sort_values("_amenaza", ascending=False).drop_duplicates("Codigo_Arbol")

    dom_empl = dominio(CENSO, "Tipo_Emplazamiento")
    dom_sist = dominio(CENSO, "Cod_sist_emplaz")
    out = pd.DataFrame({
        "codigo_arbol": df["Codigo_Arbol"],
        "nombre_comun": df["Nombre_Esp"].fillna("Sin identificar").str.strip(),
        "localidad": df["Codigo_Localidad"].map(LOCALIDADES),
        "upz": df["Codigo_UPZ"],
        "emplazamiento": df["Tipo_Emplazamiento"].map(dom_empl).fillna(df["Tipo_Emplazamiento"]),
        "sistema_emplazamiento": df["Cod_sist_emplaz"].map(dom_sist).fillna("Sin dato"),
        "altura_m": pd.to_numeric(df["Altura_Total"], errors="coerce").round(2),
        "fecha_actualizacion": pd.to_datetime(df["Fecha_Actualizacion"], unit="ms", errors="coerce").dt.date,
        "latitud": df["Latitud"], "longitud": df["Longitud"],
        "amenaza_volcamiento": df["_amenaza"].values,
    })
    out["nombre_cientifico"] = out["nombre_comun"].map(cientifico).fillna("Sin dato")
    out["origen"] = origen(out["nombre_cientifico"])
    return out.reset_index(drop=True)


# ------------------------------------------------------------------- Simulación
def simular_campos(df: pd.DataFrame, tasa_tala: pd.Series, rng: np.random.Generator) -> pd.DataFrame:
    """DAP y estado fitosanitario SIMULADOS (no publicados en el servicio abierto)."""
    n = len(df)
    genero = df["nombre_cientifico"].str.split().str[0].fillna("")
    h = df["altura_m"].clip(lower=0.3).fillna(df["altura_m"].median())

    # DAP: alometría potencial genérica DAP = 3.2·H^1.1 con ruido log-normal; palmas aparte.
    dap = 3.2 * h ** 1.1 * rng.lognormal(0, 0.22, n)
    es_palma = genero.isin(PALMAS)
    dap = np.where(es_palma, rng.normal(32, 6, n).clip(15, 55), dap)
    df["dap_cm"] = np.round(np.clip(dap, 1, 250), 1)

    # Estado fitosanitario: variable latente ordinal condicionada por señales reales.
    riesgo = (
        genero.map(GENEROS_RIESGO).fillna(0)
        + np.where(df["origen"].eq("Exótica"), 0.10, 0)
        + np.where(h > 15, 0.35, 0) + np.where(h > 22, 0.30, 0)
        + np.where(df["emplazamiento"].str.contains("Andén|Separador|Glorieta", case=False, na=False), 0.15, 0)
        # tasa real de tala de la especie (por 1.000 árboles) en las 3 localidades
        + 0.06 * df["nombre_comun"].map(tasa_tala).fillna(0).clip(upper=15)
        + np.where(df["amenaza_volcamiento"], 2.6, 0)
    )
    z = rng.normal(0, 1, n) + riesgo
    df["estado_fitosanitario"] = pd.cut(z, [-np.inf, 0.45, 1.35, 2.05, np.inf],
                                        labels=["Bueno", "Regular", "Malo", "Crítico"]).astype(str)

    interv = np.select(
        [df["estado_fitosanitario"].eq("Crítico") | df["amenaza_volcamiento"],
         df["estado_fitosanitario"].eq("Malo") | (df["altura_m"] > 18),
         df["estado_fitosanitario"].eq("Regular")],
        ["Tala / sustitución", "Poda / manejo", "Tratamiento fitosanitario"],
        default="Seguimiento",
    )
    df["intervencion_sugerida"] = interv
    df["dap_estado_simulados"] = True
    return df


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--por-localidad", type=int, default=6000)
    ap.add_argument("--semilla", type=int, default=42)
    a = ap.parse_args()
    rng = np.random.default_rng(a.semilla)

    print("1) Diccionario científico, universo del censo y talas ejecutadas…")
    cientifico = diccionario_cientifico()
    universo = universo_especies()
    talas = descargar_talas(cientifico)
    print(f"   universo: {universo['arboles_censo'].sum():,} árboles · talas: {len(talas)}")

    # Tasa real de tala por especie = talas / (en pie + talados) × 1.000
    t_esp = talas.groupby("nombre_comun").size()
    u_esp = universo.groupby("nombre_comun")["arboles_censo"].sum()
    tasa = (t_esp / (u_esp.reindex(t_esp.index).fillna(0) + t_esp) * 1000)
    tasa = tasa[(u_esp.reindex(tasa.index).fillna(0) + t_esp) >= 50]

    df = simular_campos(descargar(a.por_localidad, rng, cientifico), tasa, rng)
    df = df.dropna(subset=["latitud", "longitud"])
    cols = ["codigo_arbol", "nombre_comun", "nombre_cientifico", "origen", "localidad", "upz",
            "emplazamiento", "sistema_emplazamiento", "altura_m", "dap_cm", "estado_fitosanitario",
            "intervencion_sugerida", "amenaza_volcamiento", "fecha_actualizacion",
            "latitud", "longitud", "dap_estado_simulados"]
    df[cols].to_csv("arbolado_bogota.csv", index=False, encoding="utf-8")
    talas.to_csv("talas_bogota.csv", index=False, encoding="utf-8")
    universo.to_csv("universo_especies.csv", index=False, encoding="utf-8")
    print(f"\n✔ {len(df):,} registros → arbolado_bogota.csv · {len(talas)} talas → talas_bogota.csv")
    print(df["localidad"].value_counts().to_string())
    print(df["estado_fitosanitario"].value_counts(normalize=True).round(3).to_string())
    print(df["origen"].value_counts(normalize=True).round(3).to_string())


if __name__ == "__main__":
    main()
