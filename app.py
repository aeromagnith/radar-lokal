import os
import json
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from http.server import BaseHTTPRequestHandler, HTTPServer

HTML_PAGE = """<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>Radar Lokal - Cari Kejadian & Kasus Sekitar</title>
  <style>
    * { box-sizing: border-box; font-family: system-ui, -apple-system, sans-serif; }
    body { background: #0f172a; color: #f8fafc; margin: 0; padding: 20px; }
    .container { max-width: 760px; margin: 30px auto; }
    h1 { font-size: 1.8rem; margin-bottom: 6px; color: #38bdf8; }
    p.sub { color: #94a3b8; margin-top: 0; margin-bottom: 24px; }
    .search-box { display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 14px; }
    input {
      padding: 12px 14px; border-radius: 8px; border: 1px solid #334155;
      background: #1e293b; color: #fff; font-size: 1rem;
    }
    input#area { flex: 1; min-width: 160px; }
    input#query { flex: 2; min-width: 220px; }
    button.btn-cari {
      padding: 12px 22px; border: none; border-radius: 8px;
      background: #0284c7; color: #fff; font-weight: 600; cursor: pointer;
    }
    button.btn-cari:hover { background: #0369a1; }
    .chips { display: flex; gap: 8px; flex-wrap: wrap; margin-bottom: 24px; }
    .chip {
      background: #1e293b; border: 1px solid #334155; color: #cbd5e1;
      padding: 6px 12px; border-radius: 20px; font-size: 0.85rem; cursor: pointer;
    }
    .chip:hover { border-color: #38bdf8; color: #38bdf8; }
    .card {
      background: #1e293b; border: 1px solid #334155; border-radius: 10px;
      padding: 16px; margin-bottom: 12px; transition: 0.2s;
    }
    .card:hover { border-color: #38bdf8; }
    .card a { color: #f1f5f9; text-decoration: none; font-weight: 600; font-size: 1.05rem; }
    .card a:hover { color: #38bdf8; }
    .meta { margin-top: 8px; font-size: 0.82rem; color: #94a3b8; display: flex; gap: 12px; }
    .badge { background: #0f172a; padding: 2px 8px; border-radius: 4px; color: #38bdf8; }
    .status { color: #94a3b8; text-align: center; padding: 30px 0; }
  </style>
</head>
<body>
  <div class="container">
    <h1>Radar Kejadian Lokal</h1>
    <p class="sub">Cari berita kasus terbaru, peristiwa, dan info terkini di daerah sekitarmu.</p>

    <div class="search-box">
      <input type="text" id="area" value="Cilacap" placeholder="Nama kota / daerah..." />
      <input type="text" id="query" value="kasus terbaru" placeholder="Kata kunci (misal: kecelakaan, banjir, polisi)..." />
      <button class="btn-cari" onclick="cariBerita()">Cari</button>
    </div>

    <div class="chips">
      <span class="chip" onclick="quickSearch('kasus terbaru')">Kasus Terbaru</span>
      <span class="chip" onclick="quickSearch('kriminal polisi')">Kriminal & Hukum</span>
      <span class="chip" onclick="quickSearch('kecelakaan lalu lintas')">Lalu Lintas</span>
      <span class="chip" onclick="quickSearch('bencana banjir cuaca')">Bencana & Cuaca</span>
      <span class="chip" onclick="quickSearch('viral hari ini')">Viral Daerah</span>
    </div>

    <div id="results"><div class="status">Memuat berita lokal terbaru...</div></div>
  </div>

  <script>
    function quickSearch(keyword) {
      document.getElementById('query').value = keyword;
      cariBerita();
    }

    async function cariBerita() {
      const area = document.getElementById('area').value.trim();
      const q = document.getElementById('query').value.trim();
      const box = document.getElementById('results');
      box.innerHTML = '<div class="status">Sedang mencari kejadian di ' + (area || 'sekitarmu') + '...</div>';

      try {
        const res = await fetch(`/api/search?area=${encodeURIComponent(area)}&q=${encodeURIComponent(q)}`);
        const data = await res.json();

        if (!data.results || data.results.length === 0) {
          box.innerHTML = '<div class="status">Tidak ada kejadian ditemukan untuk kata kunci tersebut.</div>';
          return;
        }

        box.innerHTML = data.results.map(item => `
          <div class="card">
            <a href="${item.link}" target="_blank" rel="noopener noreferrer">${item.title}</a>
            <div class="meta">
              <span class="badge">${item.source || 'Media Lokal'}</span>
              <span>${item.pubDate}</span>
            </div>
          </div>
        `).join('');
      } catch (err) {
        box.innerHTML = '<div class="status">Gagal mengambil data. Pastikan koneksi internet aktif.</div>';
      }
    }

    document.getElementById('query').addEventListener('keypress', e => {
      if (e.key === 'Enter') cariBerita();
    });

    window.onload = cariBerita;
  </script>
</body>
</html>
"""

class SearchHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)

        if parsed.path == "/":
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(HTML_PAGE.encode("utf-8"))

        elif parsed.path == "/api/search":
            params = urllib.parse.parse_qs(parsed.query)
            area = params.get("area", [""])[0]
            q = params.get("q", ["berita terbaru"])[0]
            full_query = f"{area} {q}".strip()

            rss_url = "".join(["https://", "news.", "google.", "com/rss/search?q="]) + urllib.parse.quote(full_query) + "&hl=id&gl=ID&ceid=ID:id"

            results = []
            try:
                req = urllib.request.Request(rss_url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=10) as resp:
                    xml_data = resp.read()
                root = ET.fromstring(xml_data)

                items = []
                for item in root.findall(".//item"):
                    title = item.findtext("title", default="")
                    link = item.findtext("link", default="")
                    pub_date = item.findtext("pubDate", default="")
                    source_el = item.find("source")
                    source = source_el.text if source_el is not None else "Berita"
                    try:
                        ts = parsedate_to_datetime(pub_date).timestamp()
                    except Exception:
                        ts = 0

                    items.append({
                        "title": title,
                        "link": link,
                        "pubDate": pub_date[:22],
                        "source": source,
                        "ts": ts
                    })

                items.sort(key=lambda x: x["ts"], reverse=True)
                results = items[:20]
            except Exception as e:
                print("Error fetch RSS:", e)

            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.end_headers()
            self.wfile.write(json.dumps({"results": results}).encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8080))
    print(f"Server jalan di port {port}")
    HTTPServer(("0.0.0.0", port), SearchHandler).serve_forever()
