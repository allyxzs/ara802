# Changelog

## 1.0.0 — 2026-12-15

- Primeira versão do ARA 802 Áudio & Voz (família 8xx Criação & Mídia).
- Análise de WAV PCM (duração, RMS, pico dBFS, silêncios, cruzamentos
  por zero, clipping), normalização de ganho e corte de silêncio das pontas.
- Síntese de voz simples por formantes a partir de texto (robótica de
  propósito; sem clonagem de voz de terceiros).
- Roteiro de gravação com checklist de consentimento para voz própria.
- Mesa de mixagem interativa em 127.0.0.1:8020 (faders, VU meters,
  mute/solo, canais de voz/tom/ruído via WebAudio do cliente).
