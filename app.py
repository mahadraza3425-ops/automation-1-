"""
app.py
Flask web application — wraps the business finder for deployment on Vercel.
Includes Google Drive / Google Sheets integration via OAuth2.
"""
from __future__ import annotations

import io
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from flask import (
    Flask, jsonify, redirect, render_template_string,
    request, send_file, session, url_for,
)

import config
import enricher as enricher_mod
import exporter
import processor
import searcher as searcher_mod
import strategies

# -- Optional Google libraries (only needed when Drive is configured) --------
try:
    from google_auth_oauthlib.flow import Flow
    from google.oauth2.credentials import Credentials
    from googleapiclient.discovery import build
    from googleapiclient.http import MediaIoBaseUpload
    _GOOGLE_LIBS = True
except ImportError:
    _GOOGLE_LIBS = False

# ---------------------------------------------------------------------------
# App config
# ---------------------------------------------------------------------------
app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-key-change-in-production")

WEB_MAX_PAGES = 2
WEB_DELAY     = 0.5
WEB_MAX_ENRICH = min(config.MAX_ENRICH, 10)

GOOGLE_SCOPES = [
    "openid",
    "https://www.googleapis.com/auth/userinfo.email",
    "https://www.googleapis.com/auth/userinfo.profile",
    "https://www.googleapis.com/auth/drive.file",
    "https://www.googleapis.com/auth/spreadsheets",
]

# ---------------------------------------------------------------------------
# Google helpers
# ---------------------------------------------------------------------------

def google_configured() -> bool:
    return (
        _GOOGLE_LIBS
        and bool(os.environ.get("GOOGLE_CLIENT_ID"))
        and bool(os.environ.get("GOOGLE_CLIENT_SECRET"))
    )


def _make_flow(redirect_uri: str) -> "Flow":
    return Flow.from_client_config(
        {"web": {
            "client_id":     os.environ["GOOGLE_CLIENT_ID"],
            "client_secret": os.environ["GOOGLE_CLIENT_SECRET"],
            "auth_uri":      "https://accounts.google.com/o/oauth2/auth",
            "token_uri":     "https://oauth2.googleapis.com/token",
        }},
        scopes=GOOGLE_SCOPES,
        redirect_uri=redirect_uri,
    )


def _creds() -> "Credentials | None":
    tok = session.get("google_token")
    if not tok:
        return None
    return Credentials(
        token=tok["access_token"],
        refresh_token=tok.get("refresh_token"),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ.get("GOOGLE_CLIENT_ID"),
        client_secret=os.environ.get("GOOGLE_CLIENT_SECRET"),
        scopes=GOOGLE_SCOPES,
    )


def _upload_excel_to_drive(creds, records: list, filename: str) -> str:
    xlsx = exporter.to_excel_bytes(records)
    drive = build("drive", "v3", credentials=creds)
    media = MediaIoBaseUpload(
        io.BytesIO(xlsx),
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )
    f = drive.files().create(
        body={"name": filename},
        media_body=media,
        fields="id,webViewLink",
    ).execute()
    # Make readable by anyone with the link
    drive.permissions().create(
        fileId=f["id"],
        body={"type": "anyone", "role": "reader"},
    ).execute()
    return f.get("webViewLink", "")


