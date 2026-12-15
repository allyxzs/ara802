"""Núcleo do ARA 802 — análise e produção de voz 100% local.

Só biblioteca padrão (wave, struct, math). Nenhuma clonagem de voz de
terceiros: a síntese é um formante simples e assumidamente robótico, e o
roteiro de gravação serve para a voz do próprio usuário, com checklist
de consentimento. Nada é enviado para a rede.
"""
import io
import math
import struct
import unicodedata
import wave

TAXA_PADRAO = 16000
LIMIAR_SILENCIO_DB = -45.0


class ErroAudio(Exception):
    pass


# ---------------------------------------------------------------- WAV
def ler_wav(origem):
    """Lê WAV PCM (8/16/24/32 bits, mono ou estéreo) de caminho ou bytes.

    Devolve dict com amostras mono em float [-1, 1] (média dos canais),
    taxa, canais e largura em bytes.
    """
    if isinstance(origem, (bytes, bytearray)):
        fluxo = io.BytesIO(bytes(origem))
    else:
        fluxo = open(origem, "rb")
    try:
        with wave.open(fluxo, "rb") as w:
            canais, largura = w.getnchannels(), w.getsampwidth()
            taxa, quadros = w.getframerate(), w.getnframes()
            if w.getcomptype() != "NONE":
                raise ErroAudio("só WAV PCM sem compressão é suportado")
            bruto = w.readframes(quadros)
    except (wave.Error, EOFError) as e:
        raise ErroAudio(f"WAV inválido: {e}") from e
    finally:
        if not isinstance(origem, (bytes, bytearray)):
            fluxo.close()
    if largura not in (1, 2, 3, 4) or canais < 1:
        raise ErroAudio("formato PCM não suportado")
    amostras = []
    passo = largura * canais
    for i in range(0, len(bruto) - passo + 1, passo):
        soma = 0.0
        for c in range(canais):
            ini = i + c * largura
            trecho = bruto[ini:ini + largura]
            if largura == 1:
                soma += (trecho[0] - 128) / 128.0
            elif largura == 2:
                soma += struct.unpack("<h", trecho)[0] / 32768.0
            elif largura == 3:
                v = int.from_bytes(trecho, "little", signed=True)
                soma += v / 8388608.0
            else:
                soma += struct.unpack("<i", trecho)[0] / 2147483648.0
        amostras.append(soma / canais)
    return {"amostras": amostras, "taxa": taxa, "canais": canais,
            "largura_bytes": largura}


def wav_bytes(amostras, taxa=TAXA_PADRAO):
    """Serializa amostras float mono como WAV PCM 16 bits."""
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(taxa)
        quadros = b"".join(
            struct.pack("<h", max(-32768, min(32767, round(a * 32767))))
            for a in amostras)
        w.writeframes(quadros)
    return buf.getvalue()


def escrever_wav(caminho, amostras, taxa=TAXA_PADRAO):
    with open(caminho, "wb") as f:
        f.write(wav_bytes(amostras, taxa))


# ---------------------------------------------------------------- análise
def _db(valor):
    return 20.0 * math.log10(valor) if valor > 0 else float("-inf")


