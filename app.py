"""
Tablero ejecutivo · Arbolado urbano de Bogotá
Subdirección de Silvicultura, Flora y Fauna Silvestre — Secretaría Distrital de Ambiente
Prototipo de planeación y gestión del arbolado (Chapinero · Teusaquillo · Barrios Unidos)

Ejecutar:  streamlit run app.py
Datos:     python descargar_datos.py   (genera arbolado_bogota.csv, talas_bogota.csv, universo_especies.csv)
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

DIR = Path(__file__).parent

# ----------------------------------------------------------------- Paleta / estilo
# Todos los colores son explícitos: la app NO depende del tema del navegador ni del
# tema de Streamlit (claro/oscuro). .streamlit/config.toml fija además base="dark".
BG = "#0d1611"          # fondo de página
SIDEBAR_BG = "#0a120d"  # fondo de barra lateral
SURFACE = "#14231a"     # tarjetas y paneles
INPUT_BG = "#1a2c21"    # cajas de entrada
BORDER = "#2a4434"
TEXT = "#e8efe9"        # contraste 15.9:1 sobre BG
TEXT_2 = "#a9bcaf"      # contraste 9.4:1 sobre BG
GRID = "rgba(232,239,233,0.10)"
ACCENT = "#3fae6a"
ACCENT_DARK = "#1f6b3f"  # botón/etiquetas con texto blanco (contraste 6.6:1)

ESTADOS = ["Bueno", "Regular", "Malo", "Crítico"]
COLOR_ESTADO = {"Bueno": "#0aac23", "Regular": "#fbb315", "Malo": "#f18a59", "Crítico": "#dc3c3d"}
TAM_ESTADO = {"Bueno": 4, "Regular": 4.5, "Malo": 6, "Crítico": 7.5}  # codificación secundaria
ICONO_ESTADO = {"Bueno": "●", "Regular": "◆", "Malo": "▲", "Crítico": "✖"}
SERIES = ["#338ced", "#e76624", "#00a888"]  # máximo 3 categorías en el mapa + "Otras"
OTRAS = "#6b7d72"
INTERV_ORDEN = ["Tala / sustitución", "Poda / manejo", "Tratamiento fitosanitario", "Seguimiento"]

st.set_page_config(page_title="Arbolado urbano · SDA Bogotá", page_icon="🌳", layout="wide")

st.markdown(f"""
<style>
  /* ---------- Base oscura forzada (independiente del tema del navegador/Streamlit) ---------- */
  :root {{color-scheme: dark;}}
  html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"],
  [data-testid="stHeader"], [data-testid="stBottom"] > div {{background-color:{BG} !important; color:{TEXT};}}
  [data-testid="stSidebar"], [data-testid="stSidebar"] > div {{background-color:{SIDEBAR_BG} !important;}}
  [data-testid="stSidebar"] {{border-right: 1px solid #1f3327;}}
  .stApp :is(h1, h2, h3, h4, h5, h6) {{color:{TEXT} !important;}}
  .stApp [data-testid="stMarkdownContainer"] :is(p, li, strong, b, em) {{color:{TEXT};}}
  .stApp [data-testid="stWidgetLabel"], .stApp [data-testid="stWidgetLabel"] * {{color:{TEXT} !important;}}
  .stApp [data-testid="stCaptionContainer"], .stApp [data-testid="stCaptionContainer"] * {{color:{TEXT_2} !important;}}
  .stApp hr {{border-color:{BORDER} !important; background-color:{BORDER} !important;}}
  .stApp [data-testid="stHeader"] :is(button, a, span, svg) {{color:{TEXT} !important; fill:{TEXT};}}
  .stApp [data-testid="stTooltipIcon"] svg, .stApp [data-testid="stTooltipHoverTarget"] svg {{color:{TEXT_2} !important;}}
  .stApp [data-testid="stSpinner"] * {{color:{TEXT} !important;}}

  /* Cajas de selección / multiselección y su menú desplegable */
  .stApp [data-baseweb="select"] > div {{background-color:{INPUT_BG} !important; border-color:{BORDER} !important;
      color:{TEXT} !important;}}
  .stApp [data-baseweb="select"] :is(input, div, span) {{color:{TEXT};}}
  .stApp [data-baseweb="select"] svg {{color:{TEXT_2} !important; fill:{TEXT_2} !important;}}
  .stApp [data-baseweb="tag"] {{background-color:{ACCENT_DARK} !important; border:1px solid {ACCENT};}}
  .stApp [data-baseweb="tag"] :is(span, svg) {{color:#ffffff !important; fill:#ffffff !important;}}
  [data-baseweb="popover"] :is(ul, li, [role="listbox"], [role="option"]) {{background-color:{INPUT_BG} !important;
      color:{TEXT} !important;}}
  [data-baseweb="popover"] [role="option"]:hover, [data-baseweb="popover"] [aria-selected="true"]
      {{background-color:{ACCENT_DARK} !important; color:#ffffff !important;}}

  /* Slider, radio, checkbox, toggle */
  .stApp [data-testid="stSliderThumbValue"], .stApp [data-testid="stSliderTickBarMin"],
  .stApp [data-testid="stSliderTickBarMax"] {{color:{TEXT} !important;}}
  .stApp [data-baseweb="slider"] [role="slider"] {{background-color:{ACCENT} !important;
      box-shadow: 0 0 0 2px {BG};}}
  .stApp label[data-baseweb="radio"] > div:first-child {{background-color:{INPUT_BG} !important;
      box-shadow: inset 0 0 0 1px {TEXT_2};}}
  .stApp label[data-baseweb="radio"]:has(input:checked) > div:first-child {{background-color:{ACCENT} !important;
      box-shadow:none;}}
  .stApp label[data-baseweb="radio"] > div:first-child > div {{background-color:{BG} !important;}}
  .stApp [data-testid="stRadio"] label p, .stApp [data-testid="stCheckbox"] label p,
  .stApp .stToggle label p {{color:{TEXT} !important;}}

  /* Botones (descarga) */
  .stApp .stDownloadButton button, .stApp [data-testid="stBaseButton-primary"] {{
      background-color:{ACCENT_DARK} !important; border:1px solid {ACCENT} !important; color:#ffffff !important;}}
  .stApp .stDownloadButton button:hover {{background-color:{ACCENT} !important; color:#06110a !important;}}
  .stApp .stDownloadButton button * {{color:inherit !important;}}
  .stApp .stDownloadButton button:disabled {{background-color:{INPUT_BG} !important; color:{TEXT_2} !important;
      border-color:{BORDER} !important;}}

  /* Mensajes info / warning / error */
  .stApp [data-testid="stAlertContainer"] {{background-color:#1d2a20 !important; border:1px solid {BORDER};}}
  .stApp [data-testid="stAlertContainer"] * {{color:{TEXT} !important;}}

  /* Atribución del mapa base (enlaces legibles sobre fondo oscuro) */
  .stApp .maplibregl-ctrl-attrib {{background-color:rgba(10,18,13,.85) !important; color:{TEXT_2} !important;}}
  .stApp .maplibregl-ctrl-attrib a {{color:{TEXT} !important; text-decoration:underline;}}

  /* Tabla: marco oscuro (las celdas se colorean con pandas Styler en el código) */
  .stApp [data-testid="stDataFrame"] {{background-color:{SURFACE}; border:1px solid {BORDER}; border-radius:8px;}}

  /* ---------- Componentes propios ---------- */
  .block-container {{padding-top: 1.6rem; padding-bottom: 2rem; max-width: 1500px;}}
  .encabezado {{display:flex; align-items:center; gap:16px; padding:18px 22px; border-radius:12px;
      background: linear-gradient(90deg,#123522 0%,#0f2419 60%,#0d1611 100%); border:1px solid #1f3a2a;}}
  .encabezado h1 {{font-size:1.55rem; margin:0; color:{TEXT}; font-weight:650; letter-spacing:-.01em;}}
  .stApp .encabezado p {{margin:2px 0 0 0; color:{TEXT_2} !important; font-size:.92rem;}}
  .sello {{font-size:2.2rem; line-height:1;}}
  .kpi {{background:{SURFACE}; border:1px solid #1f3327; border-radius:12px; padding:14px 16px 12px;
         height:100%;}}
  .kpi .lbl {{color:{TEXT_2} !important; font-size:.78rem; text-transform:uppercase; letter-spacing:.04em;}}
  .kpi .val {{color:{TEXT} !important; font-size:1.85rem; font-weight:650; line-height:1.15; margin-top:4px;
              font-variant-numeric: tabular-nums;}}
  .kpi .sub {{color:{TEXT_2} !important; font-size:.8rem; margin-top:2px;}}
  .kpi.alerta {{border-left:4px solid #dc3c3d;}}
  .kpi.ok {{border-left:4px solid {ACCENT};}}
  .tag-sim {{display:inline-block; font-size:.66rem; padding:1px 6px; border-radius:6px; margin-left:6px;
             background:#3a2f12; color:#fbb315; border:1px solid #5a4818; vertical-align:middle;
             text-transform:none; letter-spacing:0;}}
  .tag-real {{display:inline-block; font-size:.66rem; padding:1px 6px; border-radius:6px; margin-left:6px;
              background:#12321f; color:#6fd497; border:1px solid #1f5233; vertical-align:middle;
              text-transform:none; letter-spacing:0;}}
  h3 {{font-size:1.08rem !important; font-weight:600 !important; margin-bottom:.2rem !important;}}
  .stApp .nota {{color:{TEXT_2} !important; font-size:.8rem;}}
  .aviso {{background:#2a2410; border:1px solid #5a4818; color:#f3d48a; padding:10px 14px;
           border-radius:10px; font-size:.84rem;}}
  .stApp .aviso b {{color:#ffe7a8 !important;}}
</style>
""", unsafe_allow_html=True)


# ------------------------------------------------------------------------- Datos
@st.cache_data(show_spinner="Cargando arbolado…")
def cargar():
    df = pd.read_csv(DIR / "arbolado_bogota.csv", dtype={"codigo_arbol": str})
    df["estado_fitosanitario"] = pd.Categorical(df["estado_fitosanitario"], ESTADOS, ordered=True)
    talas = pd.read_csv(DIR / "talas_bogota.csv", dtype={"codigo_arbol": str})
    universo = pd.read_csv(DIR / "universo_especies.csv")
    return df, talas, universo


if not (DIR / "arbolado_bogota.csv").exists():
    st.error("No se encontró arbolado_bogota.csv. Ejecute primero: `python descargar_datos.py`")
    st.stop()

df, talas, universo = cargar()


HOVER = dict(bgcolor=SIDEBAR_BG, bordercolor=ACCENT, font=dict(color=TEXT, size=12))
MODEBAR = dict(bgcolor="rgba(13,22,17,0.7)", color=TEXT_2, activecolor=TEXT)


def layout_base(fig: go.Figure, alto: int, **kw) -> go.Figure:
    fig.update_layout(
        height=alto, margin=dict(l=8, r=16, t=30, b=36),
        paper_bgcolor=BG, plot_bgcolor=BG,          # fondo explícito: no depende del tema
        font=dict(color=TEXT, size=12), hoverlabel=HOVER, modebar=MODEBAR,
        legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0, bgcolor="rgba(0,0,0,0)",
                    font=dict(color=TEXT_2), traceorder="normal"),
        barcornerradius=4, **kw,
    )
    fig.update_xaxes(gridcolor=GRID, zeroline=False, color=TEXT_2, linecolor=BORDER,
                     tickfont=dict(color=TEXT_2), automargin=True)
    fig.update_yaxes(gridcolor="rgba(0,0,0,0)", zeroline=False, color=TEXT, linecolor=BORDER,
                     tickfont=dict(color=TEXT), automargin=True)
    return fig


CONFIG_PLOTLY = {"displaylogo": False, "modeBarButtonsToRemove": ["lasso2d", "select2d"]}

# ----------------------------------------------------------------------- Sidebar
with st.sidebar:
    st.markdown("### 🌳 Filtros")
    locs = st.multiselect("Localidad", sorted(df["localidad"].unique()),
                          default=sorted(df["localidad"].unique()))
    base_loc = df[df["localidad"].isin(locs)] if locs else df

    top_esp = base_loc["nombre_comun"].value_counts()
    especies = st.multiselect(
        "Especie (nombre común)", top_esp.index.tolist(),
        placeholder=f"Todas ({len(top_esp)} especies)",
        format_func=lambda e: f"{e}  ({top_esp[e]:,})",
    )
    estados = st.multiselect("Estado fitosanitario", ESTADOS, default=ESTADOS)
    origen = st.multiselect("Origen", ["Nativa", "Exótica", "Sin clasificar"],
                            default=["Nativa", "Exótica", "Sin clasificar"])
    h_min, h_max = float(df["altura_m"].min()), float(np.ceil(df["altura_m"].max()))
    rango_h = st.slider("Altura total (m)", h_min, h_max, (h_min, h_max), step=0.5)
    solo_interv = st.checkbox("Solo árboles que requieren intervención",
                              help="Excluye los árboles con intervención sugerida «Seguimiento».")

f = base_loc
if especies:
    f = f[f["nombre_comun"].isin(especies)]
f = f[f["estado_fitosanitario"].isin(estados) & f["origen"].isin(origen)
      & f["altura_m"].between(*rango_h)]
if solo_interv:
    f = f[f["intervencion_sugerida"] != "Seguimiento"]

t_f = talas[talas["localidad"].isin(locs or df["localidad"].unique())]
if especies:
    t_f = t_f[t_f["nombre_comun"].isin(especies)]

with st.sidebar:
    st.divider()
    st.markdown(f"**{len(f):,}** árboles en la selección")
    cols_cuadrilla = ["codigo_arbol", "nombre_comun", "nombre_cientifico", "localidad", "upz",
                      "emplazamiento", "altura_m", "dap_cm", "estado_fitosanitario",
                      "intervencion_sugerida", "amenaza_volcamiento", "latitud", "longitud"]
    salida = f[cols_cuadrilla].sort_values(
        ["estado_fitosanitario", "altura_m"], ascending=[False, False])
    st.download_button(
        "⬇️ Descargar CSV para cuadrillas", salida.to_csv(index=False).encode("utf-8-sig"),
        file_name="arbolado_filtrado_cuadrillas.csv", mime="text/csv",
        width="stretch", type="primary", disabled=f.empty,
    )
    st.caption("Ordenado por prioridad: estado más grave y mayor altura primero. "
               "Codificación UTF-8 compatible con Excel.")
    st.divider()
    st.caption("Fuente: Censo de Arbolado Urbano — Jardín Botánico de Bogotá (SIGAU / IDECA), "
               "servicio REST público. Licencia CC-BY 4.0.")

# ------------------------------------------------------------------------ Encabezado
st.markdown("""
<div class="encabezado">
  <div class="sello">🌳</div>
  <div>
    <h1>Arbolado urbano · Planeación y gestión silvicultural</h1>
    <p>Secretaría Distrital de Ambiente · Subdirección de Silvicultura, Flora y Fauna Silvestre ·
       Chapinero, Teusaquillo y Barrios Unidos</p>
  </div>
</div>""", unsafe_allow_html=True)

st.markdown(
    '<div class="aviso" style="margin-top:10px">⚠️ <b>Prototipo.</b> Especie, localidad, altura, '
    'emplazamiento, coordenadas, talas y amenaza de volcamiento son datos <b>reales</b> del SIGAU. '
    'El servicio público <b>no publica DAP ni estado fitosanitario</b>: esos dos campos (y la '
    'intervención derivada de ellos) están <b>simulados</b> y marcados con '
    '<span class="tag-sim">simulado</span>. Reemplácelos por los datos de campo antes de uso operativo.'
    '</div>', unsafe_allow_html=True)

if f.empty:
    st.warning("Ningún árbol cumple los filtros seleccionados. Amplíe la selección en la barra lateral.")
    st.stop()

# ----------------------------------------------------------------------------- KPIs
n = len(f)
univ_sel = universo[universo["localidad"].isin(locs or df["localidad"].unique())]
if especies:
    univ_sel = univ_sel[univ_sel["nombre_comun"].isin(especies)]
pct_nat = (f["origen"] == "Nativa").mean() * 100
pct_exo = (f["origen"] == "Exótica").mean() * 100
p = f["nombre_comun"].value_counts(normalize=True)
shannon = float(-(p * np.log(p)).sum())
pct_crit = f["estado_fitosanitario"].isin(["Malo", "Crítico"]).mean() * 100
n_crit = int((f["estado_fitosanitario"] == "Crítico").sum())


def kpi(col, etiqueta, valor, sub, clase="", tag="real"):
    t = '<span class="tag-sim">simulado</span>' if tag == "sim" else '<span class="tag-real">real</span>'
    col.markdown(f'<div class="kpi {clase}"><div class="lbl">{etiqueta}{t}</div>'
                 f'<div class="val">{valor}</div><div class="sub">{sub}</div></div>',
                 unsafe_allow_html=True)


st.write("")
k = st.columns(5)
kpi(k[0], "Individuos analizados", f"{n:,}",
    f"muestra de {univ_sel['arboles_censo'].sum():,} árboles censados", "ok")
kpi(k[1], "Nativas / exóticas", f"{pct_nat:.0f}% / {pct_exo:.0f}%",
    f"{f['nombre_comun'].nunique()} especies · Shannon H′ {shannon:.2f}")
kpi(k[2], "Estado malo o crítico", f"{pct_crit:.1f}%",
    f"{n_crit:,} árboles en estado crítico", "alerta", tag="sim")
kpi(k[3], "Altura / DAP promedio", f"{f['altura_m'].mean():.1f} m · {f['dap_cm'].mean():.0f} cm",
    f"mediana altura {f['altura_m'].median():.1f} m · DAP simulado", tag="sim")
kpi(k[4], "Talas ejecutadas", f"{len(t_f):,}",
    f"registradas {int(t_f['anio_tala'].min()) if len(t_f) else '–'}–"
    f"{int(t_f['anio_tala'].max()) if len(t_f) else '–'} · "
    f"{int(f['amenaza_volcamiento'].sum())} en amenaza de volcamiento")

# ---------------------------------------------------------------------------- Mapa
st.write("")
c_mapa, c_lado = st.columns([1.75, 1], gap="large")

with c_mapa:
    cab = st.columns([1.4, 1, 1])
    cab[0].markdown("### Mapa georreferenciado")
    color_por = cab[1].radio("Color por", ["Estado fitosanitario", "Especie"],
                             horizontal=True, label_visibility="collapsed")
    ver_talas = cab[2].toggle("Mostrar talas ejecutadas", value=False)

    fig = go.Figure()
    if color_por == "Estado fitosanitario":
        for e in ESTADOS:  # orden: los graves se dibujan encima
            d = f[f["estado_fitosanitario"] == e]
            if d.empty:
                continue
            fig.add_trace(go.Scattermap(
                lat=d["latitud"], lon=d["longitud"], mode="markers",
                marker=dict(size=TAM_ESTADO[e], color=COLOR_ESTADO[e], opacity=.8),
                name=f"{e} ({len(d):,})",
                customdata=d[["nombre_comun", "altura_m", "dap_cm", "intervencion_sugerida", "codigo_arbol"]],
                hovertemplate="<b>%{customdata[0]}</b><br>Estado: " + e +
                              "<br>Altura: %{customdata[1]:.1f} m · DAP: %{customdata[2]:.0f} cm"
                              "<br>Intervención: %{customdata[3]}<br>Código: %{customdata[4]}<extra></extra>",
            ))
    else:
        top3 = f["nombre_comun"].value_counts().index[:3].tolist()
        grupos = [(s, SERIES[i]) for i, s in enumerate(top3)] + [("Otras especies", OTRAS)]
        etiqueta = f["nombre_comun"].where(f["nombre_comun"].isin(top3), "Otras especies")
        for nombre, color in reversed(grupos):
            d = f[etiqueta == nombre]
            if d.empty:
                continue
            fig.add_trace(go.Scattermap(
                lat=d["latitud"], lon=d["longitud"], mode="markers",
                marker=dict(size=6 if nombre != "Otras especies" else 4, color=color, opacity=.85),
                name=f"{nombre.split(',')[0]} ({len(d):,})",
                customdata=d[["nombre_comun", "altura_m", "estado_fitosanitario", "codigo_arbol"]],
                hovertemplate="<b>%{customdata[0]}</b><br>Altura: %{customdata[1]:.1f} m"
                              "<br>Estado: %{customdata[2]}<br>Código: %{customdata[3]}<extra></extra>",
            ))
    if ver_talas and len(t_f):
        fig.add_trace(go.Scattermap(
            lat=t_f["latitud"], lon=t_f["longitud"], mode="markers",
            marker=dict(size=11, color="#ffffff", symbol="circle", opacity=.95),
            name=f"Tala ejecutada ({len(t_f):,})",
            customdata=t_f[["nombre_comun", "fecha_tala", "codigo_arbol"]],
            hovertemplate="<b>Tala ejecutada</b><br>%{customdata[0]}<br>Fecha: %{customdata[1]}"
                          "<br>Código: %{customdata[2]}<extra></extra>",
        ))
    fig.update_layout(
        map=dict(style="carto-darkmatter", zoom=12.1 if len(set(f["localidad"])) > 1 else 12.8,
                 center=dict(lat=float(f["latitud"].mean()), lon=float(f["longitud"].mean()))),
        height=560, margin=dict(l=0, r=0, t=0, b=0), paper_bgcolor=BG, font=dict(color=TEXT),
        modebar=MODEBAR,
        legend=dict(x=.01, y=.99, bgcolor="rgba(10,18,13,.85)", bordercolor="#1f3327", borderwidth=1,
                    font=dict(color=TEXT, size=12)),
        hoverlabel=HOVER,
    )
    st.plotly_chart(fig, theme=None, config=CONFIG_PLOTLY)
    st.markdown('<div style="height:34px"></div><span class="nota">Estado fitosanitario <span class="tag-sim">simulado</span>. '
                'Tamaño del punto proporcional a la gravedad. Las talas ejecutadas son reales: '
                'el árbol talado se da de baja del censo, por eso se muestra como capa aparte.</span>',
                unsafe_allow_html=True)

with c_lado:
    st.markdown('### Intervención silvicultural sugerida <span class="tag-sim">simulado</span>',
                unsafe_allow_html=True)
    iv = f["intervencion_sugerida"].value_counts().reindex(INTERV_ORDEN).fillna(0)
    color_iv = ["#dc3c3d", "#f18a59", "#fbb315", ACCENT]
    fig_iv = go.Figure(go.Bar(
        x=iv.values, y=iv.index, orientation="h", marker_color=color_iv,
        text=[f"{v:,.0f}  ·  {v / n:.0%}" for v in iv.values], textposition="outside",
        textfont=dict(color=TEXT), cliponaxis=False,
        hovertemplate="%{y}: %{x:,} árboles<extra></extra>",
    ))
    layout_base(fig_iv, 230, showlegend=False, bargap=.35)
    fig_iv.update_yaxes(autorange="reversed")
    fig_iv.update_xaxes(showticklabels=False, showgrid=False, range=[0, iv.max() * 1.45])
    st.plotly_chart(fig_iv, theme=None, config=CONFIG_PLOTLY)

    st.markdown('### Estado fitosanitario por localidad <span class="tag-sim">simulado</span>',
                unsafe_allow_html=True)
    ct = pd.crosstab(f["localidad"], f["estado_fitosanitario"], normalize="index").reindex(
        columns=ESTADOS, fill_value=0) * 100
    fig_loc = go.Figure()
    for e in ESTADOS:
        fig_loc.add_trace(go.Bar(
            y=ct.index, x=ct[e], name=e, orientation="h", marker_color=COLOR_ESTADO[e],
            marker_line=dict(color=SURFACE, width=2),
            text=[f"{v:.0f}%" if v >= 8 else "" for v in ct[e]], textposition="inside",
            insidetextanchor="middle", textfont=dict(color="#0d1611", size=11),
            hovertemplate="%{y} · " + e + ": %{x:.1f}%<extra></extra>",
        ))
    layout_base(fig_loc, 250, barmode="stack", bargap=.4)
    fig_loc.update_layout(barcornerradius=0)
    fig_loc.update_xaxes(ticksuffix="%", range=[0, 100])
    st.plotly_chart(fig_loc, theme=None, config=CONFIG_PLOTLY)

# ---------------------------------------------------- Análisis de riesgo y mantenimiento
st.divider()
st.markdown("## Análisis de riesgo y mantenimiento")
r1, r2 = st.columns(2, gap="large")

with r1:
    st.markdown('### Especies con mayor proporción en mal estado <span class="tag-sim">simulado</span>',
                unsafe_allow_html=True)
    min_n = st.slider("Mínimo de individuos por especie", 10, 300, 40, step=10,
                      help="Evita que especies con pocos individuos distorsionen el ranking.")
    g = f.groupby("nombre_comun", observed=True)
    resumen = pd.DataFrame({
        "n": g.size(),
        "Malo": g["estado_fitosanitario"].apply(lambda s: (s == "Malo").mean() * 100),
        "Crítico": g["estado_fitosanitario"].apply(lambda s: (s == "Crítico").mean() * 100),
    })
    resumen = resumen[resumen["n"] >= min_n]
    resumen["total"] = resumen["Malo"] + resumen["Crítico"]
    top = resumen.sort_values("total", ascending=False).head(15).iloc[::-1]
    if top.empty:
        st.info("Ninguna especie alcanza el mínimo de individuos con los filtros actuales.")
    else:
        etiquetas = [s.split(",")[0] for s in top.index]
        fig_r = go.Figure()
        for e in ["Crítico", "Malo"]:
            fig_r.add_trace(go.Bar(
                y=etiquetas, x=top[e], name=f"{ICONO_ESTADO[e]} {e}", orientation="h",
                marker_color=COLOR_ESTADO[e], marker_line=dict(color=SURFACE, width=2),
                customdata=np.c_[top.index, top["n"], top["total"]],
                hovertemplate="<b>%{customdata[0]}</b><br>" + e +
                              ": %{x:.1f}%<br>Malo + crítico: %{customdata[2]:.1f}%"
                              "<br>Individuos: %{customdata[1]:,}<extra></extra>",
            ))
        fig_r.add_trace(go.Scatter(
            y=etiquetas, x=top["total"], mode="text", text=[f"  {v:.0f}%  (n={int(m):,})"
                                                           for v, m in zip(top["total"], top["n"])],
            textposition="middle right", textfont=dict(color=TEXT_2, size=11),
            showlegend=False, hoverinfo="skip",
        ))
        layout_base(fig_r, 470, barmode="stack", bargap=.3)
        fig_r.update_layout(barcornerradius=0)
        fig_r.update_xaxes(ticksuffix="%", range=[0, top["total"].max() * 1.35])
        st.plotly_chart(fig_r, theme=None, config=CONFIG_PLOTLY)

with r2:
    st.markdown('### Tasa de tala ejecutada por especie <span class="tag-real">real</span>',
                unsafe_allow_html=True)
    st.markdown('<span class="nota">Talas registradas en SIGAU por cada 1.000 árboles de la especie '
                '(en pie + talados), sobre el universo completo del censo de las localidades '
                'seleccionadas.</span>', unsafe_allow_html=True)
    min_u = st.slider("Mínimo de árboles censados por especie", 50, 2000, 300, step=50)
    t_esp = t_f.groupby("nombre_comun").size()
    u_esp = univ_sel.groupby("nombre_comun")["arboles_censo"].sum()
    tasa = pd.DataFrame({"talas": t_esp, "en_pie": u_esp}).fillna(0)
    tasa["base"] = tasa["talas"] + tasa["en_pie"]
    tasa = tasa[(tasa["base"] >= min_u) & (tasa["talas"] > 0)]
    tasa["tasa"] = tasa["talas"] / tasa["base"] * 1000
    top_t = tasa.sort_values("tasa", ascending=False).head(15).iloc[::-1]
    if top_t.empty:
        st.info("No hay talas registradas para las especies y localidades seleccionadas.")
    else:
        sci = talas.drop_duplicates("nombre_comun").set_index("nombre_comun")["nombre_cientifico"]
        fig_t = go.Figure(go.Bar(
            y=[s.split(",")[0] for s in top_t.index], x=top_t["tasa"], orientation="h",
            marker_color="#2f9e5b", marker_line=dict(color=SURFACE, width=2),
            text=[f"  {v:.1f}‰  ({int(t)} talas)" for v, t in zip(top_t["tasa"], top_t["talas"])],
            textposition="outside", textfont=dict(color=TEXT_2, size=11), cliponaxis=False,
            customdata=np.c_[top_t.index, sci.reindex(top_t.index).fillna("").values,
                             top_t["talas"], top_t["en_pie"]],
            hovertemplate="<b>%{customdata[0]}</b><br><i>%{customdata[1]}</i>"
                          "<br>Tasa: %{x:.2f} talas por 1.000 árboles"
                          "<br>Talas: %{customdata[2]:,} · En pie: %{customdata[3]:,}<extra></extra>",
        ))
        layout_base(fig_t, 470, showlegend=False, bargap=.3)
        fig_t.update_xaxes(ticksuffix="‰", range=[0, top_t["tasa"].max() * 1.4])
        st.plotly_chart(fig_t, theme=None, config=CONFIG_PLOTLY)

# ------------------------------------------------------------- Priorización de cuadrillas
st.divider()
st.markdown('### Árboles prioritarios para intervención <span class="tag-sim">estado simulado</span>',
            unsafe_allow_html=True)
prio = f[f["estado_fitosanitario"].isin(["Crítico", "Malo"]) | f["amenaza_volcamiento"]].copy()
prio["_orden"] = prio["amenaza_volcamiento"].astype(int) * 10 + prio["estado_fitosanitario"].cat.codes
prio = prio.sort_values(["_orden", "altura_m"], ascending=False)
tabla = prio[["codigo_arbol", "nombre_comun", "localidad", "upz", "emplazamiento", "altura_m", "dap_cm",
              "estado_fitosanitario", "intervencion_sugerida", "amenaza_volcamiento", "latitud",
              "longitud"]].head(500)
tabla["estado_fitosanitario"] = tabla["estado_fitosanitario"].astype(str)
tabla["amenaza_volcamiento"] = np.where(tabla["amenaza_volcamiento"], "⚠ Sí", "—")
# Colores de celda explícitos: la tabla se lee igual con cualquier tema.
estilo = (
    tabla.style
    .set_properties(**{"background-color": SURFACE, "color": TEXT})
    .map(lambda v: f"color: {COLOR_ESTADO.get(v, TEXT)}; font-weight: 600", subset=["estado_fitosanitario"])
    .map(lambda v: f"color: {'#fbb315' if v != '—' else TEXT_2}", subset=["amenaza_volcamiento"])
    .format({"altura_m": "{:.1f}", "dap_cm": "{:.0f}", "latitud": "{:.5f}", "longitud": "{:.5f}"})
)
st.dataframe(
    estilo,
    width="stretch", hide_index=True, height=320,
    column_config={
        "codigo_arbol": "Código", "nombre_comun": "Especie", "localidad": "Localidad", "upz": "UPZ",
        "emplazamiento": "Emplazamiento",
        "altura_m": "Altura (m)", "dap_cm": "DAP (cm)",
        "estado_fitosanitario": "Estado", "intervencion_sugerida": "Intervención",
        "amenaza_volcamiento": "Amenaza volcamiento",
        "latitud": "Lat", "longitud": "Lon",
    },
)
st.caption(f"{len(prio):,} árboles prioritarios (se muestran hasta 500). Orden: amenaza de volcamiento "
           "registrada → estado crítico → malo → mayor altura. Use el botón de la barra lateral para "
           "descargar el listado completo filtrado.")
