// Labellula · Famiglia: albero genealogico con domande guidate, «Chi è?», controllo del riconoscimento, nomi nelle schede.
// Tutto resta su questo computer: la pagina parla solo con il server locale di Labellula.
"use strict";

const $ = (id) => document.getElementById(id);
function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}
async function api(percorso, parametri = {}) {
  const u = new URL(percorso, location.href);
  for (const [k, v] of Object.entries(parametri)) if (v !== "" && v != null) u.searchParams.set(k, v);
  const r = await fetch(u);
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.errore || r.statusText);
  return j;
}
async function invia(percorso, corpo = {}) {
  const r = await fetch(percorso, { method: "POST", body: JSON.stringify(corpo),
    headers: { "Content-Type": "application/json", "X-Labellula": "1" } });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.errore || r.statusText);
  return j;
}
const ESTRANEI = "Altro";
const DOMANDE = ["io", "coniuge", "figli", "genitori", "genitori_coniuge", "fratelli", "fratelli_coniuge", "nonni", "altri"];

let S = null;                 // stato dal server (/api/famiglia)
let schedaAttiva = "persone";

// ------------------------------------------------------------------ albero: letture
const persone = () => S.albero.persone;
const perId = (id) => persone().find((p) => p.id === id);
const legami = () => S.albero.legami;
const io = () => perId(S.albero.io);
function genitoriDi(id) { return legami().filter((l) => l.tipo === "genitore" && l.figlio === id).map((l) => l.genitore); }
function figliDi(id) { return legami().filter((l) => l.tipo === "genitore" && l.genitore === id).map((l) => l.figlio); }
function coniugiDi(id) {
  return legami().filter((l) => l.tipo === "unione" && (l.a === id || l.b === id)).map((l) => (l.a === id ? l.b : l.a));
}
function fratelliDi(id) {
  const out = new Set(legami().filter((l) => l.tipo === "fratelli" && (l.a === id || l.b === id)).map((l) => (l.a === id ? l.b : l.a)));
  for (const g of genitoriDi(id)) for (const f of figliDi(g)) if (f !== id) out.add(f);
  return [...out];
}
function parentela(p) {
  if (p.id === S.albero.io) return T("tu");
  return S.parentele[p.etichetta] || "";
}
function natoTesto(p) {
  if (!p.nato) return "";
  const [a, m, g] = p.nato.split("-");
  if (p.nato_incerto) return m === "01" && g === "01" ? a : `${m}/${a}`;
  return `${g}/${m}/${a}`;
}
function annoNascita(p) { return p.nato ? (p.nato_incerto && p.nato.endsWith("-01-01") ? "~" : "") + p.nato.slice(0, 4) : ""; }
function iniziale(p) { return esc((p.nome || p.etichetta || "?").slice(0, 1).toUpperCase()); }
function avatar(p, cls = "") {
  const v = S.avatar[p.etichetta];
  return v ? `<img class="${cls}" src="api/famiglia/volto?id=${v}&stile=primo_piano" alt="" loading="lazy">`
           : `<span class="vuoto ${cls}">${iniziale(p)}</span>`;
}
function slug(s) {
  return s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase().replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "") || "persona";
}
function nuovoId(etichetta, bozza) {
  const usati = new Set(bozza.persone.map((p) => p.id));
  let id = slug(etichetta), k = 2;
  while (usati.has(id)) id = `${slug(etichetta)}_${k++}`;
  return id;
}
function copiaAlbero() { return JSON.parse(JSON.stringify(S.albero)); }

// ------------------------------------------------------------------ caricamento e salvataggio
async function ricarica() {
  S = await api("api/famiglia");
  disegnaRiquadro();
  disegnaLavoro(S.lavoro);
  if (S.lavoro && S.lavoro.attivo) sorveglia();
  disegnaScheda();
}
async function salvaAlbero(bozza) {
  const r = await invia("api/famiglia/albero", { albero: bozza });
  S.albero = r.albero;
  await ricarica();
  return r.albero;
}
function mostraErrore(el, ex) {
  el.innerHTML = `<div class="errore">${esc(ex.message || ex)}</div>`;
}

// ------------------------------------------------------------------ riquadro in alto: volti e lavori
// avviso sulla privacy dei volti: si vede finché non premi «Ho capito», poi si riapre dal piede della pagina
const CHIAVE_AVVISO = "labellula.famiglia.avviso_volti";
function mostraAvviso(forza = false) {
  let visto = false;
  try { visto = localStorage.getItem(CHIAVE_AVVISO) === "1"; } catch { /* niente */ }
  $("av-cartella").textContent = (S && S.cartella) || "";
  $("avviso-volti").hidden = visto && !forza;
}
$("av-ok").addEventListener("click", () => {
  try { localStorage.setItem(CHIAVE_AVVISO, "1"); } catch { /* niente */ }
  $("avviso-volti").hidden = true;
});
$("av-apri").addEventListener("click", () => { mostraAvviso(true); $("avviso-volti").scrollIntoView({ behavior: "smooth" }); });

function disegnaRiquadro() {
  const conf = Object.entries(S.conferme).filter(([n]) => n !== ESTRANEI).reduce((s, [, n]) => s + n, 0);
  const foto = Object.values(S.riconosciuti || {}).reduce((s, n) => s + n, 0);
  const c = [[persone().length, T("persone nell'albero")], [conf, T("volti confermati da te")]];
  if (S.volti) c.push([S.volti.foto_archivio.toLocaleString(LOCALE), T("foto dell'archivio analizzate")],
                      [S.volti.volti.toLocaleString(LOCALE), T("volti trovati")]);
  if (foto) c.push([foto.toLocaleString(LOCALE), T("presenze nelle foto")]);
  $("contatori").innerHTML = c.map(([n, t]) => `<div><b>${esc(n)}</b><span>${esc(t)}</span></div>`).join("");
  const testo = $("volti-testo"), az = $("volti-azioni");
  az.innerHTML = "";
  const attivo = S.lavoro && S.lavoro.attivo;
  if (!S.opencv) {
    testo.innerHTML = `<span class="errore" style="display:inline-block">${esc(T("Per riconoscere i volti serve OpenCV, che non è installato. Rilancia l'installatore di Labellula, oppure nel terminale: pip install opencv-python-headless"))}</span>`;
    return;
  }
  if (!S.volti) {
    testo.textContent = T("I volti non sono ancora stati cercati nelle foto. Labellula guarda tutte le foto dell'archivio usando solo il processore (la prima volta scarica circa 40 MB di modelli): con decine di migliaia di foto ci vogliono ore, ma intanto puoi preparare l'albero.");
    az.innerHTML = `<button type="button" class="principale" data-lavoro="analizza" ${attivo ? "disabled" : ""}>${esc(T("Cerca i volti nelle foto"))}</button>`;
  } else {
    testo.textContent = T("Quando aggiungi foto all'archivio, premi «Cerca i volti nelle foto nuove»: le foto già viste vengono saltate.") +
      (S.aggiornate_il ? " " + T("Schede aggiornate l'ultima volta: {d}.", { d: S.aggiornate_il.replace("T", " ").slice(0, 16) }) : "");
    az.innerHTML = `<button type="button" data-lavoro="analizza" ${attivo ? "disabled" : ""}>${esc(T("Cerca i volti nelle foto nuove"))}</button>`;
  }
}

const NOMI_LAVORO = { analizza: "Cerco i volti nelle foto", riconosci: "Riconosco le persone", schede: "Aggiorno le schede" };
let timerLavoro = null;
function disegnaLavoro(l) {
  const box = $("lavoro-fam");
  if (!l || !l.tipo) { box.hidden = true; return; }
  box.hidden = !l.attivo;
  $("lf-titolo").textContent = T(NOMI_LAVORO[l.tipo] || l.tipo);
  $("lf-fase").textContent = l.totale ? `${(l.fatte || 0).toLocaleString(LOCALE)} / ${l.totale.toLocaleString(LOCALE)}` : T(l.fase || "");
  const barra = $("lf-barra");
  if (l.totale) { barra.max = l.totale; barra.value = l.fatte || 0; } else barra.removeAttribute("value");
  $("lf-messaggi").textContent = (l.messaggi || []).slice(-4).join("\n");
  $("lf-ferma").disabled = l.fase === "in arresto";
}
function esitoLavoro(l) {
  const el = $("esito-lavoro");
  if (!l || !l.tipo || l.attivo) { el.innerHTML = ""; return; }
  if (l.fase === "errore") { el.innerHTML = `<div class="errore">${esc(T(NOMI_LAVORO[l.tipo]))}: ${esc(l.errore || "")}</div>`; return; }
  let t = "";
  if (l.fase === "fermato") t = T("Lavoro fermato: puoi riprenderlo quando vuoi, il lavoro fatto non si perde.");
  else if (l.tipo === "analizza") t = T("Fatto: volti cercati in {n} foto nuove.", { n: (l.esito?.foto_analizzate ?? 0).toLocaleString(LOCALE) });
  else if (l.tipo === "riconosci") t = T("Riconoscimento pronto.");
  else if (l.tipo === "schede") {
    const r = l.esito || {};
    const agg = (r.radici || []).reduce((s, x) => s + (x.schede_aggiornate || 0), 0);
    const ft = (r.radici || []).reduce((s, x) => s + (x.foto || 0), 0);
    t = T("Fatto: persone riconosciute in {f} foto, {a} schede aggiornate.", { f: ft.toLocaleString(LOCALE), a: agg.toLocaleString(LOCALE) });
  }
  el.innerHTML = t ? `<p class="ok">✓ ${esc(t)}</p>` : "";
}
async function avviaLavoro(tipo) {
  try {
    const l = await invia("api/famiglia/lavoro", { tipo });
    S.lavoro = l;
    $("esito-lavoro").innerHTML = "";
    disegnaRiquadro(); disegnaLavoro(l); disegnaScheda();
    sorveglia();
  } catch (ex) { mostraErrore($("esito-lavoro"), ex); }
}
function sorveglia() {
  clearTimeout(timerLavoro);
  timerLavoro = setTimeout(async () => {
    try {
      const l = await api("api/famiglia/lavoro");
      disegnaLavoro(l);
      if (l.attivo) return sorveglia();
      S.lavoro = l;
      await ricarica();
      esitoLavoro(l);
      if (l.tipo === "riconosci" && schedaAttiva === "controlla") caricaControllo();
    } catch { sorveglia(); }
  }, 1500);
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-lavoro]");
  if (b) { b.disabled = true; avviaLavoro(b.dataset.lavoro); }
});
$("lf-ferma").addEventListener("click", async () => {
  try { disegnaLavoro(await invia("api/famiglia/lavoro/ferma")); } catch (ex) { mostraErrore($("esito-lavoro"), ex); }
});

