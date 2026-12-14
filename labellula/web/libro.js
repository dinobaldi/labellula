"use strict";
// Pagina «Libro»: la cartella di appoggio con le foto scelte per il fotolibro (labellula/libro.py).
const $ = (id) => document.getElementById(id);
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

async function api(percorso) {
  const r = await fetch(percorso);
  const j = await r.json();
  if (!r.ok) throw new Error(j.errore || r.statusText);
  return j;
}
async function invia(percorso, corpo = {}) {
  const r = await fetch(percorso, { method: "POST", body: JSON.stringify(corpo),
    headers: { "Content-Type": "application/json", "X-Labellula": "1" } });
  const j = await r.json();
  if (!r.ok) throw new Error(j.errore || r.statusText);
  return j;
}
function esito(id, testo, errore = false) { const e = $(id); e.textContent = testo; e.style.color = errore ? "#c62828" : ""; }

let versione = Date.now();
function mostra(s) {
  $("n").textContent = s.n;
  if (document.activeElement !== $("cartella")) $("cartella").value = s.cartella;
  if (!s.foto.length) {
    $("elenco").innerHTML = `<p class="tenue">Il libro è ancora vuoto. Torna alla ricerca e premi ＋📖 sulle foto che vuoi.</p>`;
    return;
  }
  const anni = {};
  for (const f of s.foto) (anni[f.anno || "Senza data"] = anni[f.anno || "Senza data"] || []).push(f);
  $("elenco").innerHTML = Object.entries(anni).map(([a, ff]) =>
    `<h3 class="anno">${esc(a)} <small>(${ff.length} foto)</small></h3><div class="foto-libro">` +
    ff.map((f) => `<div class="fl" data-nome="${esc(f.nome)}">
      <img loading="lazy" src="/api/libro/miniatura?nome=${encodeURIComponent(f.nome)}&v=${versione}" alt="${esc(f.didascalia || f.nome)}" title="${esc(f.didascalia || f.nome)}">
      <button class="togli" type="button" title="Togli dal libro (la copia va in _tolte)" aria-label="Togli dal libro">✕</button>
      <div class="n" title="${esc(f.nome)}">${esc(f.nome)}</div></div>`).join("") + `</div>`).join("");
}
async function carica() {
  try { mostra(await api("/api/libro")); } catch (e) { $("elenco").innerHTML = `<p class="avviso">Errore: ${esc(e.message)}</p>`; }
}

$("elenco").addEventListener("click", async (e) => {
  const box = e.target.closest(".fl");
  if (!box) return;
  const nome = box.dataset.nome;
  if (e.target.closest(".togli")) {
    try { await invia("/api/libro/togli", { nome }); box.remove(); carica(); } catch (err) { alert("Errore: " + err.message); }
    return;
  }
  if (e.target.tagName === "IMG") {
    $("grande-img").src = `/api/libro/foto?nome=${encodeURIComponent(nome)}`;
    $("grande-nome").textContent = nome;
    $("grande").showModal();
  }
});
$("grande").addEventListener("click", () => $("grande").close());

$("b-cambia").addEventListener("click", async () => {
  try {
    const s = await invia("/api/libro/cartella", { cartella: $("cartella").value });
    versione = Date.now(); mostra(s); esito("esito-cartella", "Ora il libro è in " + s.cartella);
  } catch (e) { esito("esito-cartella", e.message, true); }
});
$("cartella").addEventListener("keydown", (e) => { if (e.key === "Enter") $("b-cambia").click(); });
$("b-apri").addEventListener("click", async () => {
  try { await invia("/api/libro/apri"); } catch (e) { esito("esito-cartella", e.message, true); }
});
$("b-stampa").addEventListener("click", async () => {
  esito("esito-stampa", "Copio…");
  try { const r = await invia("/api/libro/stampa"); esito("esito-stampa", `✓ ${r.copiate} foto numerate in ${r.cartella}`); }
  catch (e) { esito("esito-stampa", e.message, true); }
});
$("b-importa").addEventListener("click", async () => {
  esito("esito-importa", "Copio le foto scelte… (con molte foto ci vuole qualche minuto)");
  try {
    const r = await invia("/api/libro/importa", { cartella_libro: $("cartella-tempo").value });
    esito("esito-importa", `✓ ${r.nuove} foto aggiunte` + (r.gia ? `, ${r.gia} c'erano già` : "") +
      (r.mancanti ? `, ${r.mancanti} non trovate nella cartella` : "") + ` (da ${r.scelta}).`);
    carica();
  } catch (e) { esito("esito-importa", e.message, true); }
});
carica();
