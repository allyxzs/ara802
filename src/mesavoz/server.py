import base64
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import core
from .web import PAGINA


def fazer_handler():
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _enviar(self, codigo, corpo, tipo="application/json; charset=utf-8"):
            dados = corpo.encode("utf-8") if isinstance(corpo, str) else corpo
            self.send_response(codigo)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)

        def _json(self, codigo, obj):
            self._enviar(codigo, json.dumps(obj, ensure_ascii=False))

        def do_GET(self):
            try:
                if self.path == "/":
                    self._enviar(200, PAGINA, "text/html; charset=utf-8")
                elif self.path == "/api/health":
                    self._json(200, {"ok": True, "agente": "ARA 802 Áudio & Voz"})
                elif self.path == "/api/demo":
                    self._json(200, core.demo())
                elif self.path == "/api/roteiro":
                    self._json(200, core.roteiro())
                else:
                    self._json(404, {"erro": "rota não encontrada"})
            except core.ErroAudio as e:
                self._json(400, {"erro": str(e)})

        def do_POST(self):
            if self.path != "/api/sintetizar":
                return self._json(404, {"erro": "rota não encontrada"})
            try:
                tamanho = int(self.headers.get("Content-Length") or 0)
                if tamanho > 65536:
                    raise core.ErroAudio("corpo grande demais")
                corpo = json.loads(self.rfile.read(tamanho) or b"{}")
                texto = str(corpo.get("texto") or "")[:200]
                f0 = min(300.0, max(60.0, float(corpo.get("f0") or 120)))
                amostras = core.sintetizar(texto, f0=f0)
                self._json(200, {
                    "texto": texto,
                    "analise": core.analisar(amostras),
                    "envelope": core.envelope(amostras),
                    "wav_base64": base64.b64encode(
                        core.wav_bytes(amostras)).decode("ascii"),
                })
            except (ValueError, core.ErroAudio) as e:
                self._json(400, {"erro": str(e)})

        def do_PUT(self):
            self._json(405, {"erro": "método não permitido"})

        do_DELETE = do_PUT
        do_PATCH = do_PUT

    return Handler


def servir(porta=8020):
    servidor = ThreadingHTTPServer(("127.0.0.1", porta), fazer_handler())
    print(f"ARA 802 Áudio & Voz em http://127.0.0.1:{porta} (Ctrl+C para parar)")
    try:
        servidor.serve_forever()
    except KeyboardInterrupt:
        pass
