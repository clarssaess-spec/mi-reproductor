import http.server
import socketserver
import json
import random
import re
import requests
import os
from urllib.parse import urlparse, parse_qs

# Configuration for Cloud Hosting (Render/Railway)
PORT = int(os.environ.get('PORT', 8000))

class HypnoHandler(http.server.SimpleHTTPRequestHandler):
    def do_GET(self):
        if self.path == '/':
            self.send_response(200)
            self.send_header('Content-type', 'text/html')
            self.end_headers()
            with open('index.html', 'rb') as f:
                self.wfile.write(f.read())
        elif self.path == '/api/random':
            self.handle_random()
        elif self.path.startswith('/api/proxy?'):
            self.handle_proxy_video()
        elif self.path == '/api/favorites':
            self.handle_favorites()
        else:
            super().do_GET()

    def do_POST(self):
        if self.path == '/api/save':
            self.handle_save()
        elif self.path == '/api/remove':
            self.handle_remove()
        else:
            self.send_response(404)
            self.end_headers()

    def handle_random(self):
        try:
            page_num = random.randint(1, 200)
            list_url = f"https://hypnotube.com/videos/page{page_num}.html"
            headers = {'User-Agent': 'Mozilla/5.0'}
            response = requests.get(list_url, headers=headers, timeout=10)
            video_links = re.findall(r'/video/[a-zA-Z0-9-]+\.html', response.text)
            if not video_links: raise Exception("No videos found")
            video_link = random.choice(video_links)
            full_video_url = f"https://hypnotube.com{video_link}"
            video_response = requests.get(full_video_url, headers=headers, timeout=10)
            source_match = re.search(r'<source src="([^"]+)"', video_response.text)
            if not source_match: source_match = re.search(r'sources:\s*\[{"src":"([^"]+)"', video_response.text)
            if not source_match: raise Exception("Source not found")
            video_src = source_match.group(1).replace('\\/', '/')
            self.send_response(200)
            self.send_header('Content-type', 'application/json')
            self.end_headers()
            self.wfile.write(json.dumps({"url": video_src, "title": "Hypno Video", "page_url": full_video_url}).encode())
        except Exception as e:
            self.send_response(500)
            self.end_headers()
            self.wfile.write(json.dumps({"error": str(e)}).encode())

    def handle_proxy_video(self):
        try:
            video_url = parse_qs(urlparse(self.path).query).get('url', [None])[0]
            if not video_url: return
            headers = {'User-Agent': 'Mozilla/5.0', 'Referer': 'https://hypnotube.com/'}
            with requests.get(video_url, headers=headers, stream=True, timeout=10) as r:
                self.send_response(r.status_code)
                for k, v in r.headers.items():
                    if k.lower() in ['content-type', 'content-length', 'accept-ranges']: self.send_header(k, v)
                self.end_headers()
                for chunk in r.iter_content(chunk_size=8192): self.wfile.write(chunk)
        except: pass

    def handle_save(self):
        try:
            data = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            favs = []
            if os.path.exists('favorites.json'):
                with open('favorites.json', 'r') as f: favs = json.load(f)
            if not any(f['url'] == data['url'] for f in favs):
                favs.append(data)
                with open('favorites.json', 'w') as f: json.dump(favs, f)
            self.send_response(200); self.end_headers()
        except: self.send_response(500); self.end_headers()

    def handle_favorites(self):
        favs = []
        if os.path.exists('favorites.json'):
            with open('favorites.json', 'r') as f: favs = json.load(f)
        self.send_response(200); self.send_header('Content-type', 'application/json'); self.end_headers()
        self.wfile.write(json.dumps(favs).encode())

    def handle_remove(self):
        try:
            data = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
            if os.path.exists('favorites.json'):
                with open('favorites.json', 'r') as f: favs = json.load(f)
                favs = [f for f in favs if f['url'] != data['url']]
                with open('favorites.json', 'w') as f: json.dump(favs, f)
            self.send_response(200); self.end_headers()
        except: self.send_response(500); self.end_headers()

print(f"Server starting on port {PORT}...")
with socketserver.ThreadingTCPServer(("", PORT), HypnoHandler) as httpd:
    httpd.serve_forever()