def analisar(amostras, taxa=TAXA_PADRAO):
    """Mede duração, RMS, pico, silêncios, cruzamentos por zero e clipping."""
    n = len(amostras)
    if n == 0 or taxa <= 0:
        raise ErroAudio("áudio vazio")
    pico = max(abs(a) for a in amostras)
    rms = math.sqrt(sum(a * a for a in amostras) / n)
    media = sum(amostras) / n
    cruzamentos = sum(1 for i in range(1, n)
                      if (amostras[i - 1] < 0) != (amostras[i] < 0))
    clipadas = sum(1 for a in amostras if abs(a) >= 0.999)
    # silêncios: janelas de 10 ms com RMS abaixo do limiar, trechos >= 100 ms
    limiar = 10 ** (LIMIAR_SILENCIO_DB / 20.0)
    janela = max(1, taxa // 100)
    silencios, inicio = [], None
    for j in range(0, n, janela):
        trecho = amostras[j:j + janela]
        rms_j = math.sqrt(sum(a * a for a in trecho) / len(trecho))
        if rms_j < limiar:
            if inicio is None:
                inicio = j
        elif inicio is not None:
            if (j - inicio) / taxa >= 0.1:
                silencios.append((round(inicio / taxa, 3), round(j / taxa, 3)))
            inicio = None
    if inicio is not None and (n - inicio) / taxa >= 0.1:
        silencios.append((round(inicio / taxa, 3), round(n / taxa, 3)))
    return {
        "duracao_s": round(n / taxa, 3),
        "amostras": n,
        "taxa": taxa,
        "rms": round(rms, 6),
        "rms_dbfs": round(_db(rms), 2),
        "pico": round(pico, 6),
        "pico_dbfs": round(_db(pico), 2),
        "fator_crista_db": round(_db(pico) - _db(rms), 2) if rms else None,
        "dc_offset": round(media, 6),
        "cruzamentos_zero": cruzamentos,
        "taxa_cruzamento_hz": round(cruzamentos / 2 / (n / taxa), 1),
        "amostras_clipadas": clipadas,
        "silencios": [{"inicio_s": a, "fim_s": b, "duracao_s": round(b - a, 3)}
                      for a, b in silencios],
        "tempo_silencio_s": round(sum(b - a for a, b in silencios), 3),
    }


def normalizar(amostras, alvo_dbfs=-1.0):
    """Aplica ganho para o pico atingir o alvo (sem clipar). Devolve
    (novas_amostras, ganho_db)."""
    if not amostras:
        raise ErroAudio("áudio vazio")
    pico = max(abs(a) for a in amostras)
    if pico == 0:
        raise ErroAudio("áudio todo em silêncio: nada para normalizar")
    alvo = 10 ** (alvo_dbfs / 20.0)
    ganho = alvo / pico
    return [a * ganho for a in amostras], round(_db(ganho), 2)


def cortar_silencio(amostras, taxa=TAXA_PADRAO, limiar_db=LIMIAR_SILENCIO_DB,
                    margem_ms=50):
    """Corta o silêncio das pontas, mantendo uma margem. Devolve
    (cortadas, cortado_inicio_s, cortado_fim_s)."""
    limiar = 10 ** (limiar_db / 20.0)
    margem = int(taxa * margem_ms / 1000)
    ini = 0
    while ini < len(amostras) and abs(amostras[ini]) < limiar:
        ini += 1
    fim = len(amostras)
    while fim > ini and abs(amostras[fim - 1]) < limiar:
        fim -= 1
    if ini >= fim:
        raise ErroAudio("áudio todo abaixo do limiar de silêncio")
    ini_c = max(0, ini - margem)
    fim_c = min(len(amostras), fim + margem)
    return (amostras[ini_c:fim_c], round(ini_c / taxa, 3),
            round((len(amostras) - fim_c) / taxa, 3))


# ---------------------------------------------------------------- síntese
# Formantes (F1, F2 em Hz) das vogais do português — valores clássicos.
FORMANTES = {
    "a": (730, 1090), "e": (530, 1840), "i": (270, 2290),
    "o": (570, 840), "u": (300, 870),
}
FRICATIVAS = set("sfvxzç")
PLOSIVAS = set("ptkbdg")


def _sem_acento(texto):
    return "".join(c for c in unicodedata.normalize("NFD", texto.lower())
                   if unicodedata.category(c) != "Mn")


class _Ruido:
    """Ruído determinístico (LCG) para fricativas — mesma saída sempre."""

    def __init__(self, semente=802):
        self.estado = semente

    def proximo(self):
        self.estado = (1103515245 * self.estado + 12345) % (2 ** 31)
        return self.estado / 2 ** 30 - 1.0


def sintetizar(texto, f0=120.0, taxa=TAXA_PADRAO):
    """Voz sintética simples por formantes a partir do texto (sílabas).

    Vogais viram fonte harmônica filtrada pelos formantes; fricativas,
    ruído; plosivas, um estalo curto. É robótica de propósito: não imita
    nem clona a voz de ninguém.
    """
    texto = _sem_acento(texto.strip())
    if not texto:
        raise ErroAudio("texto vazio para sintetizar")
    ruido = _Ruido()
    amostras = []
    letras = [c for c in texto]
    total = max(1, sum(1 for c in letras if c.isalpha()))
    vistas = 0
    for c in letras:
        if c in " .,;:!?":
            amostras += [0.0] * int(taxa * (0.18 if c in ".!?" else 0.09))
            continue
        if not c.isalpha():
            continue
        vistas += 1
        # declinação natural: o tom cai ~15% ao longo da frase
        tom = f0 * (1.0 - 0.15 * vistas / total)
        if c in FORMANTES:
            dur = int(taxa * 0.14)
            f1, f2 = FORMANTES[c]
            for i in range(dur):
                t = i / taxa
                env = math.sin(math.pi * i / dur) ** 0.7
                fonte = sum(math.sin(2 * math.pi * tom * h * t) / h
                            for h in range(1, 9))
                ressonancia = (0.7 * math.sin(2 * math.pi * f1 * t)
                               + 0.45 * math.sin(2 * math.pi * f2 * t))
                amostras.append(0.32 * env * (0.55 * fonte + 0.45 * ressonancia
                                              * (0.5 + 0.5 * math.sin(2 * math.pi * tom * t))))
        elif c in FRICATIVAS:
            dur = int(taxa * 0.09)
            anterior = 0.0
            for i in range(dur):
                env = math.sin(math.pi * i / dur)
                atual = ruido.proximo()
                amostras.append(0.16 * env * (atual - 0.6 * anterior))
                anterior = atual
        elif c in PLOSIVAS:
            dur = int(taxa * 0.05)
            for i in range(dur):
                env = math.exp(-i / (taxa * 0.008))
                amostras.append(0.22 * env * ruido.proximo())
            amostras += [0.0] * int(taxa * 0.03)
        else:  # nasais e líquidas: tom grave suave
            dur = int(taxa * 0.09)
            for i in range(dur):
                t = i / taxa
                env = math.sin(math.pi * i / dur)
                amostras.append(0.20 * env * (math.sin(2 * math.pi * tom * t)
                                              + 0.4 * math.sin(4 * math.pi * tom * t)))
    if not amostras:
        raise ErroAudio("nada sintetizável no texto")
    pico = max(abs(a) for a in amostras) or 1.0
    return [a * 0.8 / pico for a in amostras]


def tom(freq=440.0, segundos=1.0, taxa=TAXA_PADRAO, amplitude=0.5):
    n = int(taxa * segundos)
    return [amplitude * math.sin(2 * math.pi * freq * i / taxa)
            * min(1.0, i / (taxa * 0.01), (n - i) / (taxa * 0.01))
            for i in range(n)]


# ---------------------------------------------------------------- roteiro
FRASES_ROTEIRO = [
    "O rato roeu a roupa do rei de Roma.",
    "A mesa de mixagem guarda a minha voz com carinho.",
    "Hoje o céu está limpo e o vento sopra do sul.",
    "Um, dois, três: testando o microfone da sala.",
    "Quem canta seus males espanta, diz o ditado.",
    "A gravação de amanhã começa às nove em ponto.",
]
CHECKLIST_CONSENTIMENTO = [
    "A voz gravada é a minha, ou tenho autorização escrita de quem fala.",
    "Quem fala sabe para que a gravação será usada e por quanto tempo.",
    "Nenhuma voz de terceiro será clonada, imitada ou treinada sem consentimento.",
    "Os arquivos ficam nesta máquina; compartilhar é decisão explícita minha.",
    "Posso apagar as gravações a qualquer momento — e sei onde elas estão.",
]


def roteiro():
    return {"frases": FRASES_ROTEIRO,
            "checklist_consentimento": CHECKLIST_CONSENTIMENTO,
            "dicas": ["Grave a 15–20 cm do microfone, fora do eixo do sopro.",
                      "Pico ideal entre -12 e -6 dBFS; depois normalize para -1 dBFS.",
                      "Sala com cortina e tapete ecoa menos que sala vazia."]}


# ---------------------------------------------------------------- demo
FRASE_DEMO = "ola mundo, esta e a mesa de voz"


def audio_demo():
    """Áudio determinístico da demo: silêncio + voz sintética + silêncio,
    em volume baixo de propósito (para a normalização ter o que fazer)."""
    voz = sintetizar(FRASE_DEMO)
    baixo = [a * 0.25 for a in voz]
    return ([0.0] * int(TAXA_PADRAO * 0.3) + baixo
            + [0.0] * int(TAXA_PADRAO * 0.4))


def envelope(amostras, colunas=120):
    """Envelope RMS por coluna, para desenhar forma de onda na UI/gráfico."""
    n = len(amostras)
    saida = []
    for c in range(colunas):
        ini, fim = c * n // colunas, max(c * n // colunas + 1, (c + 1) * n // colunas)
        trecho = amostras[ini:fim]
        saida.append({
            "min": round(min(trecho), 4), "max": round(max(trecho), 4),
            "rms": round(math.sqrt(sum(a * a for a in trecho) / len(trecho)), 4),
        })
    return saida


def demo():
    bruto = audio_demo()
    antes = analisar(bruto)
    cortado, corte_ini, corte_fim = cortar_silencio(bruto)
    normalizado, ganho = normalizar(cortado, -1.0)
    depois = analisar(normalizado)
    return {
        "frase": FRASE_DEMO,
        "antes": antes,
        "corte_inicio_s": corte_ini,
        "corte_fim_s": corte_fim,
        "ganho_normalizacao_db": ganho,
        "depois": depois,
        "envelope": envelope(bruto),
        "roteiro": roteiro(),
    }


def grafico_svg():
    """Forma de onda + envelope RMS do áudio demo, desenhados pelo código."""
    d = demo()
    env = d["envelope"]
    largura, altura = 820, 380
    x0, x1, meio, amp = 60, 790, 170, 120
    passo = (x1 - x0) / len(env)
    barras, linha_rms = [], []
    for i, e in enumerate(env):
        x = x0 + i * passo
        y_top, y_bot = meio - e["max"] * amp, meio - e["min"] * amp
        barras.append(f'<line x1="{x:.1f}" y1="{y_top:.1f}" x2="{x:.1f}" '
                      f'y2="{max(y_bot, y_top + 1):.1f}" stroke="#2e7d6b" stroke-width="3"/>')
        linha_rms.append(f"{x:.1f},{meio - e['rms'] * amp:.1f}")
    a, dep = d["antes"], d["depois"]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="{largura}" height="{altura}" viewBox="0 0 {largura} {altura}">
<rect width="{largura}" height="{altura}" fill="#17211d"/>
<text x="60" y="42" font-family="monospace" font-size="21" fill="#f2e8cf">ARA 802 · Áudio &amp; Voz — forma de onda da demo</text>
<text x="60" y="68" font-family="monospace" font-size="14" fill="#9fc4b5">“{d["frase"]}” · {a["duracao_s"]} s · pico {a["pico_dbfs"]} dBFS → {dep["pico_dbfs"]} dBFS após normalizar (+{d["ganho_normalizacao_db"]} dB)</text>
<line x1="{x0}" y1="{meio}" x2="{x1}" y2="{meio}" stroke="#43584f" stroke-dasharray="4 4"/>
{chr(10).join(barras)}
<polyline points="{' '.join(linha_rms)}" fill="none" stroke="#e8b34b" stroke-width="2"/>
<text x="60" y="330" font-family="monospace" font-size="14" fill="#9fc4b5">verde: mín/máx por coluna · amarelo: envelope RMS · silêncios: {a["tempo_silencio_s"]} s em {len(a["silencios"])} trechos</text>
<text x="60" y="356" font-family="monospace" font-size="14" fill="#9fc4b5">corte de pontas: -{d["corte_inicio_s"]} s / -{d["corte_fim_s"]} s · RMS final {dep["rms_dbfs"]} dBFS · cruzamentos/s {a["taxa_cruzamento_hz"]} Hz</text>
</svg>
'''