// ------------------------------------------------------------------ schede (passi)
document.querySelectorAll("[data-scheda]").forEach((b) => b.addEventListener("click", () => apriScheda(b.dataset.scheda)));
function apriScheda(nome) {
  schedaAttiva = nome;
  document.querySelectorAll("[data-scheda]").forEach((b) => b.setAttribute("aria-selected", String(b.dataset.scheda === nome)));
  for (const s of ["persone", "chi", "controlla", "schede"]) $("s-" + s).hidden = s !== nome;
  try { history.replaceState(null, "", "#" + nome); } catch { /* niente */ }
  disegnaScheda(true);
}
function disegnaScheda(cambiata = false) {
  if (!S) return;
  if (schedaAttiva === "persone") { disegnaDomanda(); disegnaAlbero(); }
  else if (schedaAttiva === "chi") { if (cambiata || !gruppi) caricaGruppi(); else disegnaGruppo(); }
  else if (schedaAttiva === "controlla") { if (cambiata) caricaControllo(); }
  else if (schedaAttiva === "schede") disegnaSchede();
}

// ------------------------------------------------------------------ passo 1: domande guidate
function domandaApplicabile(k) {
  const i = S.albero.io;
  if (k === "io") return !i;
  if (!i) return false;
  if (k === "genitori_coniuge" || k === "fratelli_coniuge") return coniugiDi(i).length > 0;
  if (k === "nonni") return genitoriDi(i).length > 0 || coniugiDi(i).some((c) => genitoriDi(c).length > 0);
  return true;
}
function prossimaDomanda() {
  return DOMANDE.find((k) => !S.albero.domande[k] && domandaApplicabile(k));
}
function formPersona(pref, def = {}) {
  return `<div class="riga-form" data-form="${pref}">
    <label>${esc(T("Nome"))}<input class="nome" data-c="nome" maxlength="40" autocomplete="off" value="${esc(def.nome || "")}"></label>
    <label>${esc(T("Cognome"))}<input class="nome" data-c="cognome" maxlength="40" autocomplete="off" value="${esc(def.cognome || "")}"></label>
    ${def.sessoFisso ? `<input type="hidden" data-c="sesso" value="${def.sesso}">` : `<label>${esc(T("Sesso"))}<select data-c="sesso">
      <option value="">—</option><option value="M" ${def.sesso === "M" ? "selected" : ""}>${esc(T("maschio"))}</option>
      <option value="F" ${def.sesso === "F" ? "selected" : ""}>${esc(T("femmina"))}</option></select></label>`}
    <label>${esc(T("Nato/a (anno o data)"))}<input class="nato" data-c="nato" placeholder="1974 ${esc(T("o"))} 04/05/1974" maxlength="12" autocomplete="off"></label>
  </div>`;
}
function leggiForm(box, pref) {
  const f = box.querySelector(`[data-form="${pref}"]`);
  const v = (c) => (f.querySelector(`[data-c="${c}"]`)?.value || "").trim();
  return { nome: v("nome"), cognome: v("cognome"), sesso: v("sesso"), nato: v("nato") };
}
// aggiunge una persona alla bozza e ne restituisce l'id
function aggiungiA(bozza, dati) {
  const etichetta = [dati.nome, dati.cognome].filter(Boolean).join(" ");
  const id = nuovoId(etichetta, bozza);
  bozza.persone.push({ id, nome: dati.nome, cognome: dati.cognome, etichetta, sesso: dati.sesso || null,
                       nato_testo: dati.nato || "", parola: "", note: "" });
  return id;
}
function chipPersone(ids, vuoto = "") {
  const pp = ids.map(perId).filter(Boolean);
  if (!pp.length) return vuoto ? `<p class="tenue piccolo">${esc(vuoto)}</p>` : "";
  return `<div class="fatte">${pp.map((p) => `<button type="button" class="persona-chip" data-modifica="${esc(p.id)}">${avatar(p)}${esc(p.etichetta)}
    ${annoNascita(p) ? `<small>${esc(annoNascita(p))}</small>` : ""}</button>`).join("")}</div>`;
}
function testoDomanda(k) {
  const i = io(), c = i && perId(coniugiDi(i.id)[0]);
  const nc = c ? c.nome : "";
  return {
    io: [T("Iniziamo da te: come ti chiami?"), T("Le parentele nelle schede (figlio, moglie, suocera…) sono calcolate rispetto a te.")],
    coniuge: [T("Hai un marito, una moglie o un compagno o una compagna?"), T("Se non c'è, premi «Avanti».")],
    figli: [T("Hai figli? Aggiungili uno alla volta."), T("Con la data di nascita Labellula riconosce i bambini anche da piccoli e scrive l'età nelle schede.")],
    genitori: [T("Come si chiamano i tuoi genitori?"), T("Lascia vuoto chi non vuoi aggiungere.")],
    genitori_coniuge: [T("E i genitori di {n}?", { n: nc }), T("Nelle schede diventano «suocero» e «suocera».")],
    fratelli: [T("Hai fratelli o sorelle?"), T("Aggiungili uno alla volta; se non ne hai, premi «Avanti».")],
    fratelli_coniuge: [T("{n} ha fratelli o sorelle?", { n: nc }), T("Nelle schede diventano «cognato» e «cognata».")],
    nonni: [T("Vuoi aggiungere i nonni?"), T("Facoltativo. Se un nonno non compare mai nelle foto, segna «non compare nelle foto» nella sua scheda.")],
    altri: [T("Chi altro compare spesso nelle foto?"), T("Zii, cugini, nipoti, amici di famiglia: aggiungi chi vuoi ritrovare nella ricerca, poi premi «Ho finito».")],
  }[k];
}
function disegnaDomanda() {
  const box = $("domanda");
  const k = prossimaDomanda();
  if (!k) {
    if (!persone().length) { box.hidden = true; return; }
    box.hidden = false;
    box.innerHTML = `<p class="q">✓ ${esc(T("L'albero è pronto."))}</p>
      <p class="tenue">${esc(T("Puoi correggerlo quando vuoi. Prossimo passo: dimmi chi è nei gruppi di volti."))}</p>
      <div class="scelte"><button type="button" class="principale" id="vai-chi">${esc(T("Vai a «Chi è?»"))}</button></div>`;
    $("vai-chi").onclick = () => apriScheda("chi");
    return;
  }
  box.hidden = false;
  // il totale non cambia mentre si risponde: le domande sul coniuge spariscono solo se il coniuge non c'è
  const senzaConiuge = S.albero.domande.coniuge && !(S.albero.io && coniugiDi(S.albero.io).length);
  const applicabili = DOMANDE.filter((d) => !(senzaConiuge && d.endsWith("_coniuge")));
  const n = applicabili.indexOf(k) + 1;
  const [q, aiuto] = testoDomanda(k);
  const i = io();
  const coniuge = i && perId(coniugiDi(i.id)[0]);
  let corpo = "", pulsanti = "";
  const avanti = (testo = T("Avanti")) => `<button type="button" data-fine="fatto">${esc(testo)}</button>`;
  const salta = `<button type="button" class="link" data-fine="no">${esc(T("Salta questa domanda"))}</button>`;
  const sessoOpposto = i && i.sesso ? (i.sesso === "M" ? "F" : "M") : "";
  if (k === "io") {
    const scegli = persone().length ? `<p class="tenue piccolo">${esc(T("Sei già nell'albero? Scegli il tuo nome:"))}</p>` +
      `<div class="fatte">${persone().map((p) => `<button type="button" class="persona-chip" data-sono="${esc(p.id)}">${avatar(p)}${esc(p.etichetta)}</button>`).join("")}</div>` : "";
    corpo = formPersona("p") + scegli;
    pulsanti = `<button type="button" class="principale" data-azione="io">${esc(T("Avanti"))}</button>`;
  } else if (k === "coniuge") {
    const gia = coniugiDi(i.id);
    corpo = chipPersone(gia) + (gia.length ? "" : formPersona("p", { sesso: sessoOpposto }));
    pulsanti = (gia.length ? "" : `<button type="button" class="principale" data-azione="coniuge">${esc(T("Aggiungi"))}</button> `) + avanti(gia.length ? T("Avanti") : T("No, avanti"));
  } else if (k === "figli" || k === "fratelli" || k === "fratelli_coniuge") {
    const chi = k === "fratelli_coniuge" ? coniuge : i;
    const gia = k === "figli" ? figliDi(i.id) : fratelliDi(chi.id);
    const opz = k === "figli" ? coniugiDi(i.id).map(perId).filter(Boolean).map((c) =>
      `<label class="opz"><input type="checkbox" data-anche="${esc(c.id)}" checked> ${esc(T("figlio/a anche di {n}", { n: c.etichetta }))}</label>`).join("") : "";
    corpo = chipPersone(gia) + formPersona("p", { cognome: k === "figli" ? i.cognome : chi.cognome }) + opz;
    pulsanti = `<button type="button" class="principale" data-azione="${k}">${esc(T("Aggiungi"))}</button> ` +
      avanti(gia.length ? T("Ho finito") : T("No, avanti"));
  } else if (k === "genitori" || k === "genitori_coniuge") {
    const chi = k === "genitori" ? i : coniuge;
    const gia = genitoriDi(chi.id).map(perId).filter(Boolean);
    const haPadre = gia.some((p) => p.sesso === "M"), haMadre = gia.some((p) => p.sesso === "F");
    corpo = chipPersone(gia.map((p) => p.id)) +
      (haPadre ? "" : `<h3>${esc(T("Il padre"))}</h3>` + formPersona("padre", { sesso: "M", sessoFisso: true, cognome: chi.cognome })) +
      (haMadre ? "" : `<h3>${esc(T("La madre"))}</h3>` + formPersona("madre", { sesso: "F", sessoFisso: true }));
    pulsanti = (haPadre && haMadre) ? avanti() :
      `<button type="button" class="principale" data-azione="${k}">${esc(T("Salva e vai avanti"))}</button> ` + avanti(T("Non li aggiungo"));
  } else if (k === "nonni") {
    const gen = [...genitoriDi(i.id), ...(coniuge ? genitoriDi(coniuge.id) : [])].map(perId).filter(Boolean);
    const gia = gen.flatMap((g) => genitoriDi(g.id));
    corpo = chipPersone([...new Set(gia)]) + formPersona("p") +
      `<div class="riga-form"><label>${esc(T("È il padre o la madre di"))}<select data-c="di">${gen.map((g) =>
        `<option value="${esc(g.id)}">${esc(g.etichetta)} (${esc(parentela(g))})</option>`).join("")}</select></label></div>`;
    pulsanti = `<button type="button" class="principale" data-azione="nonni">${esc(T("Aggiungi"))}</button> ` + avanti(T("Ho finito"));
  } else if (k === "altri") {
    corpo = formPersona("p") + `<div class="riga-form"><label>${esc(T("È"))}<select data-c="rel">${opzioniRelazione()}</select></label>
      <label>${esc(T("di"))}<select data-c="di">${opzioniPersone()}</select></label></div>`;
    pulsanti = `<button type="button" class="principale" data-azione="altri">${esc(T("Aggiungi"))}</button> ` + avanti(T("Ho finito"));
  }
  box.innerHTML = `<div class="passo">${esc(T("Domanda {n} di {t}", { n, t: applicabili.length }))}</div>
    <p class="q">${esc(q)}</p><p class="tenue piccolo">${esc(aiuto)}</p>${corpo}
    <div id="domanda-errore"></div>
    <div class="scelte">${pulsanti}<span class="spazio"></span>${k === "io" ? "" : salta}</div>`;
  const primo = box.querySelector('input[data-c="nome"]');
  if (primo && document.activeElement?.closest?.("#domanda")) primo.focus();
  box.querySelectorAll("[data-fine]").forEach((b) => b.onclick = () => chiudiDomanda(k, b.dataset.fine));
  box.querySelectorAll("[data-azione]").forEach((b) => b.onclick = () => rispondi(k, box, b));
  box.querySelectorAll("[data-sono]").forEach((b) => b.onclick = async () => {
    const bz = copiaAlbero(); bz.io = b.dataset.sono; bz.domande.io = "fatto";
    try { await salvaAlbero(bz); } catch (ex) { mostraErrore($("domanda-errore"), ex); }
  });
  box.querySelectorAll("input").forEach((inp) => inp.addEventListener("keydown", (e) => {
    if (e.key === "Enter") { e.preventDefault(); box.querySelector("[data-azione]")?.click(); }
  }));
}
async function chiudiDomanda(k, valore) {
  const bz = copiaAlbero();
  bz.domande[k] = valore;
  try { await salvaAlbero(bz); } catch (ex) { mostraErrore($("domanda-errore"), ex); }
}
async function rispondi(k, box, bottone) {
  const err = $("domanda-errore");
  const bz = copiaAlbero();
  const i = S.albero.io;
  const coniuge = i && coniugiDi(i)[0];
  const lega = (tipo, a, b) => bz.legami.push(tipo === "genitore" ? { tipo, genitore: a, figlio: b } : { tipo, a, b });
  const richiedi = (d) => { if (!d.nome) throw new Error(T("Scrivi almeno il nome.")); return d; };
  try {
    if (k === "io") {
      const id = aggiungiA(bz, richiedi(leggiForm(box, "p")));
      bz.io = id; bz.domande.io = "fatto";
    } else if (k === "coniuge") {
      lega("unione", i, aggiungiA(bz, richiedi(leggiForm(box, "p"))));
      bz.domande.coniuge = "fatto";
    } else if (k === "figli") {
      const d = richiedi(leggiForm(box, "p"));
      const id = aggiungiA(bz, d);
      lega("genitore", i, id);
      box.querySelectorAll("[data-anche]:checked").forEach((c) => lega("genitore", c.dataset.anche, id));
    } else if (k === "fratelli" || k === "fratelli_coniuge") {
      const chi = k === "fratelli" ? i : coniuge;
      const id = aggiungiA(bz, richiedi(leggiForm(box, "p")));
      const gen = genitoriDi(chi);
      if (gen.length) gen.forEach((g) => lega("genitore", g, id)); else lega("fratelli", chi, id);
    } else if (k === "genitori" || k === "genitori_coniuge") {
      const chi = k === "genitori" ? i : coniuge;
      const nuovi = [];
      for (const pref of ["padre", "madre"]) {
        if (!box.querySelector(`[data-form="${pref}"]`)) continue;
        const d = leggiForm(box, pref);
        if (!d.nome) continue;
        const id = aggiungiA(bz, d);
        lega("genitore", id, chi);
        nuovi.push(id);
      }
      if (!nuovi.length) throw new Error(T("Scrivi almeno un nome, oppure premi «Non li aggiungo»."));
      // i genitori già presenti e quelli nuovi: la coppia e i fratelli già inseriti
      const tutti = [...new Set([...genitoriDi(chi), ...nuovi])];
      if (tutti.length === 2 && !coniugiDi(tutti[0]).includes(tutti[1])) lega("unione", tutti[0], tutti[1]);
      for (const f of fratelliDi(chi)) {
        if (S.albero.legami.some((l) => l.tipo === "fratelli" && [l.a, l.b].includes(f) && [l.a, l.b].includes(chi))) {
          nuovi.forEach((g) => lega("genitore", g, f));
          bz.legami = bz.legami.filter((l) => !(l.tipo === "fratelli" && [l.a, l.b].includes(f) && [l.a, l.b].includes(chi)));
        }
      }
      bz.domande[k] = "fatto";
    } else if (k === "nonni") {
      const di = box.querySelector('[data-c="di"]').value;
      const id = aggiungiA(bz, richiedi(leggiForm(box, "p")));
      lega("genitore", id, di);
    } else if (k === "altri") {
      const d = richiedi(leggiForm(box, "p"));
      const rel = box.querySelector('[data-c="rel"]').value, di = box.querySelector('[data-c="di"]').value;
      if (!di) throw new Error(T("Scegli la persona a cui è legato."));
      aggiungiLegame(bz, rel, aggiungiA(bz, d), di);
    }
    bottone.disabled = true;
    await salvaAlbero(bz);
    const n = $("domanda").querySelector('input[data-c="nome"]');
    if (n) n.focus();
  } catch (ex) { mostraErrore(err, ex); bottone.disabled = false; }
}