def _create_google_sheet(creds, records: list, title: str) -> str:
    sheets = build("sheets", "v4", credentials=creds)

    # Create blank spreadsheet
    ss = sheets.spreadsheets().create(
        body={"properties": {"title": title}},
        fields="spreadsheetId,spreadsheetUrl",
    ).execute()
    sid = ss["spreadsheetId"]

    # Build rows
    headers = [
        "First Name", "Last Name", "Job Title", "Email", "LinkedIn Profile",
        "Company Name", "Phone", "Address", "Website",
        "Category", "Rating", "Reviews", "Google Maps URL", "Date Found",
    ]
    rows = [headers]
    for r in records:
        rows.append([
            r.get("first_name", ""),
            r.get("last_name", ""),
            r.get("job_title", ""),
            r.get("email", ""),
            r.get("linkedin_url", ""),
            r.get("title", ""),
            r.get("phone", ""),
            r.get("address", ""),
            r.get("website", ""),
            r.get("type", ""),
            str(r.get("rating") or ""),
            str(r.get("reviews") or ""),
            r.get("maps_url", ""),
            r.get("found_at", ""),
        ])

    # Write data
    sheets.spreadsheets().values().update(
        spreadsheetId=sid,
        range="A1",
        valueInputOption="USER_ENTERED",
        body={"values": rows},
    ).execute()

    # Format header row
    sheets.spreadsheets().batchUpdate(
        spreadsheetId=sid,
        body={"requests": [
            {
                "repeatCell": {
                    "range": {"sheetId": 0, "startRowIndex": 0, "endRowIndex": 1},
                    "cell": {"userEnteredFormat": {
                        "backgroundColor": {"red": 0.26, "green": 0.52, "blue": 0.96},
                        "textFormat": {
                            "bold": True,
                            "foregroundColor": {"red": 1.0, "green": 1.0, "blue": 1.0},
                        },
                    }},
                    "fields": "userEnteredFormat(backgroundColor,textFormat)",
                },
            },
            {
                "autoResizeDimensions": {
                    "dimensions": {"sheetId": 0, "dimension": "COLUMNS",
                                   "startIndex": 0, "endIndex": len(headers)},
                },
            },
            {
                "updateSheetProperties": {
                    "properties": {"sheetId": 0, "gridProperties": {"frozenRowCount": 1}},
                    "fields": "gridProperties.frozenRowCount",
                },
            },
        ]},
    ).execute()

    # Make publicly readable
    drive = build("drive", "v3", credentials=creds)
    drive.permissions().create(
        fileId=sid,
        body={"type": "anyone", "role": "reader"},
    ).execute()

    return ss.get("spreadsheetUrl", "")

# ---------------------------------------------------------------------------
# HTML Template
# ---------------------------------------------------------------------------

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Negocios Sin Página Web</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <style>
    .spinner{border:3px solid #e5e7eb;border-top-color:#3b82f6;border-radius:50%;
             width:20px;height:20px;animation:spin .8s linear infinite;display:inline-block;}
    @keyframes spin{to{transform:rotate(360deg);}}
    .fade-in{animation:fadeIn .4s ease-in;}
    @keyframes fadeIn{from{opacity:0;transform:translateY(8px);}to{opacity:1;transform:translateY(0);}}
    .toast{transition:opacity .3s;opacity:1;}
    .toast.hide{opacity:0;}
  </style>
</head>
<body class="bg-gray-50 min-h-screen font-sans">

<!-- Toast -->
<div id="toast" class="fixed bottom-6 right-6 z-50 hidden toast">
  <div id="toastBox" class="flex items-start gap-3 bg-white border rounded-xl shadow-lg px-5 py-4 max-w-sm">
    <span id="toastIcon" class="text-xl mt-0.5"></span>
    <div>
      <p id="toastMsg" class="text-sm font-medium text-gray-800"></p>
      <a id="toastLink" href="#" target="_blank"
         class="text-xs text-blue-600 hover:underline mt-1 hidden block">Abrir en Google →</a>
    </div>
    <button onclick="hideToast()" class="text-gray-400 hover:text-gray-600 ml-2 text-lg leading-none">&times;</button>
  </div>
</div>

