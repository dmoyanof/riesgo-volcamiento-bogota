# Tablero ejecutivo · Arbolado urbano de Bogotá (prototipo)

Subdirección de Silvicultura, Flora y Fauna Silvestre — SDA. Muestra de Chapinero, Teusaquillo y Barrios Unidos.

```bash
pip install -r requirements.txt
python descargar_datos.py      # opcional: vuelve a descargar del SIGAU (≈1 min)
streamlit run app.py
```

## Datos
| Archivo | Contenido | Origen |
|---|---|---|
| `arbolado_bogota.csv` | 18.009 árboles: muestra aleatoria de 6.000 por localidad + 9 en amenaza de volcamiento | `IDECA/CensoArbol` y `IDECA/Arbol_amenaza_volcamiento` (geoportal.jbb.gov.co) |
| `talas_bogota.csv` | 440 talas ejecutadas 2023–2026 con coordenadas | `SIGAU/ArboladoActividad/0` |
| `universo_especies.csv` | Conteo completo del censo (159.114 árboles) por localidad y especie | `IDECA/CensoArbol` (estadísticas) |

**Reales:** especie (común y científica), origen nativa/exótica (clasificación propia por nombre científico),
localidad, UPZ, emplazamiento, altura, coordenadas, fecha, talas y amenaza de volcamiento.

**Simulados (`dap_estado_simulados = True`):** `dap_cm`, `estado_fitosanitario` e `intervencion_sugerida`.
El servicio público del JBB no publica DAP ni estado fitosanitario. La simulación usa la altura real (alometría)
y señales reales de riesgo (género, altura, emplazamiento, tasa de tala de la especie, amenaza registrada).
Reemplazar con los datos de campo del SIGAU interno antes de cualquier uso operativo.

## Despliegue en Streamlit Community Cloud
- Suba también la carpeta oculta **`.streamlit/`** (con `config.toml`) en la **raíz del repositorio**.
  Finder y la carga web de GitHub omiten las carpetas que empiezan con punto: verifique con
  `git ls-files .streamlit` o en la página del repositorio.
- `config.toml` fija `base = "dark"`. Además, `app.py` define todos sus colores de forma explícita
  (CSS, tarjetas, tabla y gráficos), por lo que se mantiene oscuro y legible aunque el visitante
  cambie el tema desde ⋮ → Settings.