// ------------------------------------------------------------------ relazioni (domanda «altri» e scheda persona)
const RELAZIONI = [["genitore", "padre o madre"], ["figlio", "figlio o figlia"], ["coniuge", "marito, moglie o compagno/a"],
                   ["fratello", "fratello o sorella"], ["amico", "amico o amica"]];
function opzioniRelazione() { return RELAZIONI.map(([v, t]) => `<option value="${v}">${esc(T(t))}</option>`).join(""); }
function opzioniPersone(salvo = "") {
  return persone().filter((p) => p.id !== salvo).map((p) =>
    `<option value="${esc(p.id)}">${esc(p.etichetta)}${parentela(p) ? ` (${esc(parentela(p))})` : ""}</option>`).join("");
}
function aggiungiLegame(bz, rel, chi, di) {
  if (chi === di) throw new Error(T("Una persona non può essere legata a sé stessa."));
  const l = { genitore: { tipo: "genitore", genitore: chi, figlio: di }, figlio: { tipo: "genitore", genitore: di, figlio: chi },
              coniuge: { tipo: "unione", a: chi, b: di }, fratello: { tipo: "fratelli", a: chi, b: di },
              amico: { tipo: "amicizia", a: chi, b: di } }[rel];
  if (!l) throw new Error("legame?");
  bz.legami.push(l);
}
function descriviLegame(l, id) {
  const altro = perId(l.tipo === "genitore" ? (l.genitore === id ? l.figlio : l.genitore) : (l.a === id ? l.b : l.a));
  const n = altro ? altro.etichetta : "?";
  const sx = (perId(id) || {}).sesso;                       // «madre di», «figlia di»… quando il sesso è noto
  const forma = (m, f, x) => T(sx === "M" ? m : sx === "F" ? f : x, { n });
  if (l.tipo === "genitore") return l.genitore === id ? forma("padre di {n}", "madre di {n}", "genitore di {n}")
                                                      : forma("figlio di {n}", "figlia di {n}", "figlio/a di {n}");
  if (l.tipo === "unione") return forma("marito o compagno di {n}", "moglie o compagna di {n}", "coniuge di {n}");
  if (l.tipo === "fratelli") return forma("fratello di {n}", "sorella di {n}", "fratello/sorella di {n}");
  return forma("amico di {n}", "amica di {n}", "amico/a di {n}");
}

// ------------------------------------------------------------------ volti confermati: rivederli e togliere quelli sbagliati
async function mostraConfermati(el, persona, contatore) {
  el.innerHTML = `<p class="tenue piccolo">${esc(T("Carico i volti…"))}</p>`;
  try {
    const r = await api("api/famiglia/confermati", { persona, n: 120 });
    let totale = r.totale;
    const scrivi = () => { if (contatore) contatore.textContent = `(${totale})`; };
    scrivi();
    el.innerHTML = r.volti.map((v) => `<button type="button" class="volto" data-togli-volto="${v.volto}"
        title="${esc(T("Fai clic per togliere la conferma"))}"><img src="api/famiglia/volto?id=${v.volto}" alt="" loading="lazy">
        <div class="info">${esc((v.data || "").slice(0, 4))} ${esc(v.cartella)}</div></button>`).join("") +
      (r.totale > r.volti.length ? `<p class="tenue piccolo">${esc(T("…e altri {n}, più vecchi.", { n: r.totale - r.volti.length }))}</p>` : "");
    el.querySelectorAll("[data-togli-volto]").forEach((b) => b.onclick = async () => {
      b.disabled = true;
      try {
        await invia("api/famiglia/conferma", { volti: [Number(b.dataset.togliVolto)], persona: "" });
        b.remove();
        totale--; scrivi();
        S.conferme[persona] = totale;
        disegnaRiquadro();
      } catch (ex) { b.disabled = false; alert(ex.message || ex); }
    });
  } catch (ex) { mostraErrore(el, ex); }
}