<!-- Drive Modal -->
<div id="driveModal" class="fixed inset-0 bg-black/40 z-40 hidden flex items-center justify-center p-4">
  <div class="bg-white rounded-2xl shadow-xl w-full max-w-md p-6">
    <h3 class="text-lg font-bold text-gray-800 mb-1">Save to Google Drive</h3>
    <p class="text-sm text-gray-500 mb-5">Choose how to export <strong id="modalCount">0</strong> results.</p>
    <div class="grid grid-cols-2 gap-3 mb-5">
      <button onclick="subirDrive('sheet')"
        class="flex flex-col items-center gap-2 border-2 border-gray-200 hover:border-green-500 hover:bg-green-50
               rounded-xl p-4 transition-colors group">
        <span class="text-3xl">📊</span>
        <span class="text-sm font-semibold text-gray-700 group-hover:text-green-700">Google Sheets</span>
        <span class="text-xs text-gray-400 text-center">Editable spreadsheet in Google</span>
      </button>
      <button onclick="subirDrive('excel')"
        class="flex flex-col items-center gap-2 border-2 border-gray-200 hover:border-blue-500 hover:bg-blue-50
               rounded-xl p-4 transition-colors group">
        <span class="text-3xl">📁</span>
        <span class="text-sm font-semibold text-gray-700 group-hover:text-blue-700">Excel File</span>
        <span class="text-xs text-gray-400 text-center">Upload .xlsx to your Google Drive</span>
      </button>
    </div>
    <div class="flex justify-between items-center">
      <span id="modalUser" class="text-xs text-gray-400"></span>
      <button onclick="closeModal()"
        class="text-sm text-gray-500 hover:text-gray-700 px-4 py-2 rounded-lg hover:bg-gray-100">
        Cancel
      </button>
    </div>
  </div>
</div>

<!-- Header -->
<header class="bg-white border-b border-gray-200 shadow-sm">
  <div class="max-w-5xl mx-auto px-6 py-4 flex items-center gap-3">
    <div class="text-3xl">🔍</div>
    <div class="flex-1">
      <h1 class="text-xl font-bold text-gray-800">Negocios Sin Página Web</h1>
      <p class="text-sm text-gray-500">Encuentra empresas sin sitio web para contactar directamente</p>
    </div>
    <!-- Google Drive status (injected by JS) -->
    <div id="googleArea" class="hidden flex items-center gap-2">
      <div id="googleConnected" class="hidden items-center gap-2">
        <img id="googleAvatar" src="" alt="" class="w-7 h-7 rounded-full border border-gray-200" />
        <div class="text-right hidden sm:block">
          <p id="googleName" class="text-xs font-semibold text-gray-700 leading-tight"></p>
          <p id="googleEmail" class="text-xs text-gray-400 leading-tight"></p>
        </div>
        <a href="/google/logout"
           class="text-xs text-gray-400 hover:text-red-500 px-2 py-1 rounded hover:bg-red-50 transition-colors">
          Disconnect
        </a>
      </div>
      <a id="googleConnectBtn" href="/google/auth"
         class="hidden items-center gap-1.5 bg-white border border-gray-300 hover:border-blue-400
                text-gray-700 text-sm font-medium px-4 py-2 rounded-lg shadow-sm hover:shadow transition-all">
        <svg class="w-4 h-4" viewBox="0 0 24 24"><path fill="#4285F4" d="M22.56 12.25c0-.78-.07-1.53-.2-2.25H12v4.26h5.92c-.26 1.37-1.04 2.53-2.21 3.31v2.77h3.57c2.08-1.92 3.28-4.74 3.28-8.09z"/><path fill="#34A853" d="M12 23c2.97 0 5.46-.98 7.28-2.66l-3.57-2.77c-.98.66-2.23 1.06-3.71 1.06-2.86 0-5.29-1.93-6.16-4.53H2.18v2.84C3.99 20.53 7.7 23 12 23z"/><path fill="#FBBC05" d="M5.84 14.09c-.22-.66-.35-1.36-.35-2.09s.13-1.43.35-2.09V7.07H2.18C1.43 8.55 1 10.22 1 12s.43 3.45 1.18 4.93l3.66-2.84z"/><path fill="#EA4335" d="M12 5.38c1.62 0 3.06.56 4.21 1.64l3.15-3.15C17.45 2.09 14.97 1 12 1 7.7 1 3.99 3.47 2.18 7.07l3.66 2.84c.87-2.6 3.3-4.53 6.16-4.53z"/></svg>
        Connect Google Drive
      </a>
    </div>
  </div>
</header>

