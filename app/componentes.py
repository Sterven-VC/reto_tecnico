import json

import pandas as pd
import streamlit as st

APEX_JS = "https://cdn.jsdelivr.net/npm/apexcharts@3.54.1/dist/apexcharts.min.js"
JQUERY_JS = "https://code.jquery.com/jquery-3.7.1.min.js"
DT_JS = "https://cdn.datatables.net/2.1.8/js/dataTables.min.js"
DT_CSS = "https://cdn.datatables.net/2.1.8/css/dataTables.dataTables.min.css"

AZUL = "#257de0"
NARANJA = "#f47230"
AGUA = "#00b894"
GRIS = "#9a9a9a"
TEXTO = "#191919"
TEXTO_2 = "#666666"
REJILLA = "#ececec"

LOCALE_ES = {
    "name": "es",
    "options": {
        "months": ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
                   "octubre", "noviembre", "diciembre"],
        "shortMonths": ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"],
        "days": ["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"],
        "shortDays": ["dom", "lun", "mar", "mié", "jue", "vie", "sáb"],
    },
}

FUENTE = "'Source Sans 3','Source Sans Pro',system-ui,-apple-system,'Segoe UI',Roboto,sans-serif"

ESTILO = f"""
<style>
  html, body {{ margin: 0; padding: 0; overflow: hidden; background: #ffffff; color: {TEXTO}; font-family: {FUENTE}; }}
  .titulo {{ font-size: 15px; font-weight: 600; margin: 4px 0 0 2px; }}
  .nota {{ font-size: 13px; color: {TEXTO_2}; margin: 2px 0 0 2px; }}
</style>
"""

FORMATOS_JS = """
const F = {
  entero: v => v == null ? '' : Math.round(v).toLocaleString('es-PE'),
  dec1: v => v == null ? '' : Number(v).toLocaleString('es-PE', {minimumFractionDigits: 1, maximumFractionDigits: 1}),
  pct: v => v == null ? '' : Number(v).toLocaleString('es-PE', {maximumFractionDigits: 1}) + ' %',
  ton: v => v == null ? '' : Math.round(v).toLocaleString('es-PE') + ' t',
  min: v => v == null ? '' : Number(v).toLocaleString('es-PE', {maximumFractionDigits: 1}) + ' min',
  horas: v => v == null ? '' : Number(v).toLocaleString('es-PE', {maximumFractionDigits: 1}) + ' h',
};
"""


def _base(opciones: dict, alto: int) -> dict:
    o = json.loads(json.dumps(opciones, default=str))
    chart = o.setdefault("chart", {})
    chart.setdefault("height", alto)
    chart.setdefault("fontFamily", FUENTE)
    chart.setdefault("foreColor", TEXTO_2)
    chart.setdefault("toolbar", {"show": False})
    chart.setdefault("zoom", {"enabled": False})
    chart.setdefault("animations", {"enabled": False})
    chart.setdefault("locales", [LOCALE_ES])
    chart.setdefault("defaultLocale", "es")
    o.setdefault("grid", {"borderColor": REJILLA, "strokeDashArray": 0})
    o.setdefault("dataLabels", {"enabled": False})
    o.setdefault("legend", {"position": "top", "horizontalAlign": "left", "fontSize": "13px"})
    return o


def grafico(opciones: dict, alto: int = 320, titulo: str = "", nota: str = "",
            formato_y: str | None = None, formato_x: str | None = None) -> None:
    o = _base(opciones, alto)
    cabecera = ""
    extra = 0
    if titulo:
        cabecera += f'<div class="titulo">{titulo}</div>'
        extra += 24
    if nota:
        cabecera += f'<div class="nota">{nota}</div>'
        extra += 22
    html = f"""{ESTILO}{cabecera}<div id="g"></div>
<script src="{APEX_JS}"></script>
<script>
{FORMATOS_JS}
const o = {json.dumps(o, ensure_ascii=False)};
const fy = {json.dumps(formato_y)}, fx = {json.dumps(formato_x)};
const ejes = e => Array.isArray(e) ? e : [e];
if (fy) {{
  o.yaxis = o.yaxis || {{}};
  ejes(o.yaxis).forEach(a => {{ a.labels = a.labels || {{}}; a.labels.formatter = F[fy]; }});
  o.tooltip = o.tooltip || {{}}; o.tooltip.y = {{formatter: F[fy]}};
}}
if (fx) {{
  o.xaxis = o.xaxis || {{}}; o.xaxis.labels = o.xaxis.labels || {{}}; o.xaxis.labels.formatter = F[fx];
  if (o.plotOptions && o.plotOptions.bar && o.plotOptions.bar.horizontal) {{
    o.tooltip = o.tooltip || {{}}; o.tooltip.x = o.tooltip.x || {{}};
    o.tooltip.y = {{formatter: F[fx]}};
  }}
}}
new ApexCharts(document.querySelector('#g'), o).render();
</script>"""
    st.iframe(html, height=alto + extra + 16)


