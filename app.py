"""
app.py
Flask web application — wraps the business finder for deployment on Vercel.
"""
from __future__ import annotations

import io
import os
import sys

# Ensure project root is on the path (needed when running from api/ on Vercel)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import Flask, jsonify, render_template_string, request, send_file

import config
import exporter
import processor
import searcher as searcher_mod
import strategies

app = Flask(__name__)

# Reduced limits for web/serverless to stay within Vercel's timeout
WEB_MAX_PAGES = 2
WEB_DELAY     = 0.5

# ---------------------------------------------------------------------------
# HTML Template
# ---------------------------------------------------------------------------

HTML = """<!DOCTYPE html>
<html lang="es">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Buscador de Negocios Sin Web</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <style>
    .spinner { border: 3px solid #e5e7eb; border-top-color: #3b82f6; border-radius: 50%;
               width: 20px; height: 20px; animation: spin 0.8s linear infinite; display:inline-block; }
    @keyframes spin { to { transform: rotate(360deg); } }
    .fade-in { animation: fadeIn 0.4s ease-in; }
    @keyframes fadeIn { from { opacity:0; transform:translateY(8px); } to { opacity:1; transform:translateY(0); } }
  </style>
</head>
<body class="bg-gray-50 min-h-screen font-sans">

  <!-- Header -->
  <header class="bg-white border-b border-gray-200 shadow-sm">
    <div class="max-w-5xl mx-auto px-6 py-5 flex items-center gap-3">
      <div class="text-3xl">🔍</div>
      <div>
        <h1 class="text-xl font-bold text-gray-800">Buscador de Negocios Sin Página Web</h1>
        <p class="text-sm text-gray-500">Encuentra clientes potenciales que todavía no tienen presencia online</p>
      </div>
    </div>
  </header>

  <main class="max-w-5xl mx-auto px-6 py-8">

    <!-- Search card -->
    <div class="bg-white rounded-2xl shadow-sm border border-gray-200 p-6 mb-6">
      <h2 class="text-base font-semibold text-gray-700 mb-4">Nueva búsqueda</h2>
      <div class="flex flex-col sm:flex-row gap-3">
        <div class="flex-1">
          <label class="block text-xs font-medium text-gray-500 mb-1">Tipo de negocio</label>
          <input id="tipo" type="text" placeholder="ej: fontaneros, climatización, carpinteros…"
            class="w-full border border-gray-300 rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent" />
        </div>
        <div class="flex-1">
          <label class="block text-xs font-medium text-gray-500 mb-1">Ciudad</label>
          <input id="ciudad" type="text" placeholder="ej: Tenerife, Madrid, Barcelona…"
            class="w-full border border-gray-300 rounded-lg px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-blue-500 focus:border-transparent" />
        </div>
        <div class="flex items-end">
          <button id="btnBuscar" onclick="buscar()"
            class="bg-blue-600 hover:bg-blue-700 active:bg-blue-800 text-white font-semibold px-6 py-2.5 rounded-lg text-sm transition-colors w-full sm:w-auto flex items-center gap-2 justify-center">
            <span id="btnText">Buscar</span>
            <span id="btnSpinner" class="spinner hidden"></span>
          </button>
        </div>
      </div>
      <p id="errorMsg" class="text-red-500 text-sm mt-3 hidden"></p>
    </div>

    <!-- Results section (hidden until search) -->
    <div id="resultados" class="hidden fade-in">

      <!-- Stats bar -->
      <div id="statsBar" class="bg-blue-50 border border-blue-200 rounded-xl px-5 py-4 mb-4 flex flex-wrap gap-6 items-center">
        <div class="text-center">
          <div id="statSinWeb" class="text-2xl font-bold text-blue-700">–</div>
          <div class="text-xs text-blue-500 font-medium">Sin página web</div>
        </div>
        <div class="text-center">
          <div id="statTotal" class="text-2xl font-bold text-gray-600">–</div>
          <div class="text-xs text-gray-400 font-medium">Total encontrados</div>
        </div>
        <div class="text-center">
          <div id="statDedup" class="text-2xl font-bold text-gray-600">–</div>
          <div class="text-xs text-gray-400 font-medium">Tras deduplicar</div>
        </div>
        <div class="ml-auto flex gap-2">
          <button onclick="descargarCSV()"
            class="bg-green-600 hover:bg-green-700 text-white text-sm font-medium px-4 py-2 rounded-lg flex items-center gap-1.5 transition-colors">
            📄 CSV
          </button>
          <button onclick="descargarExcel()"
            class="bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-medium px-4 py-2 rounded-lg flex items-center gap-1.5 transition-colors">
            📊 Excel
          </button>
        </div>
      </div>

      <!-- Table -->
      <div class="bg-white rounded-2xl shadow-sm border border-gray-200 overflow-hidden">
        <div class="overflow-x-auto">
          <table class="w-full text-sm">
            <thead>
              <tr class="bg-gray-50 border-b border-gray-200">
                <th class="text-left px-4 py-3 font-semibold text-gray-600">#</th>
                <th class="text-left px-4 py-3 font-semibold text-gray-600">Nombre</th>
                <th class="text-left px-4 py-3 font-semibold text-gray-600">Dirección</th>
                <th class="text-left px-4 py-3 font-semibold text-gray-600">Teléfono</th>
                <th class="text-left px-4 py-3 font-semibold text-gray-600">Rating</th>
                <th class="text-left px-4 py-3 font-semibold text-gray-600">Categoría</th>
                <th class="text-left px-4 py-3 font-semibold text-gray-600">Maps</th>
              </tr>
            </thead>
            <tbody id="tabla"></tbody>
          </table>
        </div>
      </div>
    </div>

    <!-- Empty state -->
    <div id="sinResultados" class="hidden fade-in bg-yellow-50 border border-yellow-200 rounded-xl p-6 text-center">
      <div class="text-4xl mb-2">🤷</div>
      <p class="text-yellow-800 font-medium">No se encontraron negocios sin página web.</p>
      <p class="text-yellow-600 text-sm mt-1">Intenta con otros términos o una ciudad diferente.</p>
    </div>

  </main>

  <footer class="text-center text-xs text-gray-400 py-6">
    Powered by SerpAPI · Google Maps · Python
  </footer>

<script>
  let lastResults = [];

  async function buscar() {
    const tipo   = document.getElementById('tipo').value.trim();
    const ciudad = document.getElementById('ciudad').value.trim();
    const err    = document.getElementById('errorMsg');
    err.classList.add('hidden');

    if (!tipo || !ciudad) {
      err.textContent = 'Por favor rellena el tipo de negocio y la ciudad.';
      err.classList.remove('hidden');
      return;
    }

    // Loading state
    document.getElementById('btnText').textContent = 'Buscando…';
    document.getElementById('btnSpinner').classList.remove('hidden');
    document.getElementById('btnBuscar').disabled = true;
    document.getElementById('resultados').classList.add('hidden');
    document.getElementById('sinResultados').classList.add('hidden');

    try {
      const res = await fetch('/buscar', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ tipo, ciudad })
      });
      const data = await res.json();

      if (!res.ok || data.error) {
        throw new Error(data.error || 'Error en el servidor');
      }

      lastResults = data.results;
      renderResults(data.results, data.stats);
    } catch (e) {
      err.textContent = '⚠️ ' + e.message;
      err.classList.remove('hidden');
    } finally {
      document.getElementById('btnText').textContent = 'Buscar';
      document.getElementById('btnSpinner').classList.add('hidden');
      document.getElementById('btnBuscar').disabled = false;
    }
  }

  function renderResults(results, stats) {
    if (!results || results.length === 0) {
      document.getElementById('sinResultados').classList.remove('hidden');
      return;
    }

    document.getElementById('statSinWeb').textContent = stats.no_website ?? results.length;
    document.getElementById('statTotal').textContent  = stats.raw ?? '–';
    document.getElementById('statDedup').textContent  = stats.after_dedup ?? '–';

    const tbody = document.getElementById('tabla');
    tbody.innerHTML = '';
    results.forEach((r, i) => {
      const rating = r.rating ? `⭐ ${r.rating}` : '–';
      const phone  = r.phone  || '–';
      const addr   = r.address || '–';
      const cat    = r.type   || '–';
      const maps   = r.maps_url
        ? `<a href="${r.maps_url}" target="_blank" class="text-blue-600 hover:underline text-xs">Ver mapa</a>`
        : '–';
      const row = `<tr class="${i%2===0?'bg-white':'bg-gray-50'} border-b border-gray-100 hover:bg-blue-50 transition-colors">
        <td class="px-4 py-3 text-gray-400 text-xs">${i+1}</td>
        <td class="px-4 py-3 font-medium text-gray-800 max-w-[180px]">${esc(r.title||'')}</td>
        <td class="px-4 py-3 text-gray-500 text-xs max-w-[200px]">${esc(addr)}</td>
        <td class="px-4 py-3 text-gray-700 whitespace-nowrap">${esc(phone)}</td>
        <td class="px-4 py-3 text-gray-600 whitespace-nowrap">${rating}</td>
        <td class="px-4 py-3 text-gray-500 text-xs max-w-[160px]">${esc(cat)}</td>
        <td class="px-4 py-3">${maps}</td>
      </tr>`;
      tbody.insertAdjacentHTML('beforeend', row);
    });

    document.getElementById('resultados').classList.remove('hidden');
  }

  function esc(s) {
    return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
  }

  function descargarCSV() {
    if (!lastResults.length) return;
    fetch('/descargar/csv', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(lastResults)
    }).then(r => r.blob()).then(blob => {
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a'); a.href = url;
      a.download = 'negocios_sin_web.csv'; a.click();
    });
  }

  function descargarExcel() {
    if (!lastResults.length) return;
    fetch('/descargar/excel', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(lastResults)
    }).then(r => r.blob()).then(blob => {
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a'); a.href = url;
      a.download = 'negocios_sin_web.xlsx'; a.click();
    });
  }

  // Allow Enter key to trigger search
  document.addEventListener('keydown', e => {
    if (e.key === 'Enter') buscar();
  });
</script>
</body>
</html>
"""

# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template_string(HTML)


@app.route("/buscar", methods=["POST"])
def buscar():
    data = request.get_json(force=True, silent=True) or {}
    business_type = (data.get("tipo") or "").strip()
    city          = (data.get("ciudad") or "").strip()

    if not business_type or not city:
        return jsonify({"error": "Debes indicar el tipo de negocio y la ciudad."}), 400

    try:
        variants = strategies.build_query_variants(business_type, city)
        searcher = searcher_mod.MapsSearcher(
            api_key=config.SERPAPI_KEY,
            max_pages=WEB_MAX_PAGES,
            delay=WEB_DELAY,
        )
        all_raw = searcher.run_all_strategies(variants)
        results, stats = processor.process(all_raw)

        # Serialise: remove any non-JSON-safe values
        safe_results = []
        for r in results:
            safe_results.append({
                "title":    r.get("title", ""),
                "address":  r.get("address", ""),
                "phone":    r.get("phone", ""),
                "has_phone": r.get("has_phone", False),
                "rating":   r.get("rating"),
                "reviews":  r.get("reviews"),
                "type":     r.get("type", ""),
                "maps_url": r.get("maps_url", ""),
                "found_at": r.get("found_at", ""),
                "website":  r.get("website", ""),
            })

        return jsonify({"results": safe_results, "stats": stats})

    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.route("/descargar/csv", methods=["POST"])
def descargar_csv():
    records = request.get_json(force=True, silent=True) or []
    csv_str = exporter.to_csv_string(records)
    buf = io.BytesIO(csv_str.encode("utf-8-sig"))
    return send_file(
        buf,
        mimetype="text/csv",
        as_attachment=True,
        download_name="negocios_sin_web.csv",
    )


@app.route("/descargar/excel", methods=["POST"])
def descargar_excel():
    records = request.get_json(force=True, silent=True) or []
    xlsx_bytes = exporter.to_excel_bytes(records)
    buf = io.BytesIO(xlsx_bytes)
    return send_file(
        buf,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name="negocios_sin_web.xlsx",
    )


# ---------------------------------------------------------------------------
# Local dev server
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    app.run(debug=True, port=5000)
