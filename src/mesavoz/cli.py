import argparse
import json
import os
import sys

from . import __version__, core
from .server import servir


def _imprimir_analise(titulo, a):
    print(titulo)
    print(f"  duração {a['duracao_s']} s · {a['amostras']} amostras @ {a['taxa']} Hz")
    print(f"  pico {a['pico_dbfs']} dBFS · RMS {a['rms_dbfs']} dBFS · "
          f"crista {a['fator_crista_db']} dB · DC {a['dc_offset']}")
    print(f"  cruzamentos por zero {a['cruzamentos_zero']} "
          f"({a['taxa_cruzamento_hz']} Hz) · clipadas {a['amostras_clipadas']}")
    print(f"  silêncio {a['tempo_silencio_s']} s em {len(a['silencios'])} trecho(s): "
          + ", ".join(f"{s['inicio_s']}–{s['fim_s']}s" for s in a["silencios"]))


def main(argv=None):
    p = argparse.ArgumentParser(
        prog="ara802",
        description="ARA 802 Áudio & Voz — análise, normalização e síntese "
                    "de voz simples, 100% local.")
    p.add_argument("--version", action="version",
                   version=f"ARA 802 Áudio & Voz {__version__}")
    sub = p.add_subparsers(dest="comando")
    sub.add_parser("demo", help="demonstração determinística offline")
    g = sub.add_parser("grafico", help="gera o SVG da forma de onda da demo")
    g.add_argument("arquivo", nargs="?", default="assets/grafico.svg")
    s = sub.add_parser("serve", help="mesa de mixagem em 127.0.0.1:8020")
    s.add_argument("--porta", type=int, default=8020)
    an = sub.add_parser("analisar", help="analisa um WAV PCM")
    an.add_argument("wav")
    an.add_argument("--json", action="store_true")
    no = sub.add_parser("normalizar", help="normaliza o pico e corta silêncios")
    no.add_argument("entrada")
    no.add_argument("saida")
    no.add_argument("--alvo", type=float, default=-1.0, help="pico alvo em dBFS")
    no.add_argument("--sem-corte", action="store_true")
    si = sub.add_parser("sintetizar", help="voz por formantes a partir de texto")
    si.add_argument("texto")
    si.add_argument("saida")
    si.add_argument("--f0", type=float, default=120.0)
    sub.add_parser("roteiro", help="frases e checklist de consentimento")
    args = p.parse_args(argv)
    try:
        if args.comando in (None, "demo"):
            d = core.demo()
            print(f"ARA 802 · Áudio & Voz — demo: “{d['frase']}”")
            _imprimir_analise("Antes (voz sintética baixa, com silêncios):",
                              d["antes"])
            print(f"Corte de silêncio das pontas: -{d['corte_inicio_s']} s / "
                  f"-{d['corte_fim_s']} s")
            print(f"Normalização: +{d['ganho_normalizacao_db']} dB")
            _imprimir_analise("Depois (cortado e normalizado p/ -1 dBFS):",
                              d["depois"])
            print(f"Roteiro: {len(d['roteiro']['frases'])} frases · checklist "
                  f"de consentimento com "
                  f"{len(d['roteiro']['checklist_consentimento'])} itens")
        elif args.comando == "grafico":
            pasta = os.path.dirname(os.path.abspath(args.arquivo))
            os.makedirs(pasta, exist_ok=True)
            with open(args.arquivo, "w", encoding="utf-8") as f:
                f.write(core.grafico_svg())
            print(f"gráfico escrito em {args.arquivo}")
        elif args.comando == "serve":
            servir(args.porta)
        elif args.comando == "analisar":
            dados = core.ler_wav(args.wav)
            a = core.analisar(dados["amostras"], dados["taxa"])
            a["canais"] = dados["canais"]
            if args.json:
                print(json.dumps(a, ensure_ascii=False, indent=2))
            else:
                _imprimir_analise(f"{args.wav} ({dados['canais']} canal(is)):", a)
        elif args.comando == "normalizar":
            dados = core.ler_wav(args.entrada)
            amostras, taxa = dados["amostras"], dados["taxa"]
            if not args.sem_corte:
                amostras, ci, cf = core.cortar_silencio(amostras, taxa)
                print(f"silêncio cortado: -{ci} s / -{cf} s")
            amostras, ganho = core.normalizar(amostras, args.alvo)
            core.escrever_wav(args.saida, amostras, taxa)
            print(f"ganho {ganho:+} dB → {args.saida}")
            _imprimir_analise("Resultado:", core.analisar(amostras, taxa))
        elif args.comando == "sintetizar":
            amostras = core.sintetizar(args.texto, f0=args.f0)
            core.escrever_wav(args.saida, amostras)
            print(f"voz sintética (formantes, f0={args.f0:g} Hz) → {args.saida}")
            _imprimir_analise("Gerado:", core.analisar(amostras))
        elif args.comando == "roteiro":
            r = core.roteiro()
            print("Frases para gravar a SUA voz:")
            for i, frase in enumerate(r["frases"], 1):
                print(f"  {i}. {frase}")
            print("\nChecklist de consentimento (antes de gravar qualquer voz):")
            for item in r["checklist_consentimento"]:
                print(f"  [ ] {item}")
            print("\nDicas:")
            for dica in r["dicas"]:
                print(f"  - {dica}")
    except (core.ErroAudio, OSError) as e:
        print(f"erro: {e}", file=sys.stderr)
        return 1
    return 0