// ------------------------------------------------------------------ scheda di una persona (dialogo)
let bozzaDialogo = null, idDialogo = null, dopoDialogo = null;
function apriPersona(id, dopo = null) {
  bozzaDialogo = copiaAlbero();
  idDialogo = id;
  dopoDialogo = dopo;
  const p = id ? bozzaDialogo.persone.find((x) => x.id === id) : { nome: "", cognome: "", etichetta: "", sesso: null, parola: "", note: "" };
  $("d-persona-t").textContent = id ? p.etichetta : T("Persona nuova");
  $("p-nome").value = p.nome || ""; $("p-cognome").value = p.cognome || ""; $("p-sesso").value = p.sesso || "";
  $("p-nato").value = natoTesto(p); $("p-etichetta").value = p.etichetta || ""; $("p-parola").value = p.parola || "";
  const note = p.note || "";
  $("p-nessuna").checked = note.includes("nessuna foto");
  $("p-note").value = note.replace(/;?\s*nessuna foto/, "").trim();
  $("p-etichetta").dataset.auto = String(!id || p.etichetta === [p.nome, p.cognome].filter(Boolean).join(" "));
  $("p-elimina").hidden = !id;
  $("p-sono-io").hidden = !id || id === S.albero.io;
  $("p-errore").hidden = true;
  $("p-rel").innerHTML = opzioniRelazione();
  $("p-altro").innerHTML = opzioniPersone(id || "");
  $("p-legami-box").hidden = !persone().filter((x) => x.id !== id).length;
  disegnaLegamiDialogo();
  const nConf = id ? (S.conferme[p.etichetta] || 0) : 0;
  $("p-volti-box").hidden = !nConf;
  $("p-volti").innerHTML = "";
  if (nConf) mostraConfermati($("p-volti"), p.etichetta, $("p-volti-n"));
  $("d-persona").showModal();
  $("p-nome").focus();
}
function disegnaLegamiDialogo() {
  const id = idDialogo;
  const ll = id ? bozzaDialogo.legami.map((l, k) => [l, k]).filter(([l]) => [l.genitore, l.figlio, l.a, l.b].includes(id)) : [];
  const vecchio = S.albero;
  S.albero = bozzaDialogo;          // descriviLegame legge i nomi dalla bozza
  $("p-legami").innerHTML = ll.length ? ll.map(([l, k]) => `<li>${esc(descriviLegame(l, id))}
      <button type="button" class="link" data-togli="${k}" title="${esc(T("Togli questo legame"))}">✕</button></li>`).join("")
    : (bozzaDialogo._nuovi || []).map((x) => `<li>${esc(x.testo)} <button type="button" class="link" data-togli-nuovo="${esc(x.k)}">✕</button></li>`).join("")
      || `<li class="tenue piccolo">${esc(T("Nessun legame: aggiungine uno qui sotto."))}</li>`;
  S.albero = vecchio;
}
for (const c of ["p-nome", "p-cognome"]) $(c).addEventListener("input", () => {
  if ($("p-etichetta").dataset.auto === "true")
    $("p-etichetta").value = [$("p-nome").value.trim(), $("p-cognome").value.trim()].filter(Boolean).join(" ");
});
$("p-etichetta").addEventListener("input", () => { $("p-etichetta").dataset.auto = "false"; });
$("p-legami").addEventListener("click", (e) => {
  const b = e.target.closest("[data-togli]");
  if (b) { bozzaDialogo.legami.splice(Number(b.dataset.togli), 1); disegnaLegamiDialogo(); }
  const n = e.target.closest("[data-togli-nuovo]");
  if (n) { bozzaDialogo._nuovi = bozzaDialogo._nuovi.filter((x) => String(x.k) !== n.dataset.togliNuovo); disegnaLegamiDialogo(); }
});
$("p-aggiungi-legame").addEventListener("click", () => {
  const rel = $("p-rel").value, di = $("p-altro").value;
  if (!di) return;
  if (idDialogo) {
    try { aggiungiLegame(bozzaDialogo, rel, idDialogo, di); } catch (ex) { return erroreDialogo(ex); }
  } else {                          // persona nuova: i legami si applicano quando si salva (l'id ancora non c'è)
    bozzaDialogo._nuovi = bozzaDialogo._nuovi || [];
    const t = $("p-rel").selectedOptions[0].textContent + " " + T("di") + " " + $("p-altro").selectedOptions[0].textContent;
    bozzaDialogo._nuovi.push({ rel, di, testo: t, k: Date.now() });
  }
  disegnaLegamiDialogo();
});
function erroreDialogo(ex) { $("p-errore").hidden = false; $("p-errore").textContent = ex.message || ex; }
$("p-annulla").addEventListener("click", () => $("d-persona").close());
$("d-persona").addEventListener("close", () => { if (S) disegnaScheda(); });
$("p-sono-io").addEventListener("click", () => {
  bozzaDialogo.io = idDialogo;
  $("p-sono-io").hidden = true;
  $("p-errore").hidden = false;
  $("p-errore").textContent = T("Le parentele saranno calcolate rispetto a questa persona quando premi «Salva».");
});
$("p-elimina").addEventListener("click", async () => {
  const p = bozzaDialogo.persone.find((x) => x.id === idDialogo);
  const n = S.conferme[p.etichetta] || 0;
  const msg = T("Eliminare {n} dall'albero?", { n: p.etichetta }) +
    (n ? "\n" + T("Anche i suoi {c} volti confermati torneranno senza nome.", { c: n }) : "");
  if (!confirm(msg)) return;
  bozzaDialogo.persone = bozzaDialogo.persone.filter((x) => x.id !== idDialogo);
  bozzaDialogo.legami = bozzaDialogo.legami.filter((l) => ![l.genitore, l.figlio, l.a, l.b].includes(idDialogo));
  if (bozzaDialogo.io === idDialogo) bozzaDialogo.io = null;
  try { await salvaAlbero(bozzaDialogo); $("d-persona").close(); } catch (ex) { erroreDialogo(ex); }
});
$("p-salva").addEventListener("click", async () => {
  const nome = $("p-nome").value.trim(), cognome = $("p-cognome").value.trim();
  if (!nome) return erroreDialogo(new Error(T("Scrivi almeno il nome.")));
  const etichetta = $("p-etichetta").value.trim() || [nome, cognome].join(" ").trim();
  // si lavora su una copia: se il server rifiuta (nome doppio, data sbagliata) la bozza resta com'era
  const bz = JSON.parse(JSON.stringify(bozzaDialogo));
  let p;
  if (idDialogo) p = bz.persone.find((x) => x.id === idDialogo);
  else {
    p = { id: nuovoId(etichetta, bz) };
    bz.persone.push(p);
  }
  const note = [$("p-note").value.trim(), $("p-nessuna").checked ? "nessuna foto" : ""].filter(Boolean).join("; ");
  Object.assign(p, { nome, cognome, etichetta, sesso: $("p-sesso").value || null, nato_testo: $("p-nato").value.trim(),
                     parola: $("p-parola").value.trim(), note });
  $("p-salva").disabled = true;
  try {
    for (const x of bz._nuovi || []) aggiungiLegame(bz, x.rel, p.id, x.di);
    delete bz._nuovi;
    await salvaAlbero(bz);
    $("d-persona").close();
    if (dopoDialogo) dopoDialogo(perId(p.id) || persone().find((x) => x.etichetta === etichetta));
  } catch (ex) { erroreDialogo(ex); } finally { $("p-salva").disabled = false; }
});
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-modifica]");
  if (b) apriPersona(b.dataset.modifica);
});
$("b-aggiungi").addEventListener("click", () => apriPersona(null));
$("b-rivedi").addEventListener("click", async () => {
  const bz = copiaAlbero();
  bz.domande = {};
  try { await salvaAlbero(bz); $("domanda").scrollIntoView({ behavior: "smooth" }); } catch (ex) { mostraErrore($("albero"), ex); }
});

// ------------------------------------------------------------------ disegno dell'albero per generazioni
function generazioni() {
  const gen = new Map();
  const partenza = S.albero.io || persone()[0]?.id;
  if (!partenza) return gen;
  gen.set(partenza, 0);
  const coda = [partenza];
  while (coda.length) {
    const id = coda.shift(), g = gen.get(id);
    const vicini = [...genitoriDi(id).map((x) => [x, g - 1]), ...figliDi(id).map((x) => [x, g + 1]),
                    ...legami().filter((l) => (l.tipo === "unione" || l.tipo === "fratelli") && (l.a === id || l.b === id))
                      .map((l) => [l.a === id ? l.b : l.a, g])];
    for (const [x, gx] of vicini) if (!gen.has(x)) { gen.set(x, gx); coda.push(x); }
  }
  return gen;
}
const NOMI_GEN = { "-3": "Bisnonni", "-2": "Nonni", "-1": "Genitori, zii e suoceri", "0": "La tua generazione",
                   "1": "Figli e nipoti", "2": "Nipoti, figli dei figli", "3": "Pronipoti" };
