/* Lector PDF La Goma 10.4 — el efecto «cristal líquido» se quitó (era lo más pesado de dibujar y casi no se
   notaba). Queda este objeto vacío para que las partes que lo llamaban sigan funcionando sin cambios. */
"use strict";
window.Cristal = {
  activo: false, quiere: false, razon: "",
  iniciar() {}, rehacer() {}, pausa() {},
  async decidir() { document.documentElement.classList.remove("cristal"); },
};