<main class="max-w-5xl mx-auto px-6 py-8">

  <!-- Search card -->
  <div class="bg-white rounded-2xl shadow-sm border border-gray-200 p-6 mb-6">
    <h2 class="text-base font-semibold text-gray-700 mb-1">Buscar empresas sin página web</h2>
    <p class="text-xs text-gray-400 mb-4">Solo se muestran negocios que <strong>no tienen sitio web</strong>. Ejemplo: "empresas de HVAC en Houston".</p>
    <div class="flex flex-col sm:flex-row gap-3">
      <div class="flex-1">
        <label class="block text-xs font-medium text-gray-500 mb-1">Tipo de negocio</label>
        <input id="tipo" type="text" placeholder="ej. HVAC, plomería, techado, eléctrico…"
          class="w-full border border-gray-300 rounded-lg px-4 py-2.5 text-sm focus:outline-none
                 focus:ring-2 focus:ring-blue-500 focus:border-transparent" />
      </div>
      <div class="flex-1">
        <label class="block text-xs font-medium text-gray-500 mb-1">Ciudad</label>
        <input id="ciudad" type="text" placeholder="ej. Houston, Dallas, Miami…"
          class="w-full border border-gray-300 rounded-lg px-4 py-2.5 text-sm focus:outline-none
                 focus:ring-2 focus:ring-blue-500 focus:border-transparent" />
      </div>
      <div class="flex items-end">
        <button id="btnBuscar" onclick="buscar()"
          class="bg-blue-600 hover:bg-blue-700 text-white font-semibold px-6 py-2.5 rounded-lg
                 text-sm transition-colors flex items-center gap-2 justify-center w-full sm:w-auto">
          <span id="btnText">Search</span>
          <span id="btnSpinner" class="spinner hidden"></span>
        </button>
      </div>
    </div>
    <p id="errorMsg" class="text-red-500 text-sm mt-3 hidden"></p>
  </div>

  <!-- Results section -->
  <div id="resultados" class="hidden fade-in">

    <!-- Stats + actions bar -->
    <div class="bg-blue-50 border border-blue-200 rounded-xl px-5 py-4 mb-4 flex flex-wrap gap-4 items-center">
      <div class="text-center">
        <div id="statSinWeb" class="text-2xl font-bold text-blue-700">–</div>
        <div class="text-xs text-blue-500 font-medium">Sin Página Web</div>
      </div>
      <div class="text-center">
        <div id="statTotal" class="text-2xl font-bold text-gray-600">–</div>
        <div class="text-xs text-gray-400 font-medium">Raw Results</div>
      </div>
      <div class="text-center">
        <div id="statDedup" class="text-2xl font-bold text-gray-600">–</div>
        <div class="text-xs text-gray-400 font-medium">After Dedup</div>
      </div>
      <div class="ml-auto flex flex-wrap gap-2">
        <button onclick="descargarCSV()"
          class="bg-green-600 hover:bg-green-700 text-white text-sm font-medium px-4 py-2
                 rounded-lg flex items-center gap-1.5 transition-colors">
          📄 Download CSV
        </button>
        <button onclick="descargarExcel()"
          class="bg-emerald-600 hover:bg-emerald-700 text-white text-sm font-medium px-4 py-2
                 rounded-lg flex items-center gap-1.5 transition-colors">
          📊 Download Excel
        </button>
        <button id="btnDrive" onclick="abrirModalDrive()" style="display:none"
          class="bg-white hover:bg-gray-50 border border-gray-300 hover:border-blue-400 text-gray-700
                 text-sm font-medium px-4 py-2 rounded-lg flex items-center gap-2 transition-all shadow-sm">
          <svg class="w-4 h-4 flex-shrink-0" viewBox="0 0 87.3 78">
            <path d="M6.6 66.85l3.85 6.65c.8 1.4 1.95 2.5 3.3 3.3L28 48.2H0c0 1.55.4 3.1 1.2 4.5z" fill="#0066da"/>
            <path d="M43.65 24.15L29.35 0c-1.35.8-2.5 1.9-3.3 3.3L1.2 43.75C.4 45.1 0 46.65 0 48.2h28z" fill="#00ac47"/>
            <path d="M73.55 76.8c1.35-.8 2.5-1.9 3.3-3.3l1.6-2.75L86.1 52.7c.8-1.4 1.2-2.95 1.2-4.5H59.3l5.9 11z" fill="#ea4335"/>
            <path d="M43.65 24.15L57.95 0H29.35z" fill="#00832d"/>
            <path d="M59.3 48.2H87.3L73.55 24.15 57.95 0 43.65 24.15z" fill="#2684fc"/>
            <path d="M28 48.2l15.65 28.6 15.65-28.6z" fill="#ffba00"/>
          </svg>
          Google Drive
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
              <th class="text-left px-4 py-3 font-semibold text-gray-600">Company</th>
              <th class="text-left px-4 py-3 font-semibold text-gray-600">Owner</th>
              <th class="text-left px-4 py-3 font-semibold text-gray-600">Email</th>
              <th class="text-left px-4 py-3 font-semibold text-gray-600">Address</th>
              <th class="text-left px-4 py-3 font-semibold text-gray-600">Phone</th>
              <th class="text-left px-4 py-3 font-semibold text-gray-600">Rating</th>
              <th class="text-left px-4 py-3 font-semibold text-gray-600">Category</th>
              <th class="text-left px-4 py-3 font-semibold text-gray-600">Maps</th>
            </tr>
          </thead>
          <tbody id="tabla"></tbody>
        </table>
      </div>
    </div>
  </div>

  <!-- Empty state -->
  <div id="sinResultados"
    class="hidden fade-in bg-yellow-50 border border-yellow-200 rounded-xl p-6 text-center">
    <div class="text-4xl mb-2">🤷</div>
    <p class="text-yellow-800 font-medium">No se encontraron negocios sin página web.</p>
    <p class="text-yellow-600 text-sm mt-1">Prueba otro tipo de negocio o una ciudad diferente.</p>
  </div>

