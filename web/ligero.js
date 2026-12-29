/* Lector PDF La Goma 10.1 — «modo ligero» para computadoras sin tarjeta de video moderna.
   Se decide ANTES de dibujar nada (va en <head>), para que la primera pantalla ya salga ligera.
   Ligero = sin vidrio (desenfoques), sin cristal líquido, sin lluvia de temporada y con animaciones
   cortas: es lo que hace lenta la ventana en una PC sin aceleración (p. ej. Intel HD 2500 en Windows 11,
   que corre con el «Adaptador de pantalla básico de Microsoft»). */
"use strict";
window.Rendimiento = (() => {
  let gpu = "", soft = false;
  try {
    const cv = document.createElement("canvas");
    const gl = cv.getContext("webgl", { failIfMajorPerformanceCaveat: true }) || null;
    if (!gl) soft = true;
    else {
      const x = gl.getExtension("WEBGL_debug_renderer_info");
      gpu = x ? gl.getParameter(x.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER);
      const lose = gl.getExtension("WEBGL_lose_context"); if (lose) lose.loseContext();
    }
  } catch (e) { soft = true; }
  if (!soft && !gpu) {
    try { const g2 = document.createElement("canvas").getContext("webgl");
      const x = g2 && g2.getExtension("WEBGL_debug_renderer_info"); gpu = x ? g2.getParameter(x.UNMASKED_RENDERER_WEBGL) : ""; } catch (e) { /* */ }
  }
  if (/SwiftShader|Basic Render|Microsoft Basic|llvmpipe|Software/i.test(gpu)) soft = true;     // dibuja el procesador
  const viejo = /HD Graphics (2000|2500|3000|4000)\b|HD Graphics(?! ?\d)|GMA|Mobile Intel/i.test(gpu);
  const pocos = (navigator.hardwareConcurrency || 4) <= 2 || (navigator.deviceMemory || 8) <= 4;
  const auto = soft || viejo || pocos;
  let pref = "auto";
  try { pref = localStorage.getItem("lagoma-rendimiento") || "auto"; } catch (e) { /* */ }
  const ligero = pref === "ligero" || (pref === "auto" && auto);
  if (ligero) document.documentElement.classList.add("ligero");
  return {
    gpu: gpu || (soft ? "sin aceleración (dibujo por software)" : "desconocida"), soft, auto, pref, ligero,
    razon: soft ? "sin aceleración de video" : viejo ? "tarjeta de video antigua" : pocos ? "poca memoria o procesador" : "",
    poner(p) {
      try { localStorage.setItem("lagoma-rendimiento", p); } catch (e) { /* */ }
      this.pref = p; this.ligero = p === "ligero" || (p === "auto" && this.auto);
      document.documentElement.classList.toggle("ligero", this.ligero);
    },
  };
})();