function cartaPersona(p) {
  const c = S.conferme[p.etichetta] || 0, f = (S.riconosciuti || {})[p.etichetta] || 0;
  const r = parentela(p);
  const dett = [annoNascita(p), f ? T("{n} foto", { n: f.toLocaleString(LOCALE) }) : (c ? T("{n} volti", { n: c }) : "")].filter(Boolean).join(" · ");
  return `<button type="button" class="persona ${p.id === S.albero.io ? "io" : ""}" data-modifica="${esc(p.id)}"
    aria-label="${esc(p.etichetta + (r ? " (" + r + ")" : ""))}">${avatar(p)}<div class="n">${esc(p.etichetta)}</div>
    ${r ? `<div class="r">${esc(r)}</div>` : ""}${dett ? `<div class="d">${esc(dett)}</div>` : ""}</button>`;
}
// vista: «grafico» (albero con le linee dei legami) o «elenco» (carte per generazione)
const CHIAVE_VISTA = "labellula.famiglia.vista";
let vistaAlbero = (() => { try { return localStorage.getItem(CHIAVE_VISTA) || "grafico"; } catch { return "grafico"; } })();
let zoomAlbero = 1;
function disegnaAlbero() {
  const el = $("albero");
  document.querySelectorAll("[data-vista]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.vista === vistaAlbero)));
  $("zoom-albero").hidden = vistaAlbero !== "grafico";
  if (!persone().length) {
    el.innerHTML = `<p class="tenue">${esc(T("L'albero è vuoto: rispondi alle domande qui sopra."))}</p>`;
    return;
  }
  if (vistaAlbero === "grafico") disegnaGrafico(el);
  else el.innerHTML = righeElenco();
}
document.querySelectorAll("[data-vista]").forEach((b) => b.addEventListener("click", () => {
  vistaAlbero = b.dataset.vista;
  try { localStorage.setItem(CHIAVE_VISTA, vistaAlbero); } catch { /* niente */ }
  disegnaAlbero();
}));
function cambiaZoom(f) {
  const tela = document.querySelector("#albero .albero-tela"), svg = tela && tela.querySelector("svg");
  if (!svg) return;
  // tiene fermo il centro della parte visibile
  const cx = (tela.scrollLeft + tela.clientWidth / 2) / zoomAlbero, cy = (tela.scrollTop + tela.clientHeight / 2) / zoomAlbero;
  zoomAlbero = Math.min(2, Math.max(0.3, zoomAlbero * f));
  svg.setAttribute("width", Math.round(+svg.dataset.w * zoomAlbero));
  svg.setAttribute("height", Math.round(+svg.dataset.h * zoomAlbero));
  tela.scrollLeft = cx * zoomAlbero - tela.clientWidth / 2;
  tela.scrollTop = cy * zoomAlbero - tela.clientHeight / 2;
}
$("b-zoom-meno").addEventListener("click", () => cambiaZoom(1 / 1.25));
$("b-zoom-piu").addEventListener("click", () => cambiaZoom(1.25));
// le carte dell'albero grafico si aprono anche da tastiera
document.addEventListener("keydown", (e) => {
  const g = e.target.closest && e.target.closest(".g-carta[data-modifica]");
  if (g && (e.key === "Enter" || e.key === " ")) { e.preventDefault(); apriPersona(g.dataset.modifica); }
});

function taglia(s, n) { return s.length > n ? s.slice(0, n - 1) + "…" : s; }
function disegnaGrafico(el) {
  const W = 136, H = 172, GX = 22, GY = 64;
  const gen = generazioni();
  const ids = [...gen.keys()].filter((id) => perId(id));
  const par = {}, fig = {}, con = {};
  for (const id of ids) {
    par[id] = genitoriDi(id).filter((x) => gen.has(x));
    fig[id] = figliDi(id).filter((x) => gen.has(x));
    con[id] = coniugiDi(id).filter((x) => gen.has(x) && gen.get(x) === gen.get(id));
  }
  const livelli = new Map();
  for (const id of ids) { const g = gen.get(id); if (!livelli.has(g)) livelli.set(g, []); livelli.get(g).push(id); }
  const gs = [...livelli.keys()].sort((a, b) => a - b);
  const media = (v) => v.reduce((s, z) => s + z, 0) / v.length;
  const nato = (id) => perId(id).nato || "9999";
  const x = {};
  // dall'alto: ognuno sotto la media dei genitori (o dei suoceri), il coniuge accanto
  for (const g of gs) {
    const L = livelli.get(g);
    // i fratelli sotto i loro genitori, in ordine di nascita; chi ha sposato qualcuno di un'altra famiglia va sul
    // lato verso quella famiglia, così la coppia resta vicina; chi non ha genitori nell'albero (generi, nuore,
    // cognati) va accanto al coniuge
    const chiave = (id) => {
      const pp = par[id].filter((p) => x[p] !== undefined);
      return pp.length ? media(pp.map((p) => x[p])) : null;
    };
    const k = Object.fromEntries(L.map((id) => [id, chiave(id)]));
    // senza genitori nell'albero: fratelli dichiarati e coniugi, anch'essi senza genitori
    const fra = (id) => legami().filter((l) => l.tipo === "fratelli" && (l.a === id || l.b === id))
      .map((l) => (l.a === id ? l.b : l.a)).filter((f) => L.includes(f) && k[f] === null);
    const vicini = (id) => [...fra(id), ...con[id].filter((c) => k[c] === null)];
    // «ancorati»: senza genitori, ma legati (come coniugi o fratelli) a qualcuno che ha i genitori nell'albero
    const coda = L.filter((id) => k[id] === null && con[id].some((c) => k[c] !== null));
    const ancorati = new Set(coda);
    while (coda.length) for (const f of vicini(coda.shift())) if (!ancorati.has(f)) { ancorati.add(f); coda.push(f); }
    const blocco = (a, visti) => {
      if (visti.has(a)) return [];
      visti.add(a);
      const out = [a];
      for (const c of con[a]) if (k[c] === null && !visti.has(c)) { visti.add(c); out.push(c); }
      for (const f of fra(a)) out.push(...blocco(f, visti));
      return out;
    };
    const gruppi = new Map();
    for (const id of L) {
      if (ancorati.has(id)) continue;
      const kk = k[id] === null ? 1e6 : k[id];
      if (!gruppi.has(kk)) gruppi.set(kk, []);
      gruppi.get(kk).push(id);
    }
    // ordine delle famiglie da sinistra a destra; due famiglie unite da un matrimonio stanno una accanto all'altra
    const resto = [...gruppi.keys()].sort((a, b) => a - b), seq = [];
    while (resto.length) {
      let cur = resto.shift();
      seq.push(cur);
      for (;;) {
        const sp = gruppi.get(cur).flatMap((id) => con[id]).map((c) => k[c]).filter((z) => z !== null && resto.includes(z));
        if (!sp.length) break;
        cur = Math.min(...sp);
        resto.splice(resto.indexOf(cur), 1);
        seq.push(cur);
      }
    }
    const lato = (id, kk) => {
      const kc = con[id].map((c) => k[c]).filter((z) => z !== null && seq.includes(z));
      return kc.length ? Math.sign(seq.indexOf(kc[0]) - seq.indexOf(kk)) : 0;
    };
    const ord = [];
    for (const kk of seq) {
      const G = gruppi.get(kk).sort((a, b) => lato(a, kk) - lato(b, kk) || nato(a).localeCompare(nato(b)));
      G.forEach((id, i) => {
        if (ord.includes(id)) return;
        const visti = new Set([id, ...ord]);
        const extra = con[id].filter((c) => k[c] === null).flatMap((c) => blocco(c, visti));
        // il coniuge acquisito (con i suoi fratelli) sul lato esterno: a sinistra del primo fratello, a destra degli altri
        if (extra.length && i === 0 && G.length > 1) ord.push(...extra.reverse(), id);
        else ord.push(id, ...extra);
      });
    }
    for (const id of L) if (!ord.includes(id)) ord.push(id);
    livelli.set(g, ord);
    ord.forEach((id, i) => { x[id] = i * (W + GX); });
  }
  // dal basso, più passate: i genitori centrati sopra i figli, senza sovrapporsi
  for (let it = 0; it < 3; it++) {
    for (const g of [...gs].reverse()) {
      const L = livelli.get(g);
      for (const id of L) {
        const ff = fig[id].filter((f) => x[f] !== undefined);
        if (!ff.length) continue;
        const m = media(ff.map((f) => x[f]));
        const c = con[id].find((z) => fig[z].some((f) => ff.includes(f)));
        x[id] = c ? (L.indexOf(c) < L.indexOf(id) ? m + (W + GX) / 2 : m - (W + GX) / 2) : m;
      }
      let ultimo = -1e9;
      L.slice().sort((a, b) => x[a] - x[b] || L.indexOf(a) - L.indexOf(b)).forEach((id) => {
        if (x[id] < ultimo + W + GX) x[id] = ultimo + W + GX;
        ultimo = x[id];
      });
    }
  }
  const minx = Math.min(...Object.values(x));
  Object.keys(x).forEach((id) => { x[id] -= minx - 20; });
  const y = (id) => (gen.get(id) - gs[0]) * (H + GY) + 20;
  const larg = Math.max(...Object.values(x)) + W + 20, alt = gs.length * (H + GY) - GY + 40;
  let s = `<svg data-w="${larg}" data-h="${alt}" width="${Math.round(larg * zoomAlbero)}" height="${Math.round(alt * zoomAlbero)}"
    viewBox="0 0 ${larg} ${alt}" role="group" aria-label="${esc(T("Albero di famiglia"))}">`;
  // linee: la coppia, poi dalla coppia (o dal genitore) a ogni figlio
  const fatte = new Set();
  for (const id of ids) for (const c of con[id]) {
    const k = [id, c].sort().join("|");
    if (fatte.has(k)) continue;
    fatte.add(k);
    const a = Math.min(x[id], x[c]), b = Math.max(x[id], x[c]);
    s += `<line class="g-unione" x1="${a + W}" y1="${y(id) + H / 2}" x2="${b}" y2="${y(id) + H / 2}"/>`;
  }
  // fratelli senza genitori comuni nell'albero: una staffa sopra le due carte
  for (const l of legami()) {
    if (l.tipo !== "fratelli" || x[l.a] === undefined || x[l.b] === undefined || gen.get(l.a) !== gen.get(l.b)) continue;
    if (par[l.a].some((p) => par[l.b].includes(p))) continue;
    const a = Math.min(x[l.a], x[l.b]) + W / 2, b = Math.max(x[l.a], x[l.b]) + W / 2, yy = y(l.a);
    s += `<path class="g-linea" d="M${a} ${yy} V${yy - 14} H${b} V${yy}"/>`;
  }
  for (const f of ids) {
    const pp = par[f];
    if (!pp.length) continue;
    const coppia = pp.length > 1 && con[pp[0]].includes(pp[1]);
    const px = media(pp.map((p) => x[p] + W / 2)), py = y(pp[0]) + (coppia ? H / 2 : H);
    const cx = x[f] + W / 2, cy = y(f), my = cy - GY / 2;
    const dub = legami().some((l) => l.tipo === "genitore" && l.figlio === f && pp.includes(l.genitore) && l.certo === false);
    s += `<path class="g-linea${dub ? " dub" : ""}" d="M${px} ${py} V${my} H${cx} V${cy}"/>`;
  }
  ids.forEach((id, i) => {
    const p = perId(id), r = parentela(p), v = S.avatar[p.etichetta];
    const c = S.conferme[p.etichetta] || 0, f = (S.riconosciuti || {})[p.etichetta] || 0;
    const anni = annoNascita(p) + (p.vivo === false && p.morto ? (annoNascita(p) ? "–" : "† ") + p.morto.slice(0, 4) : "");
    const dett = [anni, f ? T("{n} foto", { n: f.toLocaleString(LOCALE) }) : (c ? T("{n} volti", { n: c }) : "")].filter(Boolean).join(" · ");
    const nome = p.nome || p.etichetta, resto = (p.etichetta.startsWith(nome) ? p.etichetta.slice(nome.length).trim() : p.cognome) || "";
    const cls = ["g-carta", p.vivo === false ? "morto" : "", c || f ? "" : "senza", id === S.albero.io ? "io" : ""].filter(Boolean).join(" ");
    s += `<g class="${cls}" data-modifica="${esc(id)}" tabindex="0" role="button" transform="translate(${x[id]},${y(id)})"
      aria-label="${esc(p.etichetta + (r ? " (" + r + ")" : ""))}"><title>${esc(p.etichetta + (r ? " — " + r : ""))}</title>
      <rect width="${W}" height="${H}" rx="10"/>` +
      (v ? `<clipPath id="gc${i}"><circle cx="${W / 2}" cy="50" r="40"/></clipPath><image href="api/famiglia/volto?id=${v}&amp;stile=primo_piano"
             x="${W / 2 - 40}" y="10" width="80" height="80" preserveAspectRatio="xMidYMid slice" clip-path="url(#gc${i})"/>`
         : `<circle class="vuoto" cx="${W / 2}" cy="50" r="40"/><text class="ini" x="${W / 2}" y="59">${iniziale(p)}</text>`) +
      `<text class="n" x="${W / 2}" y="108">${esc(taglia(nome, 17))}${p.vivo === false ? " †" : ""}</text>` +
      `<text x="${W / 2}" y="123">${esc(taglia(resto, 20))}</text>` +
      (r ? `<text class="r" x="${W / 2}" y="140">${esc(taglia(r, 22))}</text>` : "") +
      `<text class="d" x="${W / 2}" y="${r ? 157 : 140}">${esc(dett)}</text></g>`;
  });
  s += "</svg>";
  const fuori = righeElenco(true);
  el.innerHTML = `<p class="legenda-albero">${esc(T("{n} persone in {g} generazioni", { n: ids.length, g: gs.length }))} · ${esc(T("linea colorata: coppia · bordo tratteggiato: nessun volto confermato · sfondo grigio: non più in vita"))}</p>
    <div class="albero-tela">${s}</div>${fuori ? `<div style="margin-top:12px">${fuori}</div>` : ""}`;
  // la prima volta mette al centro «io»
  const tela = el.querySelector(".albero-tela"), centro = S.albero.io && x[S.albero.io] !== undefined ? S.albero.io : ids[0];
  if (centro) {
    tela.scrollLeft = (x[centro] + W / 2) * zoomAlbero - tela.clientWidth / 2;
    tela.scrollTop = (y(centro) + H / 2) * zoomAlbero - tela.clientHeight / 2;
  }
}

// carte per generazione; con soloFuori, solo amici e persone non collegate (sotto l'albero grafico)
function righeElenco(soloFuori = false) {
  const gen = generazioni();
  const righe = new Map();
  for (const p of persone()) {
    const amico = !gen.has(p.id) && legami().some((l) => l.tipo === "amicizia" && (l.a === p.id || l.b === p.id));
    const k = gen.has(p.id) ? String(gen.get(p.id)) : (amico ? "amici" : "altri");
    if (soloFuori && gen.has(p.id)) continue;
    if (!righe.has(k)) righe.set(k, []);
    righe.get(k).push(p);
  }
  const ordine = [...righe.keys()].sort((a, b) => (isNaN(a) ? 99 : +a) - (isNaN(b) ? 99 : +b) || (a === "altri") - (b === "altri"));
  return ordine.map((k) => {
    const pp = righe.get(k).sort((a, b) => (a.nato || "9999").localeCompare(b.nato || "9999"));
    const fatti = new Set(), blocchi = [];
    // io per primo nella sua generazione, poi in ordine di nascita; le coppie vicine
    pp.sort((a, b) => (b.id === S.albero.io) - (a.id === S.albero.io));
    for (const p of pp) {
      if (fatti.has(p.id)) continue;
      fatti.add(p.id);
      const cc = coniugiDi(p.id).map(perId).filter((c) => c && !fatti.has(c.id) && pp.includes(c));
      cc.forEach((c) => fatti.add(c.id));
      blocchi.push(cc.length ? `<div class="coppia">${[p, ...cc].map(cartaPersona).join("")}</div>` : cartaPersona(p));
    }
    const titolo = k === "amici" ? T("Amici di famiglia") : k === "altri" ? T("Non collegati all'albero") :
      T(NOMI_GEN[k] || "Generazione {g}", { g: k });
    return `<div class="generazione"><b>${esc(titolo)}</b><div class="gen-persone">${blocchi.join("")}</div></div>`;
  }).join("");
}

// ------------------------------------------------------------------ passo 2: «Chi è?»
let gruppi = null, gruppoN = 0, esclusi = new Set();
const CHIAVE_SALTATI = "labellula.famiglia.saltati";
function saltati() { try { return new Set(JSON.parse(localStorage.getItem(CHIAVE_SALTATI) || "[]")); } catch { return new Set(); } }
function salvaSaltati(s) { try { localStorage.setItem(CHIAVE_SALTATI, JSON.stringify([...s].slice(-50000))); } catch { /* niente */ } }
function sovrapposto(g, insieme) { return g.membri.filter((m) => insieme.has(m)).length > g.membri.length * 0.4; }
function disegnaAltro() {
  const n = S.conferme[ESTRANEI] || 0;
  $("altro-box").hidden = !n;
  $("altro-n").textContent = `(${n})`;
}
$("altro-mostra").addEventListener("click", () => {
  $("altro-mostra").hidden = true;
  mostraConfermati($("altro-volti"), ESTRANEI, $("altro-n"));
});
async function caricaGruppi() {
  const el = $("gruppo");
  disegnaAltro();
  if (!S.volti) { el.innerHTML = `<p class="avviso">${esc(T("Prima Labellula deve cercare i volti nelle foto: usa il pulsante nel riquadro in alto."))}</p>`; return; }
  el.innerHTML = `<p class="tenue">${esc(T("Cerco i gruppi di volti…"))}</p>`;
  try {
    const sal = saltati();
    gruppi = (await api("api/famiglia/gruppi", { n: 40 })).gruppi.filter((g) => !sovrapposto(g, sal));
    gruppoN = 0; esclusi = new Set();
    disegnaGruppo();
  } catch (ex) { mostraErrore(el, ex); }
}
function disegnaGruppo() {
  const el = $("gruppo");
  if (!gruppi) return;
  if (gruppoN >= gruppi.length) {
    el.innerHTML = `<p class="ok">✓ ${esc(T("Nessun altro gruppo di volti senza nome."))}</p>
      <p class="tenue">${esc(T("Le persone che compaiono più spesso hanno già un nome. Prossimo passo: controlla il riconoscimento."))}</p>
      <div class="scelte"><button type="button" class="principale" id="vai-controlla">${esc(T("Vai a «Controlla»"))}</button>
      <button type="button" id="ricarica-gruppi">${esc(T("Cerca di nuovo"))}</button>
      ${saltati().size ? `<button type="button" class="link" id="azzera-saltati">${esc(T("Rivedi anche i gruppi saltati"))}</button>` : ""}</div>`;
    $("vai-controlla").onclick = () => apriScheda("controlla");
    $("ricarica-gruppi").onclick = caricaGruppi;
    if ($("azzera-saltati")) $("azzera-saltati").onclick = () => { localStorage.removeItem(CHIAVE_SALTATI); caricaGruppi(); };
    return;
  }
  const g = gruppi[gruppoN];
  const ordinate = [...persone()].sort((a, b) => (S.conferme[b.etichetta] || 0) - (S.conferme[a.etichetta] || 0));
  el.innerHTML = `<p><b>${esc(T("Gruppo {i} di {n}", { i: gruppoN + 1, n: gruppi.length }))}</b> ·
      ${esc(T("{v} volti in {c} cartelle, dal {a} al {b}", { v: g.volti, c: g.cartelle, a: g.anni[0], b: g.anni[1] }))}</p>
    <div class="volti">${g.campioni.map((c) => `<button type="button" class="volto ${esclusi.has(c.volto) ? "escluso" : ""}" data-volto="${c.volto}"
      title="${esc(T("Fai clic se questo volto non è della stessa persona"))}"><img src="api/famiglia/volto?id=${c.volto}" alt="">
      <div class="info">${esc((c.data || "").slice(0, 7))} · ${esc(c.cartella)}</div></button>`).join("")}</div>
    <p class="q" style="font-weight:600;margin:10px 0 4px">${esc(T("Chi è?"))}</p>
    <div class="scelte">${ordinate.map((p) => `<button type="button" class="persona-chip" data-chi="${esc(p.etichetta)}">${avatar(p)}${esc(p.etichetta)}
      ${parentela(p) ? `<small>${esc(parentela(p))}</small>` : ""}</button>`).join("")}</div>
    <div class="scelte">
      <button type="button" id="chi-nuova">${esc(T("＋ Persona nuova"))}</button>
      <button type="button" data-chi="${ESTRANEI}">${esc(T("Non è di famiglia"))}</button>
      <span class="spazio"></span>
      <button type="button" id="chi-salta">${esc(T("Non lo so, salta"))}</button>
    </div><div id="chi-esito"></div>`;
  el.querySelectorAll("[data-volto]").forEach((b) => b.onclick = () => {
    const v = Number(b.dataset.volto);
    esclusi.has(v) ? esclusi.delete(v) : esclusi.add(v);
    b.classList.toggle("escluso", esclusi.has(v));
  });
  el.querySelectorAll("[data-chi]").forEach((b) => b.onclick = () => confermaGruppo(b.dataset.chi));
  $("chi-nuova").onclick = () => apriPersona(null, (p) => p && confermaGruppo(p.etichetta));
  $("chi-salta").onclick = () => {
    const s = saltati(); g.membri.forEach((m) => s.add(m)); salvaSaltati(s);
    gruppoN++; esclusi = new Set(); disegnaGruppo();
  };
}
async function confermaGruppo(persona) {
  const g = gruppi[gruppoN];
  const accettati = g.campioni.map((c) => c.volto).filter((v) => !esclusi.has(v));
  if (!accettati.length) return mostraErrore($("chi-esito"), new Error(T("Hai escluso tutti i volti: se non sai chi è, premi «Non lo so, salta».")));
  $("gruppo").querySelectorAll("button").forEach((b) => (b.disabled = true));
  try {
    const r = await invia("api/famiglia/conferma_gruppo", { membri: g.membri, accettati, esclusi: [...esclusi], persona });
    const presi = new Set(g.membri);
    gruppi = gruppi.filter((x, k) => k > gruppoN && !sovrapposto(x, presi));
    gruppoN = 0; esclusi = new Set();
    S = await api("api/famiglia");
    disegnaRiquadro();
    disegnaAltro();
    disegnaGruppo();
    const nome = persona === ESTRANEI ? T("estranei") : persona;
    $("gruppo").insertAdjacentHTML("afterbegin", `<p class="ok">✓ ${esc(T("{n} volti confermati: {p}.", { n: r.confermati, p: nome }))}</p>`);
  } catch (ex) {
    $("gruppo").querySelectorAll("button").forEach((b) => (b.disabled = false));
    mostraErrore($("chi-esito"), ex);
  }
}

// ------------------------------------------------------------------ passo 3: controlla
let voci = [], risposte = new Map();
async function caricaControllo() {
  const el = $("controllo");
  if (!S.volti) { el.innerHTML = `<p class="avviso">${esc(T("Prima Labellula deve cercare i volti nelle foto: usa il pulsante nel riquadro in alto."))}</p>`; return; }
  if (!persone().length) { el.innerHTML = `<p class="avviso">${esc(T("Prima aggiungi le persone nel passo 1."))}</p>`; return; }
  const attivo = S.lavoro && S.lavoro.attivo;
  if (!S.riconoscimento_pronto) {
    el.innerHTML = `<p>${esc(T("Per trovare i volti dubbi Labellula deve prima riconoscere le persone in tutto l'archivio: da qualche secondo a qualche minuto."))}</p>
      <div class="scelte"><button type="button" class="principale" data-lavoro="riconosci" ${attivo ? "disabled" : ""}>${esc(T("Prepara il controllo"))}</button>
      ${attivo ? `<span class="tenue">${esc(T("Aspetta che finisca il lavoro in corso."))}</span>` : ""}</div>`;
    return;
  }
  el.innerHTML = `<p class="tenue">${esc(T("Cerco i volti dubbi…"))}</p>`;
  try {
    const r = await api("api/famiglia/controlla", { n: 24 });
    if (r.da_calcolare) { S.riconoscimento_pronto = false; return caricaControllo(); }
    voci = r.voci; risposte = new Map();
    disegnaControllo();
  } catch (ex) { mostraErrore(el, ex); }
}
function disegnaControllo() {
  const el = $("controllo");
  if (!voci.length) {
    el.innerHTML = `<p class="ok">✓ ${esc(T("Nessun volto dubbio: il riconoscimento è coerente con le tue risposte."))}</p>
      <div class="scelte"><button type="button" class="principale" id="vai-schede">${esc(T("Vai a «Aggiorna le schede»"))}</button></div>`;
    $("vai-schede").onclick = () => apriScheda("schede");
    return;
  }
  const altre = persone().map((p) => `<option value="${esc(p.etichetta)}">${esc(p.etichetta)}</option>`).join("");
  el.innerHTML = voci.map((v, k) => {
    const ris = risposte.get(v.volto);
    return `<div class="voce ${ris !== undefined ? "risolta" : ""}" data-k="${k}">
      <img src="api/famiglia/volto?id=${v.volto}" alt="" loading="lazy">
      <div><div class="domanda-volto">${esc(T("È {n}?", { n: v.previsione }))}</div>
        <div class="tenue piccolo">${esc((v.data || "").slice(0, 10))} · ${esc(v.cartella)}${v.con.length ? " · " + esc(T("nella stessa cartella: {c}", { c: v.con.join(", ") })) : ""}</div>
        <div class="scelte">
          <button type="button" data-r="${esc(v.previsione)}">${esc(T("Sì"))}</button>
          ${v.alternativa ? `<button type="button" data-r="${esc(v.alternativa)}">${esc(T("No, è {n}", { n: v.alternativa }))}</button>` : ""}
          <select data-altra aria-label="${esc(T("Altra persona"))}"><option value="">${esc(T("Altra persona…"))}</option>${altre}</select>
          <button type="button" data-r="${ESTRANEI}">${esc(T("Non è di famiglia"))}</button>
          <button type="button" class="link" data-r="">${esc(T("Salta"))}</button>
        </div>
        ${ris !== undefined ? `<div class="esito-voce">${ris ? "✓ " + esc(ris === ESTRANEI ? T("non è di famiglia") : ris) : esc(T("saltata"))}</div>` : ""}
      </div></div>`;
  }).join("") + `<div class="dialogo-piede"><span class="tenue">${esc(T("{r} risposte su {n}", { r: [...risposte.values()].filter(Boolean).length, n: voci.length }))}</span>
    <span class="spazio"></span><button type="button" id="salva-risposte" class="principale" ${[...risposte.values()].some(Boolean) ? "" : "disabled"}>${esc(T("Salva le risposte e prepara i prossimi"))}</button></div>
    <div id="controllo-esito"></div>`;
  el.querySelectorAll(".voce").forEach((d) => {
    const v = voci[Number(d.dataset.k)];
    d.querySelectorAll("[data-r]").forEach((b) => {
      if (risposte.get(v.volto) === b.dataset.r && b.dataset.r) b.classList.add("principale");
      b.onclick = () => { risposte.set(v.volto, b.dataset.r); disegnaControllo(); };
    });
    d.querySelector("[data-altra]").onchange = (e) => { if (e.target.value) { risposte.set(v.volto, e.target.value); disegnaControllo(); } };
  });
  $("salva-risposte").onclick = salvaRisposte;
}
async function salvaRisposte() {
  const per = new Map();
  for (const [v, p] of risposte) if (p) { if (!per.has(p)) per.set(p, []); per.get(p).push(v); }
  $("salva-risposte").disabled = true;
  try {
    for (const [p, vv] of per) await invia("api/famiglia/conferma", { volti: vv, persona: p });
    risposte = new Map(); voci = [];
    S = await api("api/famiglia");
    disegnaRiquadro();
    await avviaLavoro("riconosci");
    $("controllo").innerHTML = `<p class="ok">✓ ${esc(T("Risposte salvate. Ricalcolo il riconoscimento, poi ti mostro i prossimi volti dubbi…"))}</p>`;
  } catch (ex) { $("salva-risposte").disabled = false; mostraErrore($("controllo-esito"), ex); }
}

// ------------------------------------------------------------------ passo 4: schede
function disegnaSchede() {
  const el = $("schede-corpo");
  const attivo = S.lavoro && S.lavoro.attivo;
  const ric = S.riconosciuti || {};
  const righe = persone().map((p) => [p, ric[p.etichetta] || 0]).sort((a, b) => b[1] - a[1]);
  const tab = Object.keys(ric).length ? `<table class="tab"><thead><tr><th>${esc(T("Persona"))}</th><th>${esc(T("Parentela"))}</th>
      <th class="num">${esc(T("Foto"))}</th><th></th></tr></thead><tbody>${righe.map(([p, n]) => `<tr><td>${esc(p.etichetta)}</td>
      <td>${esc(parentela(p))}</td><td class="num">${n.toLocaleString(LOCALE)}</td>
      <td>${n ? `<a href="./#persona=${encodeURIComponent(p.etichetta)}">${esc(T("Cerca le sue foto"))} →</a>` : ""}</td></tr>`).join("")}</tbody></table>
      <p class="tenue piccolo">${esc(T("Aggiornate l'ultima volta: {d}.", { d: (S.aggiornate_il || "").replace("T", " ").slice(0, 16) }))}</p>`
    : `<p class="tenue">${esc(T("Le schede non contengono ancora i nomi delle persone."))}</p>`;
  const pronto = S.volti && persone().length;
  el.innerHTML = tab + `<div class="scelte"><button type="button" class="principale" data-lavoro="schede" ${pronto && !attivo ? "" : "disabled"}>
      ${esc(T("Aggiorna le schede ora"))}</button>
      <span class="tenue piccolo">${esc(pronto ? T("Rifallo dopo aver dato nuove risposte o aggiunto foto: le schede si aggiornano, non si duplicano.")
        : T("Servono i volti analizzati e almeno una persona nell'albero."))}</span></div>`;
}

// ------------------------------------------------------------------ traduzioni inglesi (le altre lingue usano l'inglese)
Object.assign(TRADUZIONI.en, {
  "🔒 I volti restano su questo computer": "🔒 Faces stay on this computer",
  "I volti sono dati biometrici: Labellula li cerca e li riconosce solo qui, con il processore del PC. Non vengono mai mandati a un servizio remoto, neanche se per descrivere le foto usi l'elaborazione remota o l'Ollama di un altro computer.":
    "Faces are biometric data: Labellula finds and recognises them only here, with the PC's processor. They are never sent to a remote service, not even if you use remote processing or another computer's Ollama to describe your photos.",
  "Non serve una scheda video.": "No graphics card needed.",
  "Bastano un PC con 4 GB di memoria e un processore di questi anni: la ricerca dei volti fa qualche foto al secondo, quindi con decine di migliaia di foto lasciala lavorare una notte. Le volte successive guarda solo le foto nuove.":
    "A PC with 4 GB of memory and a reasonably recent processor is enough: the face search handles a few photos per second, so with tens of thousands of photos let it run overnight. Later runs only look at new photos.",
  "Usala per le foto della tua famiglia. Se catalogi foto di altre persone (un'associazione, un archivio, un museo), prima serve il loro consenso: per la legge europea (GDPR, art. 9) i dati biometrici sono dati particolari.":
    "Use it for your own family photos. If you catalogue photos of other people (an association, an archive, a museum), you need their consent first: under European law (GDPR, art. 9) biometric data is a special category of personal data.",
  "Albero, conferme e volti stanno in": "Tree, confirmations and faces are stored in",
  ": per cancellare tutto basta eliminare quella cartella. Le foto non vengono mai modificate.": ": to erase everything, just delete that folder. Photos are never modified.",
  "Ho capito": "Got it", "Privacy dei volti": "Face privacy",
  "Famiglia": "Family", "👪 Famiglia": "👪 Family", "← Torna alla ricerca": "← Back to search", "Torna alla ricerca": "Back to search",
  "Le persone": "People", "Chi è?": "Who is it?", "Controlla": "Check", "Aggiorna le schede": "Update records", "Passi": "Steps",
  "L'albero di famiglia": "Family tree", "🌳 Albero": "🌳 Tree", "☰ Elenco": "☰ List", "Vista dell'albero": "Tree view",
  "Rimpicciolisci": "Zoom out", "Ingrandisci": "Zoom in", "Albero di famiglia": "Family tree",
  "{n} persone in {g} generazioni": "{n} people in {g} generations",
  "linea colorata: coppia · bordo tratteggiato: nessun volto confermato · sfondo grigio: non più in vita":
    "coloured line: couple · dashed border: no confirmed face · grey background: no longer living",
"Rivedi le domande": "Go through the questions again", "＋ Aggiungi una persona": "＋ Add a person",
  "Fai clic su una persona per correggere nome, data di nascita e legami. La parentela è calcolata rispetto a te ed è quella che compare nelle schede e nella ricerca.":
    "Click a person to correct name, date of birth and relationships. Kinship is computed relative to you and is what appears in the records and in search.",
  "Labellula ha raggruppato i volti che si somigliano e compaiono in più cartelle. Dimmi chi è: bastano poche risposte perché riconosca la persona in tutto l'archivio, anche da piccola. Se un volto del gruppo non è della stessa persona, fai clic sul volto per escluderlo.":
    "Labellula has grouped faces that look alike and appear in several folders. Tell it who it is: a few answers are enough to recognise the person across the whole archive, even as a child. If a face in the group is not the same person, click it to exclude it.",
  "Controlla il riconoscimento": "Check the recognition",
  "Qui trovi i volti su cui Labellula è meno sicura. Ogni risposta corregge il riconoscimento di tutte le foto simili. Rispondi a quelle che vuoi, poi premi «Salva le risposte».":
    "Here are the faces Labellula is least sure about. Each answer corrects the recognition of all similar photos. Answer the ones you like, then press «Save answers».",
  "Nomi e parentele nelle schede": "Names and kinship in the records",
  "Labellula scrive in fondo a ogni scheda chi compare nella foto, con la parentela e l'età («Persone riconosciute: Paolo (figlio, 9 anni)»), e aggiorna la ricerca: poi puoi cercare per nome o per parentela. Le foto non vengono toccate.":
    "Labellula writes at the end of each record who appears in the photo, with kinship and age, and updates search: then you can search by name or by kinship. Photos are never touched.",
  "Persona": "Person", "Persona nuova": "New person", "Nome": "Name", "Cognome": "Surname", "Sesso": "Sex", "maschio": "male", "femmina": "female",
  "Nato/a il": "Born on", "Nato/a (anno o data)": "Born (year or date)", "o": "or", "Nome nelle schede": "Name in records", "Parola nelle cartelle": "Word in folder names",
  "Come compare nelle schede e nella ricerca: di solito nome e cognome": "How it appears in records and search: usually name and surname",
  "La parola con cui compare nei nomi delle cartelle (di solito il nome): aiuta a riconoscerla": "The word used for this person in folder names (usually the first name): it helps recognition",
  "Non compare nelle foto (non cercarla)": "Does not appear in photos (don't look for them)", "Note": "Notes", "Legami": "Relationships",
  "È": "Is", "di": "of", "＋ Aggiungi legame": "＋ Add relationship", "Elimina persona": "Delete person", "Questa persona sono io": "This person is me",
  "Annulla": "Cancel", "Salva": "Save", "Modifica": "Edit", "Togli questo legame": "Remove this relationship",
  "Nessun legame: aggiungine uno qui sotto.": "No relationships: add one below.",
  "Albero, conferme e volti restano su questo computer, nella cartella dei dati di Labellula: nessun dato lascia la macchina.":
    "Tree, confirmations and faces stay on this computer, in Labellula's data folder: no data leaves the machine.",
  "tu": "you", "persone nell'albero": "people in the tree", "volti confermati da te": "faces confirmed by you",
  "foto dell'archivio analizzate": "archive photos analysed", "volti trovati": "faces found", "presenze nelle foto": "appearances in photos",
  "Per riconoscere i volti serve OpenCV, che non è installato. Rilancia l'installatore di Labellula, oppure nel terminale: pip install opencv-python-headless":
    "Face recognition needs OpenCV, which is not installed. Run the Labellula installer again, or in a terminal: pip install opencv-python-headless",
  "I volti non sono ancora stati cercati nelle foto. Labellula guarda tutte le foto dell'archivio usando solo il processore (la prima volta scarica circa 40 MB di modelli): con decine di migliaia di foto ci vogliono ore, ma intanto puoi preparare l'albero.":
    "Faces have not been searched for yet. Labellula looks at every photo in the archive using only the processor (the first time it downloads about 40 MB of models): with tens of thousands of photos it takes hours, but meanwhile you can build the tree.",
  "Cerca i volti nelle foto": "Find faces in photos", "Cerca i volti nelle foto nuove": "Find faces in new photos",
  "Quando aggiungi foto all'archivio, premi «Cerca i volti nelle foto nuove»: le foto già viste vengono saltate.":
    "When you add photos, press «Find faces in new photos»: photos already seen are skipped.",
  "Schede aggiornate l'ultima volta: {d}.": "Records last updated: {d}.", "Aggiornate l'ultima volta: {d}.": "Last updated: {d}.",
  "Cerco i volti nelle foto": "Finding faces in photos", "Riconosco le persone": "Recognising people", "Aggiorno le schede": "Updating records",
  "in corso": "running", "in arresto": "stopping", "aggiorno la ricerca": "updating search", "Ferma": "Stop",
  "Lavoro fermato: puoi riprenderlo quando vuoi, il lavoro fatto non si perde.": "Stopped: you can resume whenever you like, work done is not lost.",
  "Fatto: volti cercati in {n} foto nuove.": "Done: faces searched in {n} new photos.", "Riconoscimento pronto.": "Recognition ready.",
  "Fatto: persone riconosciute in {f} foto, {a} schede aggiornate.": "Done: people recognised in {f} photos, {a} records updated.",
  "Iniziamo da te: come ti chiami?": "Let's start with you: what is your name?",
  "Le parentele nelle schede (figlio, moglie, suocera…) sono calcolate rispetto a te.": "Kinship in the records (son, wife, mother-in-law…) is computed relative to you.",
  "Hai un marito, una moglie o un compagno o una compagna?": "Do you have a husband, wife or partner?", "Se non c'è, premi «Avanti».": "If not, press «Next».",
  "Hai figli? Aggiungili uno alla volta.": "Do you have children? Add them one at a time.",
  "Con la data di nascita Labellula riconosce i bambini anche da piccoli e scrive l'età nelle schede.": "With the date of birth Labellula recognises children even when small and writes their age in the records.",
  "Come si chiamano i tuoi genitori?": "What are your parents' names?", "Lascia vuoto chi non vuoi aggiungere.": "Leave empty whoever you don't want to add.",
  "E i genitori di {n}?": "And {n}'s parents?", "Nelle schede diventano «suocero» e «suocera».": "In the records they become «father-in-law» and «mother-in-law».",
  "Hai fratelli o sorelle?": "Do you have brothers or sisters?", "Aggiungili uno alla volta; se non ne hai, premi «Avanti».": "Add them one at a time; if you have none, press «Next».",
  "{n} ha fratelli o sorelle?": "Does {n} have brothers or sisters?", "Nelle schede diventano «cognato» e «cognata».": "In the records they become «brother-in-law» and «sister-in-law».",
  "Vuoi aggiungere i nonni?": "Do you want to add the grandparents?",
  "Facoltativo. Se un nonno non compare mai nelle foto, segna «non compare nelle foto» nella sua scheda.": "Optional. If a grandparent never appears in photos, tick «does not appear in photos» on their card.",
  "Chi altro compare spesso nelle foto?": "Who else often appears in the photos?",
  "Zii, cugini, nipoti, amici di famiglia: aggiungi chi vuoi ritrovare nella ricerca, poi premi «Ho finito».": "Uncles, cousins, nephews, family friends: add whoever you want to find in search, then press «I'm done».",
  "L'albero è pronto.": "The tree is ready.", "Puoi correggerlo quando vuoi. Prossimo passo: dimmi chi è nei gruppi di volti.": "You can correct it any time. Next step: tell Labellula who is in the groups of faces.",
  "Vai a «Chi è?»": "Go to «Who is it?»", "Avanti": "Next", "No, avanti": "No, next", "Ho finito": "I'm done", "Aggiungi": "Add",
  "Salta questa domanda": "Skip this question", "Sei già nell'albero? Scegli il tuo nome:": "Already in the tree? Choose your name:",
  "figlio/a anche di {n}": "also child of {n}", "Il padre": "Father", "La madre": "Mother", "Salva e vai avanti": "Save and continue",
  "Non li aggiungo": "I won't add them", "È il padre o la madre di": "Is the father or mother of", "Domanda {n} di {t}": "Question {n} of {t}", "Prima domanda": "First question",
  "Scrivi almeno il nome.": "Write at least the name.", "Scrivi almeno un nome, oppure premi «Non li aggiungo».": "Write at least one name, or press «I won't add them».",
  "Scegli la persona a cui è legato.": "Choose the person they are related to.",
  "padre o madre": "father or mother", "figlio o figlia": "son or daughter", "marito, moglie o compagno/a": "husband, wife or partner",
  "fratello o sorella": "brother or sister", "amico o amica": "friend",
  "Una persona non può essere legata a sé stessa.": "A person cannot be related to themselves.",
  "genitore di {n}": "parent of {n}", "padre di {n}": "father of {n}", "madre di {n}": "mother of {n}",
  "figlio di {n}": "son of {n}", "figlia di {n}": "daughter of {n}", "marito o compagno di {n}": "husband or partner of {n}",
  "moglie o compagna di {n}": "wife or partner of {n}", "fratello di {n}": "brother of {n}", "sorella di {n}": "sister of {n}",
  "amico di {n}": "friend of {n}", "amica di {n}": "friend of {n}", "figlio/a di {n}": "child of {n}", "coniuge di {n}": "spouse of {n}",
  "fratello/sorella di {n}": "sibling of {n}", "amico/a di {n}": "friend of {n}",
  "Le parentele saranno calcolate rispetto a questa persona quando premi «Salva».": "Kinship will be computed relative to this person when you press «Save».",
  "Eliminare {n} dall'albero?": "Delete {n} from the tree?", "Anche i suoi {c} volti confermati torneranno senza nome.": "Their {c} confirmed faces will also lose the name.",
  "Carico i volti…": "Loading faces…", "Fai clic per togliere la conferma": "Click to remove the confirmation",
  "…e altri {n}, più vecchi.": "…and {n} more, older.", "Volti confermati": "Confirmed faces", "Rivedi": "Review",
  "Se un volto non è di questa persona, fai clic per togliere la conferma.": "If a face is not this person, click it to remove the confirmation.",
  "Volti segnati come «non di famiglia»": "Faces marked as «not family»",
  "Se uno di questi volti è invece di famiglia, fai clic per togliere il segno: tornerà tra i volti da riconoscere.": "If one of these faces is family after all, click it to remove the mark: it will go back among the faces to recognise.",
  "Bisnonni": "Great-grandparents", "Nonni": "Grandparents", "Genitori, zii e suoceri": "Parents, uncles and in-laws", "La tua generazione": "Your generation",
  "Figli e nipoti": "Children, nephews and nieces", "Nipoti, figli dei figli": "Grandchildren", "Pronipoti": "Great-grandchildren", "Generazione {g}": "Generation {g}",
  "Amici di famiglia": "Family friends", "Non collegati all'albero": "Not linked to the tree", "{n} foto": "{n} photos", "{n} volti": "{n} faces",
  "L'albero è vuoto: rispondi alle domande qui sopra.": "The tree is empty: answer the questions above.",
  "Prima Labellula deve cercare i volti nelle foto: usa il pulsante nel riquadro in alto.": "First Labellula must find the faces in the photos: use the button in the box at the top.",
  "Cerco i gruppi di volti…": "Looking for groups of faces…", "Nessun altro gruppo di volti senza nome.": "No more groups of unnamed faces.",
  "Le persone che compaiono più spesso hanno già un nome. Prossimo passo: controlla il riconoscimento.": "The people who appear most often already have a name. Next step: check the recognition.",
  "Vai a «Controlla»": "Go to «Check»", "Cerca di nuovo": "Search again", "Rivedi anche i gruppi saltati": "Show skipped groups again",
  "Gruppo {i} di {n}": "Group {i} of {n}", "{v} volti in {c} cartelle, dal {a} al {b}": "{v} faces in {c} folders, from {a} to {b}",
  "Fai clic se questo volto non è della stessa persona": "Click if this face is not the same person", "＋ Persona nuova": "＋ New person",
  "Non è di famiglia": "Not family", "Non lo so, salta": "I don't know, skip",
  "Hai escluso tutti i volti: se non sai chi è, premi «Non lo so, salta».": "You excluded all the faces: if you don't know who it is, press «I don't know, skip».",
  "estranei": "strangers", "{n} volti confermati: {p}.": "{n} faces confirmed: {p}.",
  "Prima aggiungi le persone nel passo 1.": "First add the people in step 1.",
  "Per trovare i volti dubbi Labellula deve prima riconoscere le persone in tutto l'archivio: da qualche secondo a qualche minuto.": "To find doubtful faces Labellula must first recognise people across the archive: from a few seconds to a few minutes.",
  "Prepara il controllo": "Prepare the check", "Aspetta che finisca il lavoro in corso.": "Wait for the running job to finish.", "Cerco i volti dubbi…": "Looking for doubtful faces…",
  "Nessun volto dubbio: il riconoscimento è coerente con le tue risposte.": "No doubtful faces: recognition is consistent with your answers.",
  "Vai a «Aggiorna le schede»": "Go to «Update records»", "È {n}?": "Is it {n}?", "nella stessa cartella: {c}": "in the same folder: {c}", "Sì": "Yes",
  "No, è {n}": "No, it's {n}", "Altra persona": "Another person", "Altra persona…": "Another person…", "Salta": "Skip", "non è di famiglia": "not family", "saltata": "skipped",
  "{r} risposte su {n}": "{r} answers out of {n}", "Salva le risposte e prepara i prossimi": "Save answers and prepare the next ones",
  "Risposte salvate. Ricalcolo il riconoscimento, poi ti mostro i prossimi volti dubbi…": "Answers saved. Recomputing recognition, then the next doubtful faces will appear…",
  "Parentela": "Kinship", "Foto": "Photos", "Cerca le sue foto": "Find their photos",
  "Le schede non contengono ancora i nomi delle persone.": "The records don't contain people's names yet.", "Aggiorna le schede ora": "Update records now",
  "Rifallo dopo aver dato nuove risposte o aggiunto foto: le schede si aggiornano, non si duplicano.": "Do it again after new answers or new photos: records are updated, not duplicated.",
  "Servono i volti analizzati e almeno una persona nell'albero.": "Faces must be analysed and the tree must contain at least one person.",
});

window.addEventListener("hashchange", () => {
  const h = location.hash.slice(1);
  if (S && h !== schedaAttiva && ["persone", "chi", "controlla", "schede"].includes(h)) apriScheda(h);
});

// ------------------------------------------------------------------ avvio
traduciPagina();
(async () => {
  const h = location.hash.slice(1);
  if (["persone", "chi", "controlla", "schede"].includes(h)) schedaAttiva = h;
  try {
    S = await api("api/famiglia");
    mostraAvviso();
    disegnaRiquadro();
    disegnaLavoro(S.lavoro);
    if (S.lavoro && S.lavoro.attivo) sorveglia();
    apriScheda(schedaAttiva);
    esitoLavoro(S.lavoro);
  } catch (ex) {
    document.querySelector("main").insertAdjacentHTML("afterbegin", `<div class="errore">${esc(ex.message || ex)}</div>`);
  }
})();