</main>

<footer class="text-center text-xs text-gray-400 py-6">
  Powered by SerpAPI · Google Maps · Google Drive · Python &nbsp;|&nbsp;
  Solo muestra negocios <strong>sin página web</strong> · Enriquecimiento masivo: <code>python finder.py</code>
</footer>

<script>
  let lastResults  = [];
  let googleUser   = null;
  let driveLoading = false;

  // ── On load: check Google status ──────────────────────────────────────
  (async () => {
    try {
      const r = await fetch('/google/status');
      const d = await r.json();
      googleUser = d.connected ? d.user : null;
      updateGoogleUI();
    } catch (_) {}

    // Show google area regardless (connect button)
    document.getElementById('googleArea').classList.remove('hidden');

    // Show error from URL param if any
    const p = new URLSearchParams(location.search);
    if (p.get('google_error')) {
      showToast('error', 'Error al conectar Google: ' + p.get('google_error'));
      history.replaceState({}, '', '/');
    }
  })();

  function updateGoogleUI() {
    const connEl   = document.getElementById('googleConnected');
    const connectBtn = document.getElementById('googleConnectBtn');
    if (googleUser) {
      connEl.classList.remove('hidden');
      connEl.classList.add('flex');
      connectBtn.classList.add('hidden');
      document.getElementById('googleAvatar').src   = googleUser.picture || '';
      document.getElementById('googleName').textContent  = googleUser.name  || '';
      document.getElementById('googleEmail').textContent = googleUser.email || '';
    } else {
      connEl.classList.add('hidden');
      connEl.classList.remove('flex');
      connectBtn.classList.remove('hidden');
      connectBtn.classList.add('flex');
    }
  }

  // ── Search ─────────────────────────────────────────────────────────────
  async function buscar() {
    const tipo   = document.getElementById('tipo').value.trim();
    const ciudad = document.getElementById('ciudad').value.trim();
    const err    = document.getElementById('errorMsg');
    err.classList.add('hidden');

    if (!tipo || !ciudad) {
      err.textContent = 'Please fill in both business type and city.';
      err.classList.remove('hidden');
      return;
    }

    document.getElementById('btnText').textContent = 'Searching…';
    document.getElementById('btnSpinner').classList.remove('hidden');
    document.getElementById('btnBuscar').disabled = true;
    document.getElementById('resultados').classList.add('hidden');
    document.getElementById('sinResultados').classList.add('hidden');

    try {
      const res  = await fetch('/buscar', {
        method: 'POST',
        headers: {'Content-Type':'application/json'},
        body: JSON.stringify({tipo, ciudad}),
      });
      const data = await res.json();
      if (!res.ok || data.error) throw new Error(data.error || 'Error en el servidor');
      lastResults = data.results;
      renderResults(data.results, data.stats);
    } catch(e) {
      err.textContent = '⚠️ ' + e.message;
      err.classList.remove('hidden');
    } finally {
      document.getElementById('btnText').textContent = 'Search';
      document.getElementById('btnSpinner').classList.add('hidden');
      document.getElementById('btnBuscar').disabled = false;
    }
  }

  function renderResults(results, stats) {
    if (!results || results.length === 0) {
      document.getElementById('sinResultados').classList.remove('hidden');
      return;
    }
    document.getElementById('statSinWeb').textContent = stats.leads ?? results.length;
    document.getElementById('statTotal').textContent  = stats.raw ?? '–';
    document.getElementById('statDedup').textContent  = stats.after_dedup ?? '–';

    const tbody = document.getElementById('tabla');
    tbody.innerHTML = '';
    results.forEach((r, i) => {
      const maps = r.maps_url
        ? `<a href="${r.maps_url}" target="_blank" class="text-blue-600 hover:underline text-xs">View</a>`
        : '–';
      const owner = [r.first_name, r.last_name].filter(Boolean).join(' ');
      tbody.insertAdjacentHTML('beforeend',
        `<tr class="${i%2===0?'bg-white':'bg-gray-50'} border-b border-gray-100 hover:bg-blue-50 transition-colors">
          <td class="px-4 py-3 text-gray-400 text-xs">${i+1}</td>
          <td class="px-4 py-3 font-medium text-gray-800 max-w-[180px]">${esc(r.title||'')}</td>
          <td class="px-4 py-3 text-gray-700 text-xs max-w-[140px]">${esc(owner||'-')}</td>
          <td class="px-4 py-3 text-gray-700 text-xs max-w-[180px]">${esc(r.email||'-')}</td>
          <td class="px-4 py-3 text-gray-500 text-xs max-w-[200px]">${esc(r.address||'–')}</td>
          <td class="px-4 py-3 text-gray-700 whitespace-nowrap text-xs">${esc(r.phone||'–')}</td>
          <td class="px-4 py-3 text-gray-600 whitespace-nowrap text-xs">${r.rating?'⭐ '+r.rating:'–'}</td>
          <td class="px-4 py-3 text-gray-500 text-xs max-w-[160px]">${esc(r.type||'–')}</td>
          <td class="px-4 py-3">${maps}</td>
        </tr>`);
    });
    document.getElementById('resultados').classList.remove('hidden');

    // Show Drive button only if google is connected
    document.getElementById('btnDrive').style.display = googleUser ? 'flex' : 'none';
  }

  function esc(s) {
    return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');
  }

  // ── Downloads ──────────────────────────────────────────────────────────
  function descargarCSV() {
    if (!lastResults.length) return;
    fetch('/descargar/csv', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(lastResults)})
      .then(r=>r.blob()).then(blob=>{
        const a=document.createElement('a');a.href=URL.createObjectURL(blob);
        a.download='us_business_leads.csv';a.click();
      });
  }

  function descargarExcel() {
    if (!lastResults.length) return;
    fetch('/descargar/excel',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(lastResults)})
      .then(r=>r.blob()).then(blob=>{
        const a=document.createElement('a');a.href=URL.createObjectURL(blob);
        a.download='us_business_leads.xlsx';a.click();
      });
  }

  // ── Google Drive modal ─────────────────────────────────────────────────
  function abrirModalDrive() {
    if (!lastResults.length) return;
    if (!googleUser) { location.href='/google/auth'; return; }
    document.getElementById('modalCount').textContent = lastResults.length;
    document.getElementById('modalUser').textContent  = googleUser.email || '';
    document.getElementById('driveModal').classList.remove('hidden');
  }

  function closeModal() {
    document.getElementById('driveModal').classList.add('hidden');
  }

  async function subirDrive(formato) {
    if (driveLoading) return;
    driveLoading = true;
    closeModal();

    const tipo   = document.getElementById('tipo').value.trim();
    const ciudad = document.getElementById('ciudad').value.trim();
    const nombre = `US Business Leads – ${tipo} in ${ciudad}`;

    showToast('info', formato === 'sheet' ? 'Creating Google Sheet…' : 'Uploading to Google Drive…');

    try {
      const res  = await fetch('/google/subir', {
        method: 'POST',
        headers: {'Content-Type':'application/json'},
        body: JSON.stringify({results: lastResults, formato, nombre}),
      });
      const data = await res.json();
      if (!res.ok || data.error) throw new Error(data.error);
      showToast(
        'success',
        formato === 'sheet' ? 'Google Sheet created successfully.' : 'Excel uploaded to Google Drive.',
        data.url,
      );
    } catch(e) {
      showToast('error', 'Error: ' + e.message);
    } finally {
      driveLoading = false;
    }
  }

  // ── Toast ──────────────────────────────────────────────────────────────
  let toastTimer;
  function showToast(type, msg, link = '') {
    const icons = {success:'✅', error:'❌', info:'⏳'};
    document.getElementById('toastIcon').textContent = icons[type] || 'ℹ️';
    document.getElementById('toastMsg').textContent  = msg;
    const linkEl = document.getElementById('toastLink');
    if (link) { linkEl.href = link; linkEl.classList.remove('hidden'); }
    else       { linkEl.classList.add('hidden'); }
    const el = document.getElementById('toast');
    el.classList.remove('hidden','hide');
    clearTimeout(toastTimer);
    if (type !== 'info') toastTimer = setTimeout(hideToast, 6000);
  }
  function hideToast() {
    const el = document.getElementById('toast');
    el.classList.add('hide');
    setTimeout(()=>el.classList.add('hidden'), 300);
  }

  // Close modal on backdrop click
  document.getElementById('driveModal').addEventListener('click', e => {
    if (e.target === document.getElementById('driveModal')) closeModal();
  });

  // Enter key
  document.addEventListener('keydown', e => {
    if (e.key === 'Enter' && !document.getElementById('driveModal').classList.contains('hidden')) return;
    if (e.key === 'Enter') buscar();
    if (e.key === 'Escape') closeModal();
  });
