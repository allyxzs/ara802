import json
import math
import os
import sys
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))
from mesavoz import core
from mesavoz.cli import main
from mesavoz.server import fazer_handler


class TestAnalise(unittest.TestCase):
    def test_tom_440(self):
        a = core.analisar(core.tom(440, 1.0))
        self.assertEqual(a["duracao_s"], 1.0)
        self.assertAlmostEqual(a["pico_dbfs"], -6.02, delta=0.1)
        self.assertAlmostEqual(a["taxa_cruzamento_hz"], 440, delta=5)
        self.assertEqual(a["amostras_clipadas"], 0)

    def test_silencio_detectado(self):
        amostras = [0.0] * 8000 + core.tom(220, 0.5) + [0.0] * 8000
        a = core.analisar(amostras)
        self.assertEqual(len(a["silencios"]), 2)
        self.assertAlmostEqual(a["tempo_silencio_s"], 1.0, delta=0.05)

    def test_clipping(self):
        a = core.analisar([1.0, -1.0] * 100)
        self.assertEqual(a["amostras_clipadas"], 200)
        self.assertEqual(a["pico_dbfs"], 0.0)

    def test_vazio_erro(self):
        with self.assertRaises(core.ErroAudio):
            core.analisar([])


class TestProcessamento(unittest.TestCase):
    def test_normalizar(self):
        amostras, ganho = core.normalizar([0.1, -0.2, 0.05], -1.0)
        self.assertAlmostEqual(max(abs(a) for a in amostras),
                               10 ** (-1 / 20), places=6)
        self.assertGreater(ganho, 0)

    def test_normalizar_silencio_erro(self):
        with self.assertRaises(core.ErroAudio):
            core.normalizar([0.0, 0.0])

    def test_cortar_silencio(self):
        amostras = [0.0] * 16000 + core.tom(330, 0.5) + [0.0] * 16000
        cortado, ci, cf = core.cortar_silencio(amostras)
        self.assertAlmostEqual(ci, 0.95, delta=0.02)
        self.assertAlmostEqual(cf, 0.95, delta=0.02)
        self.assertLess(len(cortado), len(amostras) // 2)

    def test_wav_ida_e_volta(self):
        originais = core.tom(440, 0.25)
        dados = core.ler_wav(core.wav_bytes(originais, 16000))
        self.assertEqual(dados["taxa"], 16000)
        self.assertEqual(dados["canais"], 1)
        self.assertEqual(len(dados["amostras"]), len(originais))
        self.assertAlmostEqual(dados["amostras"][100], originais[100], delta=0.001)

    def test_wav_invalido(self):
        with self.assertRaises(core.ErroAudio):
            core.ler_wav(b"isto nao e wav")


class TestSintese(unittest.TestCase):
    def test_deterministica(self):
        self.assertEqual(core.sintetizar("ola mundo"),
                         core.sintetizar("ola mundo"))

    def test_duracao_e_pico(self):
        a = core.analisar(core.sintetizar("ola mundo"))
        self.assertEqual(a["duracao_s"], 1.0)
        self.assertAlmostEqual(a["pico"], 0.8, delta=0.01)

    def test_texto_vazio(self):
        with self.assertRaises(core.ErroAudio):
            core.sintetizar("   ")

    def test_f0_muda_saida(self):
        self.assertNotEqual(core.sintetizar("a", f0=100),
                            core.sintetizar("a", f0=200))


class TestDemoEGrafico(unittest.TestCase):
    def test_demo_valores_fixos(self):
        d = core.demo()
        self.assertEqual(d["antes"]["duracao_s"], 4.06)
        self.assertEqual(d["antes"]["pico_dbfs"], -13.98)
        self.assertEqual(d["depois"]["pico_dbfs"], -1.0)
        self.assertEqual(d["ganho_normalizacao_db"], 12.98)
        self.assertEqual(len(d["envelope"]), 120)
        self.assertEqual(len(d["roteiro"]["checklist_consentimento"]), 5)

    def test_grafico_deterministico(self):
        svg = core.grafico_svg()
        self.assertEqual(svg, core.grafico_svg())
        self.assertIn("forma de onda", svg)
        self.assertIn("-13.98", svg)


class TestCliEServidor(unittest.TestCase):
    def test_cli_demo_e_versao(self):
        self.assertEqual(main(["demo"]), 0)
        with self.assertRaises(SystemExit) as ctx:
            main(["--version"])
        self.assertEqual(ctx.exception.code, 0)

    def test_cli_erro(self):
        self.assertEqual(main(["analisar", "/nao/existe.wav"]), 1)

    def test_servidor(self):
        servidor = ThreadingHTTPServer(("127.0.0.1", 0), fazer_handler())
        porta = servidor.server_address[1]
        fio = threading.Thread(target=servidor.serve_forever, daemon=True)
        fio.start()
        try:
            with urllib.request.urlopen(
                    f"http://127.0.0.1:{porta}/api/health") as r:
                self.assertTrue(json.load(r)["ok"])
            with urllib.request.urlopen(f"http://127.0.0.1:{porta}/") as r:
                self.assertIn("MESA DE VOZ", r.read().decode())
            pedido = urllib.request.Request(
                f"http://127.0.0.1:{porta}/api/sintetizar",
                data=json.dumps({"texto": "ola", "f0": 120}).encode(),
                headers={"Content-Type": "application/json"})
            with urllib.request.urlopen(pedido) as r:
                d = json.load(r)
            self.assertGreater(d["analise"]["duracao_s"], 0)
            self.assertTrue(d["wav_base64"].startswith("UklGR"))  # RIFF
        finally:
            servidor.shutdown()


if __name__ == "__main__":
    unittest.main()