IDIOMA_DT = {
    "search": "Buscar:",
    "lengthMenu": "_MENU_ filas",
    "info": "_START_ a _END_ de _TOTAL_",
    "infoEmpty": "Sin filas",
    "infoFiltered": "(de _MAX_)",
    "zeroRecords": "Sin resultados",
    "emptyTable": "Sin datos",
    "paginate": {"first": "«", "last": "»", "next": "›", "previous": "‹"},
}


def tabla(df: pd.DataFrame, decimales: dict | None = None, filas: int = 10, orden: tuple | None = None,
          titulo: str = "", nota: str = "", buscar: bool = True) -> None:
    decimales = decimales or {}
    cols = []
    for c in df.columns:
        es_num = pd.api.types.is_numeric_dtype(df[c]) and not pd.api.types.is_bool_dtype(df[c])
        cols.append({"t": str(c), "num": bool(es_num), "dec": decimales.get(c, 0 if es_num else None)})
    datos = df.astype(object).where(df.notna(), None).values.tolist()
    spec = {"cols": cols, "rows": datos}
    orden_js = [[list(df.columns).index(orden[0]), orden[1]]] if orden else []
    visibles = min(len(df), filas)
    alto = 32 * visibles + 52 + (44 if buscar else 0) + (44 if len(df) > filas else 0)
    cabecera = ""
    if titulo:
        cabecera += f'<div class="titulo">{titulo}</div>'
        alto += 24
    if nota:
        cabecera += f'<div class="nota">{nota}</div>'
        alto += 22
    paginar = len(df) > filas
    html = f"""{ESTILO}
<link rel="stylesheet" href="{DT_CSS}">
<style>
  table.dataTable {{ font-size: 14px; }}
  table.dataTable th, table.dataTable td {{ white-space: nowrap; }}
  .marco {{ overflow-x: auto; }}
  table.dataTable thead th {{ font-weight: 600; color: {TEXTO}; border-bottom: 1px solid #d9d9d9; }}
  table.dataTable td {{ border-top: 1px solid #f0f0f0; }}
  .dt-container {{ font-size: 13px; color: {TEXTO_2}; padding: 0 2px; }}
  .dt-container .dt-search input {{ border: 1px solid #d9d9d9; border-radius: 6px; padding: 3px 8px; }}
</style>
{cabecera}
<div class="marco"><table id="t" class="display compact hover" style="width:100%"></table></div>
<script src="{JQUERY_JS}"></script>
<script src="{DT_JS}"></script>
<script>
const spec = {json.dumps(spec, ensure_ascii=False, default=str)};
const columnas = spec.cols.map(c => ({{
  title: c.t,
  className: c.num ? 'dt-right' : 'dt-left',
  type: c.num ? 'num' : 'string',
  render: c.num ? DataTable.render.number(',', '.', c.dec) : null,
}}));
const dt = new DataTable('#t', {{
  data: spec.rows, columns: columnas, pageLength: {filas}, order: {json.dumps(orden_js)},
  paging: {json.dumps({"buttons": 5} if paginar else False)}, info: {json.dumps(paginar)}, searching: {json.dumps(buscar)},
  lengthChange: false, autoWidth: false, language: {json.dumps(IDIOMA_DT, ensure_ascii=False)},
}});
const marco = document.querySelector('.marco');
let ancho = 0;
const ajustar = () => {{
  if (marco.clientWidth && marco.clientWidth !== ancho) {{ ancho = marco.clientWidth; dt.draw('page'); }}
  marco.style.overflowX = marco.scrollWidth - marco.clientWidth > 2 ? 'auto' : 'hidden';
}};
new ResizeObserver(ajustar).observe(marco);
ajustar();
</script>"""
    st.iframe(html, height=alto)
