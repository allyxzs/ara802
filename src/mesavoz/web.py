"""UI-objeto do ARA 802: uma mesa de mixagem de estúdio.

Canais com faders verticais de verdade (VOZ, TOM 440, RUÍDO ROSA e
MASTER), VU meters com agulha, botões MUTE/SOLO, fita adesiva com a
frase a sintetizar e um visor LCD com a análise. Tudo inline, sem CDN.
"""

PAGINA = r"""<!DOCTYPE html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ARA 802 · Áudio &amp; Voz — mesa de mixagem</title>
<style>
*{box-sizing:border-box}body{margin:0;background:#101613;color:#e8e2d0;
font-family:ui-monospace,Menlo,Consolas,monospace;padding:18px}
.mesa{max-width:980px;margin:0 auto;background:linear-gradient(180deg,#2b3833,#1c2622 60%,#141c19);
border:3px solid #0a0e0c;border-radius:14px;padding:18px 22px 22px;
box-shadow:0 18px 40px #000a,inset 0 1px 0 #ffffff2a;transform:perspective(1400px) rotateX(2deg)}
.placa{display:flex;justify-content:space-between;align-items:baseline;border-bottom:2px solid #0a0e0c;padding-bottom:8px}
.placa h1{font-size:22px;margin:0;letter-spacing:2px;color:#f2e8cf}
.placa span{color:#9fc4b5;font-size:12px}
.visor{background:#0d1f16;border:2px inset #000;border-radius:6px;color:#7fe6a8;
padding:10px 14px;margin:14px 0;font-size:13px;min-height:64px;white-space:pre-wrap}
canvas#onda{width:100%;height:110px;background:#0d1f16;border:2px inset #000;border-radius:6px}
.canais{display:flex;gap:14px;margin-top:16px;flex-wrap:wrap}
.canal{flex:1;min-width:150px;background:linear-gradient(180deg,#33423b,#24312c);
border:1px solid #0a0e0c;border-radius:8px;padding:12px;text-align:center}
.canal h2{font-size:13px;letter-spacing:2px;margin:0 0 8px;color:#f2e8cf}
.vu{position:relative;height:64px;background:#f4e9c8;border-radius:32px 32px 6px 6px;overflow:hidden;margin-bottom:10px}
.vu .arco{position:absolute;inset:8px 10px auto;height:44px;border-top:3px solid #b03a2e;border-radius:50%}
.agulha{position:absolute;left:50%;bottom:4px;width:3px;height:52px;background:#222;
transform-origin:50% 100%;transform:rotate(-42deg);transition:transform .08s}
.fader{writing-mode:vertical-lr;direction:rtl;width:36px;height:170px;accent-color:#e8b34b}
.botoes{display:flex;gap:6px;justify-content:center;margin-top:8px}
button{background:#3d4f46;color:#f2e8cf;border:1px solid #0a0e0c;border-radius:5px;
padding:6px 10px;font:inherit;font-size:12px;cursor:pointer;box-shadow:0 3px 0 #0a0e0c}
button:active{transform:translateY(2px);box-shadow:0 1px 0 #0a0e0c}
button.ligado{background:#e8b34b;color:#221a08}
.fita{background:#e8ddba;color:#33302a;border-radius:3px;padding:10px 14px;margin-top:16px;
transform:rotate(-.6deg);box-shadow:0 4px 10px #0008;display:flex;gap:10px;flex-wrap:wrap;align-items:center}
.fita input[type=text]{flex:1;min-width:220px;background:transparent;border:none;border-bottom:2px dashed #8a7f5c;
font:inherit;font-size:16px;color:#33302a;padding:4px}
.fita label{font-size:12px}
.rodape{margin-top:14px;color:#9fc4b5;font-size:12px;display:flex;justify-content:space-between;flex-wrap:wrap;gap:8px}
</style></head><body>
<div class="mesa">
 <div class="placa"><h1>MESA DE VOZ · ARA 802</h1><span>Áudio &amp; Voz · 127.0.0.1:8020 · nada sai da máquina</span></div>
 <div class="visor" id="visor">ligando a mesa…</div>
 <canvas id="onda" width="920" height="110"></canvas>
 <div class="canais" id="canais"></div>
 <div class="fita">
   <label for="frase">frase na fita:</label>
   <input type="text" id="frase" value="ola mundo, esta e a mesa de voz" maxlength="120">
   <label>tom <input type="range" id="f0" min="80" max="220" value="120" style="width:90px"></label>
   <button id="sintetizar">SINTETIZAR</button>
   <button id="tocar">▶ TOCAR</button>
   <button id="parar">■ PARAR</button>
 </div>
 <div class="rodape"><span>síntese por formantes — robótica de propósito, sem clonar voz de ninguém</span>
 <span id="consentimento"></span></div>
</div>
<script>
const $=id=>document.getElementById(id);
const CANAIS=[["VOZ","voz"],["TOM 440","tom"],["RUÍDO","ruido"],["MASTER","master"]];
let ctx,ganhos={},fontes={},analisadores={},bufferVoz=null,tocando=false;
$("canais").innerHTML=CANAIS.map(([nome,id])=>`
 <div class="canal"><h2>${nome}</h2>
  <div class="vu"><div class="arco"></div><div class="agulha" id="vu-${id}"></div></div>
  <input class="fader" type="range" min="0" max="100" value="${id==="master"?80:65}" id="fader-${id}" aria-label="fader ${nome}">
  <div class="botoes"><button id="mute-${id}">MUTE</button>${id!=="master"?`<button id="solo-${id}">SOLO</button>`:""}</div>
 </div>`).join("");
function audio(){ if(ctx) return; ctx=new (window.AudioContext||window.webkitAudioContext)();
  ganhos.master=ctx.createGain(); analisadores.master=ctx.createAnalyser();
  ganhos.master.connect(analisadores.master).connect(ctx.destination);
  for(const id of ["voz","tom","ruido"]){ ganhos[id]=ctx.createGain();
    analisadores[id]=ctx.createAnalyser();
    ganhos[id].connect(analisadores[id]).connect(ganhos.master); }
  aplicarFaders(); requestAnimationFrame(medir); }
function aplicarFaders(){ if(!ctx) return;
  const solos=["voz","tom","ruido"].filter(id=>$("solo-"+id).classList.contains("ligado"));
  for(const [,id] of CANAIS){ let v=$("fader-"+id).value/100;
    if($("mute-"+id).classList.contains("ligado")) v=0;
    if(solos.length && id!=="master" && !solos.includes(id)) v=0;
    ganhos[id].gain.setTargetAtTime(v*v,ctx.currentTime,.03); } }
for(const [,id] of CANAIS){ $("fader-"+id).oninput=()=>{audio();aplicarFaders()};
  $("mute-"+id).onclick=e=>{e.target.classList.toggle("ligado");audio();aplicarFaders()};
  const s=$("solo-"+id); if(s) s.onclick=e=>{e.target.classList.toggle("ligado");audio();aplicarFaders()}; }
function medir(){ const dados=new Uint8Array(256);
  for(const [,id] of CANAIS){ analisadores[id].getByteTimeDomainData(dados);
    let pico=0; for(const v of dados) pico=Math.max(pico,Math.abs(v-128)/128);
    $("vu-"+id).style.transform=`rotate(${-42+Math.min(1,pico*1.6)*84}deg)`; }
  requestAnimationFrame(medir); }
function desenhar(env){ const c=$("onda"),g=c.getContext("2d");
  g.fillStyle="#0d1f16"; g.fillRect(0,0,c.width,c.height);
  g.strokeStyle="#2e7d6b"; g.lineWidth=3; const passo=c.width/env.length;
  env.forEach((e,i)=>{ g.beginPath(); g.moveTo(i*passo+2,55-e.max*48);
    g.lineTo(i*passo+2,55-e.min*48+1); g.stroke(); });
  g.strokeStyle="#e8b34b"; g.lineWidth=2; g.beginPath();
  env.forEach((e,i)=>{ const x=i*passo+2,y=55-e.rms*48; i?g.lineTo(x,y):g.moveTo(x,y); }); g.stroke(); }
async function carregarDemo(){ const d=await (await fetch("/api/demo")).json();
  desenhar(d.envelope);
  $("visor").textContent=`DEMO “${d.frase}”\nantes: ${d.antes.duracao_s}s · pico ${d.antes.pico_dbfs} dBFS · RMS ${d.antes.rms_dbfs} dBFS · silêncio ${d.antes.tempo_silencio_s}s\n`+
   `corte -${d.corte_inicio_s}s/-${d.corte_fim_s}s · normalizar +${d.ganho_normalizacao_db} dB → pico ${d.depois.pico_dbfs} dBFS`;
  $("consentimento").textContent="checklist: "+d.roteiro.checklist_consentimento.length+" itens de consentimento";
  await sintetizar(false); }
async function sintetizar(mostrar=true){ const r=await fetch("/api/sintetizar",{method:"POST",
    headers:{"Content-Type":"application/json"},
    body:JSON.stringify({texto:$("frase").value,f0:+$("f0").value})});
  const d=await r.json(); if(d.erro){ $("visor").textContent="erro: "+d.erro; return; }
  audio(); const bin=atob(d.wav_base64), bytes=new Uint8Array(bin.length);
  for(let i=0;i<bin.length;i++) bytes[i]=bin.charCodeAt(i);
  bufferVoz=await ctx.decodeAudioData(bytes.buffer); desenhar(d.envelope);
  if(mostrar) $("visor").textContent=`SINTETIZADO “${d.texto}” · ${d.analise.duracao_s}s · pico ${d.analise.pico_dbfs} dBFS · RMS ${d.analise.rms_dbfs} dBFS\naperte TOCAR — os faders mandam no volume de cada canal.`; }
$("sintetizar").onclick=()=>sintetizar(true);
$("tocar").onclick=async()=>{ audio(); await ctx.resume(); parar();
  const voz=ctx.createBufferSource(); voz.buffer=bufferVoz; voz.loop=true; voz.connect(ganhos.voz);
  const tom=ctx.createOscillator(); tom.frequency.value=440;
  const gTom=ctx.createGain(); gTom.gain.value=.12; tom.connect(gTom).connect(ganhos.tom);
  const buf=ctx.createBuffer(1,ctx.sampleRate*2,ctx.sampleRate), ch=buf.getChannelData(0);
  let ultimo=0; for(let i=0;i<ch.length;i++){ const branco=Math.random()*2-1;
    ultimo=(ultimo+.02*branco)/1.02; ch[i]=ultimo*3; }
  const ruido=ctx.createBufferSource(); ruido.buffer=buf; ruido.loop=true; ruido.connect(ganhos.ruido);
  fontes={voz,tom,ruido}; voz.start(); tom.start(); ruido.start(); tocando=true; };
function parar(){ for(const f of Object.values(fontes)){ try{f.stop()}catch(e){} } fontes={}; tocando=false; }
$("parar").onclick=parar;
carregarDemo();
</script></body></html>
"""