</script>
</body>
</html>
"""

# ---------------------------------------------------------------------------
# Routes — main
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template_string(HTML)


@app.route("/buscar", methods=["POST"])
def buscar():
    data          = request.get_json(force=True, silent=True) or {}
    business_type = (data.get("tipo") or "").strip()
    city          = (data.get("ciudad") or "").strip()

    if not business_type or not city:
        return jsonify({"error": "Please provide both business type and city."}), 400

    try:
        variants = strategies.build_query_variants(business_type, city)
        searcher = searcher_mod.MapsSearcher(
            api_key=config.SERPAPI_KEY,
            max_pages=WEB_MAX_PAGES,
            delay=WEB_DELAY,
        )
        all_raw = searcher.run_all_strategies(variants)
        results, stats = processor.process(all_raw)

        if results:
            enricher = enricher_mod.ContactEnricher(searcher=searcher, delay=WEB_DELAY)
            results = enricher.enrich_all(results, max_count=min(len(results), WEB_MAX_ENRICH))

        safe = []
        for r in results:
            safe.append({
                "title":        r.get("title", ""),
                "address":      r.get("address", ""),
                "phone":        r.get("phone", ""),
                "has_phone":    r.get("has_phone", False),
                "rating":       r.get("rating"),
                "reviews":      r.get("reviews"),
                "type":         r.get("type", ""),
                "maps_url":     r.get("maps_url", ""),
                "found_at":     r.get("found_at", ""),
                "website":      r.get("website", ""),
                # Contact fields returned by web enrichment and included in exports.
                "first_name":   r.get("first_name", ""),
                "last_name":    r.get("last_name", ""),
                "job_title":    r.get("job_title", ""),
                "email":        r.get("email", ""),
                "linkedin_url": r.get("linkedin_url", ""),
            })

        stats["leads"] = len(safe)
        stats["contact_enriched"] = sum(
            1 for r in safe
            if r.get("first_name") or r.get("last_name") or r.get("email") or r.get("linkedin_url")
        )
        return jsonify({"results": safe, "stats": stats})

    except Exception as exc:
        return jsonify({"error": str(exc)}), 500


@app.route("/descargar/csv", methods=["POST"])
def descargar_csv():
    records = request.get_json(force=True, silent=True) or []
    buf     = io.BytesIO(exporter.to_csv_string(records).encode("utf-8-sig"))
    return send_file(buf, mimetype="text/csv",
                     as_attachment=True, download_name="us_business_leads.csv")


@app.route("/descargar/excel", methods=["POST"])
def descargar_excel():
    records = request.get_json(force=True, silent=True) or []
    buf     = io.BytesIO(exporter.to_excel_bytes(records))
    return send_file(
        buf,
        mimetype="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        as_attachment=True,
        download_name="us_business_leads.xlsx",
    )

# ---------------------------------------------------------------------------
# Routes — Google OAuth2
# ---------------------------------------------------------------------------

@app.route("/google/auth")
def google_auth():
    if not google_configured():
        return redirect("/?google_error=Google+no+configurado")
    redirect_uri  = url_for("google_callback", _external=True)
    flow          = _make_flow(redirect_uri)
    auth_url, st  = flow.authorization_url(
        access_type="offline", include_granted_scopes="true", prompt="consent",
    )
    session["oauth_state"] = st
    return redirect(auth_url)


@app.route("/google/callback")
def google_callback():
    if not google_configured():
        return redirect("/?google_error=Google+no+configurado")
    redirect_uri = url_for("google_callback", _external=True)
    flow         = _make_flow(redirect_uri)
    try:
        flow.fetch_token(authorization_response=request.url)
        creds = flow.credentials
        svc   = build("oauth2", "v2", credentials=creds)
        info  = svc.userinfo().get().execute()
        session["google_token"] = {
            "access_token":  creds.token,
            "refresh_token": creds.refresh_token,
        }
        session["google_user"] = {
            "email":   info.get("email", ""),
            "name":    info.get("name", ""),
            "picture": info.get("picture", ""),
        }
    except Exception as exc:
        return redirect(f"/?google_error={str(exc)[:80]}")
    return redirect("/")


@app.route("/google/status")
def google_status():
    user = session.get("google_user")
    return jsonify({"connected": bool(user), "user": user})


@app.route("/google/logout")
def google_logout():
    session.pop("google_token", None)
    session.pop("google_user", None)
    return redirect("/")


@app.route("/google/subir", methods=["POST"])
def google_subir():
    if not google_configured():
        return jsonify({"error": "Google Drive no está configurado en el servidor."}), 503
    creds = _creds()
    if not creds:
        return jsonify({"error": "No has conectado Google Drive. Vuelve a la página e inicia sesión."}), 401

    data    = request.get_json(force=True, silent=True) or {}
    records = data.get("results", [])
    formato = data.get("formato", "sheet")   # "sheet" | "excel"
    nombre  = data.get("nombre", "US Business Leads")

    if not records:
        return jsonify({"error": "No hay resultados para exportar."}), 400

    try:
        if formato == "excel":
            url = _upload_excel_to_drive(creds, records, f"{nombre}.xlsx")
        else:
            url = _create_google_sheet(creds, records, nombre)
        return jsonify({"url": url})
    except Exception as exc:
        return jsonify({"error": str(exc)}), 500

# ---------------------------------------------------------------------------
# Local dev server
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    # Allow OAuth2 over HTTP in local dev
    os.environ.setdefault("OAUTHLIB_INSECURE_TRANSPORT", "1")
    app.run(debug=True, port=5000)
