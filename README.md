# ARA 802 — Áudio & Voz

![Demonstração do Áudio & Voz](assets/demo.gif)

<img src="assets/logo.svg" width="96" align="left" alt="Logo do ARA 802">

**A sua voz, na sua mesa, sem sair da máquina.**

Síntese, produção de voz e cuidado ético com quem fala — tudo local:
analisa WAV PCM (duração, RMS, pico em dBFS, trechos de silêncio, taxa de
cruzamento por zero, clipping), normaliza o ganho, corta o silêncio das
pontas, sintetiza uma voz simples por formantes a partir de texto e traz
um roteiro de gravação com checklist de consentimento para a **sua**
voz. Sem clonagem de voz de terceiros, sem nuvem, sem conta: a síntese é
robótica de propósito e nenhum áudio sai do seu computador.

![Mesa de mixagem do ARA 802](assets/print.png)

## O que ele faz

- **Analisar** qualquer WAV PCM (8/16/24/32 bits, mono ou estéreo):
  duração, pico e RMS em dBFS, fator de crista, DC offset, cruzamentos
  por zero, amostras clipadas e os trechos de silêncio (janelas de 10 ms
  abaixo de −45 dBFS, trechos de 100 ms ou mais).
- **Normalizar** o pico para o alvo que você quiser (padrão −1 dBFS) e
  **cortar o silêncio** das pontas mantendo 50 ms de margem.
- **Sintetizar** voz por formantes: vogais viram fonte harmônica
  filtrada pelos formantes clássicos do português (a/e/i/o/u),
  fricativas viram ruído determinístico, plosivas um estalo curto, com
  declinação natural do tom ao longo da frase.
- **Roteiro** com 6 frases para gravar a própria voz, dicas de
  microfone e um checklist de consentimento de 5 itens — antes de
  gravar qualquer pessoa.

## Exemplos reais (demo offline, valores conferidos)

A demo sintetiza “ola mundo, esta e a mesa de voz” em volume baixo, com
silêncio nas pontas, e depois corta e normaliza:

| Medida | Antes | Depois |
|---|---|---|
| Duração | 4,06 s (64.960 amostras @ 16 kHz) | 3,458 s |
| Pico | −13,98 dBFS | −1,0 dBFS |
| RMS | −26,68 dBFS | −13,01 dBFS |
| Silêncio | 0,88 s em 3 trechos (0–0,3 s; 1,3–1,48 s; 3,66–4,06 s) | 0,18 s (a pausa da vírgula) |
| Cruzamentos por zero | 5.928 (730,0 Hz) | 5.928 (857,1 Hz) |

- Corte de silêncio das pontas: **−0,25 s / −0,351 s**.
- Ganho de normalização aplicado: **+12,98 dB**, sem clipar (0 amostras
  clipadas antes e depois).
- `sintetizar "ola mundo"` gera exatamente **1,0 s** de WAV, pico
  **−1,94 dBFS** — mesma entrada, mesmo arquivo, sempre.

![Forma de onda e envelope RMS da demo](assets/grafico.svg)

## Como rodar

Só Python 3.10+ da biblioteca padrão — nenhuma dependência.

```bash
./bin/ara802 demo                                   # demonstração offline
./bin/ara802 analisar exemplo/voz-sintetica.wav     # mede um WAV
./bin/ara802 analisar gravacao.wav --json           # idem, em JSON
./bin/ara802 normalizar gravacao.wav limpa.wav      # corta pontas + pico em -1 dBFS
./bin/ara802 normalizar gravacao.wav limpa.wav --alvo -3 --sem-corte
./bin/ara802 sintetizar "ola mundo" ola.wav         # voz por formantes
./bin/ara802 sintetizar "ola mundo" ola.wav --f0 180
./bin/ara802 roteiro                                # frases + consentimento
./bin/ara802 grafico                                # regera assets/grafico.svg
./bin/ara802 serve                                  # http://127.0.0.1:8020
```

## Interface web

Em `http://127.0.0.1:8020` (só localhost) fica a **mesa de mixagem**:
quatro canais (VOZ, TOM 440, RUÍDO e MASTER) com faders verticais, VU
meters de agulha, botões MUTE e SOLO, visor LCD com a análise da demo,
forma de onda desenhada e uma fita adesiva onde você escreve a frase,
ajusta o tom e sintetiza. Ao tocar, os faders mandam de verdade no
volume de cada canal via WebAudio do seu navegador.

## API JSON

| Rota | O que faz |
|---|---|
| `GET /api/health` | saúde do agente |
| `GET /api/demo` | análise da demo (antes/depois, envelope, roteiro) |
| `GET /api/roteiro` | frases, dicas e checklist de consentimento |
| `POST /api/sintetizar` | `{texto, f0}` → análise, envelope e WAV em base64 |

## Testes

```bash
make test    # 18 testes: análise, processamento, síntese, demo, CLI e servidor
make check   # testes + gráfico byte a byte
```

## Privacidade e ética

Tudo roda na sua máquina: sem rede, sem telemetria, sem fonte externa.
Este agente **não clona nem imita a voz de ninguém** — a síntese é um
formante simples, assumidamente robótico. Para gravar voz de verdade, o
roteiro pede consentimento explícito de quem fala, finalidade clara e
arquivos sob o seu controle, apagáveis a qualquer momento.

## Licença

MIT © 2026 allyxzs. Veja [LICENSE](LICENSE).
