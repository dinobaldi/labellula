// Labellula: interfaccia di ricerca (HTML5 + JavaScript, senza librerie esterne)
"use strict";

const $ = (id) => document.getElementById(id);
const stato = { filtri: {}, pagina: 1, totale: 0, risultati: [], aperta: -1, info: {}, simili: null };
const CAMPI = ["q", "modo", "categoria", "anno_da", "anno_a", "persona", "strumento", "risoluzione", "nitidezza", "ordine", "cartella", "verificare"];
const NOMI_FILTRI = { categoria: "categoria", anno_da: "dal", anno_a: "al", persona: "persona", strumento: "strumento", risoluzione: "risoluzione", nitidezza: "nitidezza",
  cartella: "cartella", verificare: "da verificare" };

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// memoria locale del browser (ultime ricerche, preferite, ultima cartella): se non c'è, si fa senza
const memoria = {
  leggi(k, base) { try { return JSON.parse(localStorage.getItem("labellula." + k)) ?? base; } catch { return base; } },
  scrivi(k, v) { try { localStorage.setItem("labellula." + k, JSON.stringify(v)); } catch { /* niente */ } },
};

// evidenzia le parole cercate (anche come inizio di parola, senza badare agli accenti)
function normalizza(s) { return s.normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase(); }
function evidenzia(testo, q) {
  const parole = (q || "").split(/[^\p{L}\p{N}]+/u).filter((p) => p.length > 1).map(normalizza);
  if (!parole.length || !testo) return esc(testo);
  // Si normalizza un carattere alla volta e si ricorda da quale carattere originale viene ogni lettera:
  // così l'evidenziazione resta al posto giusto anche quando il testo normalizzato ha un'altra lunghezza
  // (testi già scomposti NFD, legature, emoji).
  const car = Array.from(String(testo));
  let norm = "";
  const origine = [];
  car.forEach((c, i) => { const n = normalizza(c); norm += n; for (let k = 0; k < n.length; k++) origine.push(i); });
  const segni = new Array(car.length).fill(false);
  for (const p of parole) {
    const re = new RegExp("(^|[^\\p{L}\\p{N}])(" + p.replace(/[.*+?^${}()|[\]\\]/g, "\\$&") + ")", "gu");
    let m;
    while ((m = re.exec(norm))) {
      const inizio = m.index + m[1].length;
      for (let i = inizio; i < inizio + m[2].length; i++) segni[origine[i]] = true;
      if (m[0].length === 0) re.lastIndex++;
    }
  }
  // accenti staccati (NFD) e simili: seguono la lettera a cui sono attaccati
  for (let i = 1; i < car.length; i++) if (!normalizza(car[i])) segni[i] = segni[i - 1];
  let out = "", dentro = false;
  for (let i = 0; i < car.length; i++) {
    if (segni[i] && !dentro) { out += "<mark>"; dentro = true; }
    if (!segni[i] && dentro) { out += "</mark>"; dentro = false; }
    out += esc(car[i]);
  }
  return out + (dentro ? "</mark>" : "");
}

function url(percorso, parametri = {}) {
  const u = new URL(percorso, location.href);
  for (const [k, v] of Object.entries(parametri)) if (v !== "" && v != null) u.searchParams.set(k, v);
  return u;
}
async function api(percorso, parametri = {}) {
  const r = await fetch(url(percorso, parametri));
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

// «12,2 MP (oltre 10 MP), nitida»: stesse classi di labellula/foto.py (CLASSI_MP, CLASSI_NITIDEZZA)
function qualita(mp, nit) {
  if (mp == null) return "";
  const r = mp < 1 ? "fino a 1 MP" : mp < 3 ? "1–3 MP" : mp < 6 ? "3–6 MP" : mp < 10 ? "6–10 MP" : "oltre 10 MP";
  const n = nit == null ? "" : nit < 120 ? "sfocata o mossa" : nit < 400 ? "poco nitida" : "nitida";
  return esc(`${mp.toLocaleString(LOCALE, { maximumFractionDigits: 1 })} MP (${T(r)})` + (n ? `, ${T(n)}` : ""));
}

// ------------------------------------------------------------------ form e indirizzo
function leggiForm() {
  const f = {};
  for (const c of ["q", "modo", "categoria", "anno_da", "anno_a", "persona", "strumento", "risoluzione", "nitidezza", "ordine"]) f[c] = $(c).value.trim();
  f.cartella = stato.filtri.cartella || "";
  f.verificare = $("verificare").checked ? "1" : "";
  return f;
}
function scriviForm(f) {
  for (const c of ["q", "modo", "categoria", "anno_da", "anno_a", "persona", "strumento", "risoluzione", "nitidezza", "ordine"]) $(c).value = f[c] || (c === "modo" ? "misto" : "");
  $("verificare").checked = f.verificare === "1";
  mostraFiltriAttivi(f);
}
// lo stato della ricerca sta nell'indirizzo (#q=...): si può salvare nei preferiti e tornare indietro
function daHash() {
  const p = new URLSearchParams(location.hash.slice(1));
  const f = {};
  for (const c of CAMPI) f[c] = p.get(c) || "";
  return f;
}
function aHash(f) {
  const p = new URLSearchParams();
  for (const c of CAMPI) if (f[c]) p.set(c, f[c]);
  const h = p.toString();
  if (location.hash.slice(1) !== h) history.pushState(null, "", h ? "#" + h : location.pathname);
}
function descriviRicerca(f) {
  const parti = [];
  if (f.q) parti.push(`“${f.q}”`);
  for (const [k, nome] of Object.entries(NOMI_FILTRI)) if (f[k]) parti.push(k === "verificare" ? nome : `${nome}: ${k === "strumento" ? nomeStrumento(f[k]) : f[k]}`);
  return parti.join(" · ") || "tutte le foto";
}
function mostraFiltriAttivi(f) {
  const el = $("filtri-attivi");
  el.innerHTML = f.cartella
    ? `<span class="filtro">${T("Cartella")}: <b>${esc(f.cartella)}</b> <button class="link" data-togli="cartella" title="${T("Togli il filtro")}">✕</button></span>` : "";
}

// ------------------------------------------------------------------ ultime ricerche e preferite
function ricordaRicerca(f) {
  if (!f.q && !f.cartella && !f.categoria && !f.persona && !f.strumento) return;
  const chiave = JSON.stringify(f);
  const ultime = memoria.leggi("ultime", []).filter((x) => JSON.stringify(x) !== chiave);
  ultime.unshift(f);
  memoria.scrivi("ultime", ultime.slice(0, 10));
  mostraUltime();
}
function mostraUltime() {
  const salvate = memoria.leggi("salvate", []);
  const ultime = memoria.leggi("ultime", []).slice(0, 6);
  const chip = (f, tipo, i) => `<button class="chip ${tipo}" data-ricerca="${tipo}:${i}" title="${esc(descriviRicerca(f))}">${tipo === "salvata" ? "★ " : ""}${esc(descriviRicerca(f)).slice(0, 40)}</button>`;
  $("ultime").innerHTML =
    (salvate.length ? salvate.map((f, i) => chip(f, "salvata", i)).join("") : "") +
    (ultime.length ? `<span class="tenue piccolo">${T("Ultime:")}</span>` + ultime.map((f, i) => chip(f, "ultima", i)).join("") : "");
}

// ------------------------------------------------------------------ filtri e statistiche
function mostraArchivio(info) {
  const p = info.archivio || info.radice || "";
  $("archivio-in-uso").hidden = !p;
  $("ar-percorso").textContent = info.in_demo ? T("dimostrativo di ctrlalt.museum") : p;
  $("ar-percorso").title = p;
  $("ar-numeri").textContent = "· " + T("{s} schede su {f} foto", { s: Number(info.schede || 0).toLocaleString(LOCALE),
    f: Number(info.foto || 0).toLocaleString(LOCALE) });
  if (info.archivio_mancante) $("ar-numeri").textContent = "· ⚠ " + T("cartella non trovata: il disco è collegato?");
  $("archivio-in-uso").classList.toggle("avviso", !!info.archivio_mancante);
  $("ar-cambia").hidden = !info.lavori || (info.rete || {}).da_questo_computer === false;
}
// strumenti che hanno scattato (dai dati EXIF), raggruppati per tipo con un'icona: telefoni, fotocamere, telescopi…
const TIPI_STRUMENTO = { telefono: "Telefoni e tablet", fotocamera: "Fotocamere", drone: "Droni", telescopio: "Telescopi",
  action: "Action cam", scanner: "Scanner", termocamera: "Termocamere", altro: "Altri strumenti" };
const ICONE_STRUMENTO = { telefono: "📱", fotocamera: "📷", drone: "🚁", telescopio: "🔭", action: "🎥", scanner: "🖨️", termocamera: "🌡️", altro: "📸" };
function nomeStrumento(v) {
  if (!v.startsWith("tipo:")) return v;
  const t = v.slice(5);
  return `${ICONE_STRUMENTO[t] || ""} ${T(TIPI_STRUMENTO[t] || t)}`.trim();
}
function riempiStrumenti(strumenti, tipi) {
  const sel = $("strumento");
  const valore = sel.value;
  sel.length = 1;
  sel.querySelectorAll("optgroup").forEach((g) => g.remove());
  sel.hidden = !strumenti.length;
  for (const t of tipi) {
    const g = document.createElement("optgroup");
    g.label = `${t.icona} ${T(TIPI_STRUMENTO[t.tipo] || t.tipo)}`;
    const modelli = strumenti.filter((x) => x.tipo === t.tipo);
    if (modelli.length > 1) g.append(new Option(`${t.icona} ${T("Tutti")}: ${T(TIPI_STRUMENTO[t.tipo] || t.tipo).toLowerCase()} (${t.n})`, "tipo:" + t.tipo));
    for (const m of modelli) g.append(new Option(`${m.icona} ${m.valore} (${m.n})`, m.valore));
    sel.append(g);
  }
  if (valore) sel.value = valore;
}
async function caricaFiltri() {
  const [f, info] = await Promise.all([api("/api/filtri"), api("/api/info")]);
  stato.info = info;
  for (const id of ["categoria", "anno_da", "anno_a", "persona"]) $(id).length = 1;
  for (const c of f.categorie) $("categoria").add(new Option(`${c.valore || T("(nessuna)")} (${c.n})`, c.valore));
  for (const a of f.anni) { $("anno_da").add(new Option(a, a)); $("anno_a").add(new Option(a, a)); }
  $("persona").hidden = !f.persone.length;
  for (const p of f.persone) $("persona").add(new Option(`${p.etichetta || p.valore} (${p.n})`, p.valore));
  riempiStrumenti(f.strumenti || [], f.tipi_strumento || []);
  $("modo").hidden = !info.significato;
  $("info").textContent = T("Indice: {n} schede, aggiornato il {data}.", { n: Number(info.schede).toLocaleString(LOCALE), data: info.creato }) +
    (info.significato ? " " + T("Ricerca per significato attiva.") : "");
  try {     // quali modelli e quali versioni del prompt hanno scritto le schede
    const st = await api("/api/statistiche");
    if (st.modelli.length) $("info").textContent += " " + T("Schede scritte da:") + " " + st.modelli.map((m) =>
      `${(m.modello || T("sconosciuto")).replace(/\s*\(prompt/, ", prompt").replace(/\)$/, "")} (${m.n.toLocaleString(LOCALE)})`).join(" · ") + ".";
  } catch { /* niente */ }
  for (const id of ["f-dona", "cr-dona"]) { $(id).href = info.url_donazioni || "https://ctrlalt.museum/"; }
  aggiornaPiede(info);
  controllaAggiornamento(info);
  mostraArchivio(info);
  $("b-descrivi").hidden = !info.lavori;
  const rete = info.rete || {};
  $("f-esci").hidden = rete.da_questo_computer !== false;      // chi entra dalla rete può uscire
  $("sez-rete").hidden = !rete.da_questo_computer;               // la rete si imposta solo da questo computer
  // dalla rete di casa: niente cambio di archivio né di Ollama (il server li rifiuta comunque)
  for (const el of document.querySelectorAll(".solo-locale")) el.hidden = rete.da_questo_computer === false;
  mostraRete(rete);
  if (info.in_demo) {
    $("fascia-testo").innerHTML = T("Stai guardando l'<b>archivio dimostrativo</b>: foto di ctrlalt.museum. Per le tue foto: <b>＋ Descrivi foto</b> › scegli la cartella › <b>Imposta come archivio</b>.");
  } else if (info.archivio_mancante) {
    $("fascia-testo").hidden = false;
    $("fascia-testo").innerHTML = T("La cartella dell'archivio <b>{p}</b> non c'è più (spostata, rinominata o cancellata). Le schede viaggiano con le foto: se l'hai spostata, apri <b>＋ Descrivi foto</b>, scegli la nuova posizione e <b>Imposta come archivio</b>. Non serve rifare le schede.", { p: esc(info.archivio) });
  } else {      // uscendo dall'archivio dimostrativo la fascia torna quella normale
    $("fascia-testo").textContent = T("Labellula è un progetto open source italiano, nato per sostenere ctrlalt.museum");
  }
  if (info.riavvio_necessario) {          // il programma è stato aggiornato ma questo server è ancora quello vecchio
    $("fascia-testo").hidden = false;
    $("fascia-testo").innerHTML = T("<b>Labellula è stato aggiornato:</b> chiudi e riapri Labellula (doppio clic sull'icona) per usare la versione nuova.");
  }
}

// ------------------------------------------------------------------ risultati
function carta(r, i) {
  const b = document.createElement("button");
  b.className = "carta";
  b.dataset.i = i;
  const cartella = r.cartella ? r.cartella.split("/").pop() : "";
  const titolo = r.titolo || cartella || r.nome;
  const sotto = r.titolo ? cartella : "";
  b.innerHTML = `<img loading="lazy" src="/miniatura?id=${encodeURIComponent(r.id_foto)}" alt="">
    <div class="didascalia"><b title="${esc(r.cartella)}">${esc(titolo)}</b>
    ${sotto ? `<i>${esc(sotto)}</i>` : ""}<span>${esc(r.descrizione)}</span></div>`;
  b.querySelector("img").alt = (r.titolo || r.descrizione || "").slice(0, 120);
  const l = document.createElement("span");
  l.className = "segno-libro"; l.dataset.id = r.id_foto; l.setAttribute("role", "button"); l.tabIndex = 0;
  segnaLibro(l, libro.ids.has(r.id_foto));
  l.addEventListener("click", (e) => { e.stopPropagation(); alternaLibro(r.id_foto); });
  l.addEventListener("keydown", (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); e.stopPropagation(); alternaLibro(r.id_foto); } });
  b.appendChild(l);
  b.addEventListener("click", () => apri(i));
  return b;
}

// ------------------------------------------------------------------ libro (cartella di appoggio del fotolibro)
const libro = { ids: new Set(), attivo: false };
function segnaLibro(el, dentro) {
  el.classList.toggle("dentro", dentro);
  el.textContent = dentro ? "📖 ✓" : "＋📖";
  el.title = dentro ? T("Nel libro: clic per toglierla (la copia va in _tolte)") : T("Aggiungi al libro: copia la foto nella cartella del libro");
}
function aggiornaLibro(ids) {
  libro.ids = new Set(ids || []);
  document.querySelectorAll(".segno-libro").forEach((el) => segnaLibro(el, libro.ids.has(el.dataset.id)));
  const r = stato.risultati[stato.aperta];
  if (r) $("p-libro").textContent = libro.ids.has(r.id_foto) ? T("📖 ✓ Nel libro") : T("＋ Libro");
  $("b-libro-n").textContent = libro.ids.size ? String(libro.ids.size) : "";
}
async function caricaLibro() {
  try { const s = await api("/api/libro"); libro.attivo = true; aggiornaLibro(s.ids); } catch { /* server vecchio */ }
}
async function alternaLibro(id) {
  try {
    const r = await invia(libro.ids.has(id) ? "/api/libro/togli" : "/api/libro/aggiungi", { id });
    aggiornaLibro(r.ids);
  } catch (e) { alert(T("Libro:") + " " + e.message); }
}

let numeroRicerca = 0;
async function cerca(nuova = true) {
  const mia = ++numeroRicerca;            // se parte un'altra ricerca, questa risposta va ignorata
  if (nuova) { stato.pagina = 1; stato.risultati = []; $("griglia").innerHTML = ""; }
  $("stato").textContent = T("Ricerca…");
  try {
    const r = stato.simili
      ? await api("/api/simili", { id: stato.simili.id })
      : await api("/api/cerca", { ...stato.filtri, pagina: stato.pagina });
    if (mia !== numeroRicerca) return;
    stato.totale = r.totale;
    const base = stato.risultati.length;
    stato.risultati.push(...r.risultati);
    const frammento = document.createDocumentFragment();
    r.risultati.forEach((x, k) => frammento.appendChild(carta(x, base + k)));
    $("griglia").appendChild(frammento);
    const n = r.totale.toLocaleString(LOCALE);
    if (stato.simili) {
      $("stato").innerHTML = T("Foto simili a <b>{nome}</b> ({n}).", { nome: esc(stato.simili.nome), n }) + ` <button class="link" id="esci-simili">${T("Torna alla ricerca")}</button>`;
      $("esci-simili").onclick = () => { stato.simili = null; cerca(true); };
    } else {
      const vuoto = r.totale === 0 && Number(stato.info.schede || 0) === 0;
      if (vuoto && stato.info.demo) {
        $("stato").innerHTML = T("L'archivio è ancora vuoto.") + ` <button class='principale' id='apri-demo'>${T("Guarda l'archivio dimostrativo di ctrlalt.museum")}</button> ` +
          T("oppure") + ` <button id='vuoto-descrivi'>${T("＋ Descrivi le tue foto")}</button>`;
        $("apri-demo").onclick = apriDemo;
        $("vuoto-descrivi").onclick = () => $("b-descrivi").click();
      } else {
        $("stato").textContent = r.totale === 0 ? T("Nessuna foto trovata. Prova con meno parole o togli un filtro.")
          : T("{n} foto", { n }) + (r.totale > stato.risultati.length ? T(", ne vedi {m}", { m: stato.risultati.length }) : "") + ".";
      }
    }
    $("altri").hidden = stato.simili || stato.risultati.length >= r.totale;
    $("b-esporta").href = url("/api/esporta.csv", stato.filtri).toString();
  } catch (e) {
    $("stato").textContent = T("Errore:") + " " + e.message;
  }
}

function riga(titolo, html) { return html ? `<h3>${T(titolo)}</h3><p>${html}</p>` : ""; }
function vuoto(s) { return !s || /^(nessun[oa]?|non determinabile|non ce ne sono|none|not determinable|nothing|aucune?|rien|keine?|nichts|ninguno|ninguna|nada)\.?$/i.test(String(s).trim()); }
function chips(testo, campo) {
  return String(testo || "").split(/\s*,\s*/).filter(Boolean)
    .map((p) => `<button class="chip" data-campo="${campo}" data-valore="${esc(p)}">${esc(p)}</button>`).join("");
}

async function apri(i) {
  if (i < 0 || i >= stato.risultati.length) return;
  stato.aperta = i;
  document.querySelectorAll(".carta.attiva").forEach((c) => c.classList.remove("attiva"));
  const c = document.querySelector(`.carta[data-i="${i}"]`);
  if (c) { c.classList.add("attiva"); c.scrollIntoView({ block: "nearest" }); }
  const r = stato.risultati[i];
  const id = encodeURIComponent(r.id_foto);
  $("pannello").hidden = false;
  $("p-nome").textContent = r.titolo || r.nome;
  $("p-img").src = `/miniatura?id=${id}&lato=1280`;
  $("p-img").alt = (r.titolo || r.descrizione || "").slice(0, 200);
  $("p-link").href = `/foto?id=${id}`;
  $("p-simili").hidden = !stato.info.significato;
  $("p-libro").textContent = libro.ids.has(r.id_foto) ? T("📖 ✓ Nel libro") : T("＋ Libro");
  $("p-corpo").innerHTML = "<p>Caricamento…</p>";
  try {
    const s = await api("/api/scheda", { id: r.id_foto });
    stato.schedaAperta = s;
    const q = stato.filtri.q;
    const persone = s.persone_riconosciute
      ? s.persone_riconosciute.split(" | ").map((p) => `<button class="chip" data-campo="persona" data-valore="${esc(p)}">${esc(p)}</button>`).join("")
      : "";
    $("p-corpo").innerHTML =
      (s.avviso ? `<p class="avviso">${T("Il modello si era ripetuto: descrizione da controllare.")}</p>` : "") +
      (s.titolo ? `<p class="p-titolo">${evidenzia(s.titolo, q)}</p>` : "") +
      riga("Descrizione", evidenzia(s.descrizione, q)) +
      riga("Testi visibili", vuoto(s.testi) ? "" : evidenzia(s.testi, q)) +
      riga("Luogo e periodo", evidenzia(s.luogo, q)) +
      riga("Occasione", vuoto(s.occasione) ? "" : evidenzia(s.occasione, q)) +
      riga("Data", esc(s.data ? s.data.split("-").reverse().join("/") : (s.anno || ""))) +
      riga("Categoria", s.categoria ? `<button class="chip" data-campo="categoria" data-valore="${esc(s.categoria)}">${esc(s.categoria)}</button>` : "") +
      riga("Persone (dalla descrizione)", vuoto(s.persone_testo) ? "" : esc(s.persone_testo)) +
      riga("Persone riconosciute", persone) +
      riga("Oggetto (catalogazione)", vuoto(s.oggetto) ? "" : evidenzia(s.oggetto, q)) +
      riga("Aspetti fotografici", esc(s.fotografia)) +
      riga("Qualità", qualita(s.megapixel, s.nitidezza)) +
      riga("Strumento", s.strumento ? `<button class="chip" data-campo="strumento" data-valore="${esc(s.strumento)}" title="${T("Tutte le foto di questo strumento")}">${s.icona_strumento || ""} ${esc(s.strumento)}</button>` : "") +
      riga("Parole chiave", chips(s.parole_chiave, "q")) +
      (vuoto(s.dubbi) ? "" : `<h3>${T("Dubbi del modello")}</h3><p class="avviso">${esc(s.dubbi)}</p>`) +
      (s.testo_alternativo ? `<h3>${T("Testo alternativo")} <button type="button" class="link" id="p-copia-alt">${T("copia")}</button></h3><p class="tenue">${esc(s.testo_alternativo)}</p>` : "") +
      `<p class="tecnico">${esc(s.id_foto)}<br>${T("Generato con:")} ${esc(s.modello)}` +
      (s.corretta ? `<br>✎ ${T("Corretta a mano")}` : "") + `</p>`;
    const alt = $("p-copia-alt");
    if (alt) alt.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(s.testo_alternativo); alt.textContent = T("Copiata ✓"); } catch { /* niente */ }
    });
  } catch (e) {
    $("p-corpo").innerHTML = `<p>${T("Errore:")} ${esc(e.message)}</p>`;
  }
}
function chiudi() { $("pannello").hidden = true; stato.aperta = -1; }

function applica(f) { stato.simili = null; stato.filtri = f; scriviForm(f); aHash(f); ricordaRicerca(f); cerca(true); }

// ------------------------------------------------------------------ descrivere una cartella
const sfoglia = { percorso: "", inArchivio: true, inDemo: false };
async function apriCartella(percorso) {
  try {
    const r = await api("/api/cartelle", { percorso });
    sfoglia.percorso = r.percorso;
    sfoglia.padre = r.padre;
    $("c-percorso").value = r.percorso;
    $("c-su").disabled = r.padre === null || r.padre === undefined;
    $("c-elenco").innerHTML = r.cartelle.length
      ? r.cartelle.map((c) => `<li><button type="button" class="cartella" data-percorso="${esc(c.percorso)}">📁 ${esc(c.nome)}</button></li>`).join("")
      : `<li class="tenue">${T("Nessuna sottocartella.")}</li>`;
    $("c-info").textContent = r.percorso
      ? T("In questa cartella (senza le sottocartelle): {n} foto", { n: r.foto }) + (r.heic ? T(" (di cui {h} HEIC)", { h: r.heic }) : "") + T(", {s} già descritte.", { s: r.schede }) +
        (r.heic && stato.info.heic === false ? " ⚠ " + T("Le foto HEIC non si possono leggere: manca il pacchetto pillow-heif (rilancia l'installatore).") : "")
      : T("Scegli un'unità disco.");
    if (r.percorso) memoria.scrivi("cartella", r.percorso);
  } catch (e) {
    $("c-info").textContent = T("Errore:") + " " + e.message;
  }
}
async function contaFoto() {
  if (!sfoglia.percorso) return;
  $("c-info").textContent = T("Conto le foto, anche nelle sottocartelle…");
  try {
    const r = await api("/api/conta", { percorso: sfoglia.percorso, rifai: $("c-rifai").checked ? "1" : "",
      aggiorna: $("c-aggiorna").checked ? "1" : "", processore: soloProcessore() ? "1" : "" });
    sfoglia.inArchivio = r.in_archivio !== false; sfoglia.inDemo = !!r.in_demo;
    $("c-info").textContent = T(r.processore ? "{n} foto in tutto, da analizzare: {d}" : "{n} foto in tutto, da descrivere: {d}", { n: r.totale.toLocaleString(LOCALE), d: r.da_fare.toLocaleString(LOCALE) }) +
      (r.da_fare ? " " + T(r.processore ? "(circa {t} con il processore)" : "(circa {t} su questa GPU)", { t: r.minuti_stimati < 60 ? T("{m} minuti", { m: r.minuti_stimati }) : T("{o} ore", { o: (r.minuti_stimati / 60).toFixed(1) }) }) : "") + ".";
  } catch (e) { $("c-info").textContent = T("Errore:") + " " + e.message; }
}
function soloProcessore() { const m = document.querySelector('input[name="motore"]:checked'); return !!m && m.value === "processore"; }
async function avviaLavoro() {
  if (!sfoglia.percorso) return;
  // Le schede di una cartella fuori dall'archivio non entrano nella ricerca: meglio dirlo prima, non dopo.
  if ((!sfoglia.inArchivio || sfoglia.inDemo) && stato.info.rete && stato.info.rete.da_questo_computer === false) {
    $("c-info").textContent = T("Dalla rete si descrivono solo cartelle dell'archivio.");
    return;
  }
  if (!sfoglia.inArchivio || sfoglia.inDemo) {
    const domanda = sfoglia.inDemo
      ? T("Ora la ricerca mostra l'archivio dimostrativo. Uso \"{p}\" come tuo archivio, così le schede nuove si possono cercare?\n(Annulla = descrivi soltanto: la ricerca resta sull'archivio dimostrativo)", { p: sfoglia.percorso })
      : T("\"{p}\" non fa parte dell'archivio della ricerca ({a}): le schede verrebbero scritte ma non le troveresti cercando.\nLa uso come archivio? (Annulla = descrivi soltanto)", { p: sfoglia.percorso, a: stato.info.archivio });
    if (confirm(domanda)) {
      try {
        const r = await invia("/api/archivio", { radice: sfoglia.percorso });
        $("c-archivio-attuale").textContent = r.archivio;
        stato.info.archivio = r.archivio; stato.info.in_demo = false;
        sfoglia.inArchivio = true; sfoglia.inDemo = false;
      } catch (e) { $("c-info").textContent = T("Errore:") + " " + e.message; return; }
    }
  }
  try {
    await invia("/api/lavoro", { cartella: sfoglia.percorso, rifai: $("c-rifai").checked, limite: $("c-prova").checked ? 20 : 0,
      aggiorna: $("c-aggiorna").checked, a_lotti: $("c-lotti").checked, modello: $("c-modello").value, processore: soloProcessore() });
    $("d-descrivi").close();
    seguiLavoro();
  } catch (e) { $("c-info").textContent = T("Errore:") + " " + e.message; }
}
async function apriDemo() {
  $("stato").textContent = T("Preparo l'archivio dimostrativo…");
  try {
    await invia("/api/archivio", { radice: stato.info.demo });
    await caricaFiltri(); applica({});
  } catch (e) { $("stato").textContent = T("Errore:") + " " + e.message; }
}
async function impostaArchivio() {
  if (!sfoglia.percorso) return;
  if (!confirm(T("Usare \"{p}\" come archivio della ricerca?\nconfig.yaml viene aggiornato (con una copia di sicurezza) e l'indice ricostruito.", { p: sfoglia.percorso }))) return;
  $("c-info").textContent = T("Ricostruisco l'indice…");
  try {
    const r = await invia("/api/archivio", { radice: sfoglia.percorso });
    $("c-archivio-attuale").textContent = r.archivio;
    $("c-info").textContent = T("Fatto: la ricerca ora usa questa cartella.");
    await caricaFiltri(); applica({});
  } catch (e) { $("c-info").textContent = T("Errore:") + " " + e.message; }
}

let timerLavoro = null;
function durata(s) { return s == null ? "" : s < 90 ? `${s} s` : s < 5400 ? `${Math.round(s / 60)} min` : `${(s / 3600).toFixed(1)} ore`; }
async function seguiLavoro() {
  clearTimeout(timerLavoro);
  let s;
  try { s = await api("/api/lavoro"); } catch { return; }
  if (!s.fase) { $("lavoro").hidden = true; $("fascia-testo").hidden = false; return; }
  $("lavoro").hidden = false;
  $("fascia-testo").hidden = true;
  const nome = (s.cartella || "").split(/[\\/]/).pop();
  const lotto = s.lotti > 1 ? " · " + T("lotto {k}/{n} «{l}»", { k: s.lotto, n: s.lotti, l: s.nome_lotto || "" }) : "";
  $("l-fase").textContent = s.attivo ? T(s.processore ? "Analizzo «{nome}» con il processore" : "Descrivo «{nome}»", { nome }) + lotto : s.fase === "errore" ? T("Errore") : `«${nome}»: ${T(s.fase)}`;
  const ultimo = (s.messaggi || []).slice(-1)[0] || "";
  const motore = s.modello ? " " + T("con {m}, prompt {p}", { m: s.modello, p: s.prompt }) : "";
  $("l-dettaglio").textContent = s.fase === "errore" ? s.errore
    : s.attivo && s.fase === "descrizione" && s.totale != null
      ? T("{f}/{t} foto", { f: s.fatte, t: s.totale }) + (s.secondi_mancanti ? T(", mancano circa {d}", { d: durata(s.secondi_mancanti) }) : "") +
        (s.processore && s.prepara && s.totale ? " · " + T("preparo l'analisi: la prima volta scarica circa 210 MB") : "") +
        (s.in_corso ? " · " + T("ora:") + ` ${s.in_corso}${motore}` : "") +
        (s.titolo ? " · " + T("ultima:") + ` «${s.titolo}»${s.secondi_foto ? " " + T("in {s} s", { s: s.secondi_foto }) : ""}` : "")
      : s.attivo ? T(s.fase) + "… " + ultimo
      : s.risultato ? T("{f} schede scritte, {e} errori, {v} da verificare.", { f: s.risultato.fatte, e: s.risultato.errori, v: s.risultato.da_verificare }) : ultimo;
  $("l-barra").max = s.totale || 1;
  $("l-barra").value = s.fatte || 0;
  $("l-barra").hidden = !s.attivo;
  $("l-ferma").hidden = !s.attivo;
  $("l-chiudi").hidden = s.attivo;
  if (!s.attivo && s.risultato && s.risultato.fatte && fuoriArchivio(s.cartella) &&
      !(stato.info.rete && stato.info.rete.da_questo_computer === false)) {
    const avviso = document.createElement("span");
    avviso.append(" " + (stato.info.in_demo ? T("La ricerca mostra ancora l'archivio dimostrativo.")
      : T("Queste schede non sono nell'archivio della ricerca.")) + " ");
    const b = document.createElement("button");
    b.type = "button"; b.className = "principale";
    b.textContent = T("Usa «{nome}» come archivio", { nome });
    b.onclick = () => usaComeArchivio(s.cartella);
    avviso.append(b);
    $("l-dettaglio").append(avviso);
  }
  if (s.attivo) { stato.inCorso = true; timerLavoro = setTimeout(seguiLavoro, 2000); }
  else if (stato.inCorso) { stato.inCorso = false; await caricaFiltri(); cerca(true); }   // ricarica una volta a fine lavoro
}
function fuoriArchivio(cartella) {
  if (!cartella) return false;
  if (stato.info.in_demo) return true;
  const n = (p) => (p || "").replace(/\\/g, "/").replace(/\/+$/, "").toLowerCase() + "/";
  return !n(cartella).startsWith(n(stato.info.archivio));
}
async function usaComeArchivio(cartella) {
  $("l-dettaglio").textContent = T("Imposto l'archivio e ricostruisco l'indice…");
  try {
    const r = await invia("/api/archivio", { radice: cartella });
    stato.info.archivio = r.archivio; stato.info.in_demo = false;
    $("c-archivio-attuale").textContent = r.archivio;
    $("lavoro").hidden = true; $("fascia-testo").hidden = false;
    await caricaFiltri(); applica({});
  } catch (e) { $("l-dettaglio").textContent = T("Errore:") + " " + e.message; }
}

// ------------------------------------------------------------------ eventi
document.addEventListener("click", (e) => {
  const chip = e.target.closest(".chip[data-campo]");
  if (chip) {
    const f = { ...stato.filtri };
    f[chip.dataset.campo] = chip.dataset.valore;
    if (chip.dataset.campo === "q") { f.categoria = ""; f.persona = ""; }
    chiudi();
    return applica(f);
  }
  const ric = e.target.closest("[data-ricerca]");
  if (ric) {
    const [tipo, i] = ric.dataset.ricerca.split(":");
    const lista = memoria.leggi(tipo === "salvata" ? "salvate" : "ultime", []);
    if (e.altKey && tipo === "salvata") { lista.splice(+i, 1); memoria.scrivi("salvate", lista); return mostraUltime(); }
    return applica({ ...lista[+i] });
  }
  const togli = e.target.closest("[data-togli]");
  if (togli) { const f = { ...stato.filtri }; f[togli.dataset.togli] = ""; return applica(f); }
  const cart = e.target.closest(".cartella[data-percorso]");
  if (cart) apriCartella(cart.dataset.percorso);
});
$("ricerca").addEventListener("submit", (e) => { e.preventDefault(); $("risposta").hidden = true; applica(leggiForm()); });
// ------------------------------------------------------------------ domande all'archivio
async function chiediArchivio() {
  const q = $("q").value.trim();
  const box = $("risposta");
  if (q.length < 4) { $("q").focus(); return; }
  box.hidden = false;
  box.innerHTML = `<p class="tenue">${T("Cerco nelle schede e preparo la risposta…")}</p>`;
  try {
    const r = await api("/api/chiedi", { q });
    const testo = esc(r.risposta).replace(/\[(\d{1,2})\]/g, (m, n) => {
      const f = r.foto.find((x) => x.n === Number(n));
      return f ? `<button type="button" class="link cita" data-id="${esc(f.id_foto)}" title="${esc(f.titolo || "")}">[${n}]</button>` : m;
    });
    box.innerHTML = `<p>${testo.replace(/\n+/g, "</p><p>")}</p>` +
      (r.foto.length ? `<div class="miniature-citate">${r.foto.map((f) =>
        `<button type="button" class="cita" data-id="${esc(f.id_foto)}" title="${esc(f.titolo || "")}"><img loading="lazy" alt="${esc(f.titolo || "")}" src="/miniatura?id=${encodeURIComponent(f.id_foto)}"><span>[${f.n}]</span></button>`).join("")}</div>` : "") +
      `<p class="tecnico">${T("Risposta di {m} basata su {n} schede: controlla sulle foto.", { m: esc(r.modello), n: r.schede_lette || 0 })}</p>`;
  } catch (e) { box.innerHTML = `<p class="avviso">${T("Errore:")} ${esc(e.message)}</p>`; }
}
$("b-chiedi").addEventListener("click", chiediArchivio);
$("risposta").addEventListener("click", async (e) => {
  const b = e.target.closest(".cita");
  if (!b) return;
  // la foto citata si apre nel pannello: si cerca per cartella e si apre quella giusta
  const id = b.dataset.id;
  const cartella = id.includes("/") ? id.slice(0, id.lastIndexOf("/")) : "";
  applica({ cartella });
  for (let k = 0; k < 40; k++) {
    await new Promise((r) => setTimeout(r, 150));
    const i = stato.risultati.findIndex((x) => x.id_foto === id);
    if (i >= 0) { apri(i); break; }
  }
});
for (const c of ["modo", "categoria", "anno_da", "anno_a", "persona", "strumento", "risoluzione", "nitidezza", "ordine", "verificare"]) $(c).addEventListener("change", () => applica(leggiForm()));
$("altri").addEventListener("click", () => { stato.pagina++; cerca(false); });
$("chiudi").addEventListener("click", chiudi);
$("prec").addEventListener("click", () => apri(stato.aperta - 1));
$("succ").addEventListener("click", async () => {
  if (stato.aperta + 1 >= stato.risultati.length && stato.risultati.length < stato.totale) { stato.pagina++; await cerca(false); }
  apri(stato.aperta + 1);
});
$("p-simili").addEventListener("click", () => {
  const r = stato.risultati[stato.aperta];
  if (!r) return;
  chiudi(); stato.simili = { id: r.id_foto, nome: r.titolo || r.nome }; cerca(true);
});
$("ar-cambia").addEventListener("click", () => $("b-descrivi").click());
$("p-libro").addEventListener("click", () => {
  const r = stato.risultati[stato.aperta];
  if (r) alternaLibro(r.id_foto);
});
$("p-cartella").addEventListener("click", () => {
  const r = stato.risultati[stato.aperta];
  if (!r) return;
  chiudi(); applica({ cartella: r.cartella || "" });
});
$("p-copia").addEventListener("click", async () => {
  const s = stato.schedaAperta;
  if (!s) return;
  const testo = [s.titolo, s.descrizione, s.testi && T("Testi visibili") + ": " + s.testi, s.luogo && T("Luogo e periodo") + ": " + s.luogo,
    s.occasione && T("Occasione") + ": " + s.occasione, s.parole_chiave && T("Parole chiave") + ": " + s.parole_chiave, s.id_foto].filter(Boolean).join("\n");
  try { await navigator.clipboard.writeText(testo); $("p-copia").textContent = T("Copiata ✓"); }
  catch { $("p-copia").textContent = T("Copia non riuscita"); }
  setTimeout(() => { $("p-copia").textContent = T("Copia scheda"); }, 1500);
});
// ------------------------------------------------------------------ correggere una scheda
const CAMPI_CORREZIONE = [["titolo", "Titolo", 1], ["descrizione", "Descrizione", 6], ["testi", "Testi visibili", 2],
  ["luogo", "Luogo e periodo", 2], ["occasione", "Occasione", 1], ["categoria", "Categoria", 1],
  ["parole_chiave", "Parole chiave", 2]];
function apriCorrezione() {
  const s = stato.schedaAperta;
  if (!s) return;
  const cartelle = (s.cartella || "").split("/").filter(Boolean);
  const ultima = cartelle.length ? cartelle[cartelle.length - 1] : "";
  $("p-corpo").innerHTML = `<form id="f-correggi" class="correggi">` +
    CAMPI_CORREZIONE.map(([c, nome, righe]) => `<label>${T(nome)}` +
      (righe > 1 ? `<textarea name="${c}" rows="${righe}">${esc(s[c] || "")}</textarea>` : `<input name="${c}" type="text" value="${esc(s[c] || "")}">`) +
      `</label>`).join("") +
    (stato.info.rete && stato.info.rete.da_questo_computer && ultima ? `<fieldset class="ricorda"><legend>${T("Facoltativo: insegna a Labellula un nome delle tue cartelle")}</legend>
      <label>${T("Nome come compare nelle cartelle")}<input name="r-nome" type="text" placeholder="${esc(ultima)}"></label>
      <label>${T("Cosa significa")}<input name="r-spiegazione" type="text" placeholder="${T("es. casa dei nonni a Varzi")}"></label>
      <p class="tenue piccolo">${T("Vale per le prossime schede di tutte le cartelle con questo nome.")}</p></fieldset>` : "") +
    `<div class="p-azioni"><button type="submit" class="principale">${T("Salva")}</button>
      <button type="button" id="f-annulla">${T("Annulla")}</button><span id="f-esito" class="piccolo"></span></div></form>`;
  $("f-annulla").addEventListener("click", () => apri(stato.aperta));
  $("f-correggi").addEventListener("submit", async (e) => {
    e.preventDefault();
    const f = new FormData(e.target);
    const campi = {};
    for (const [c] of CAMPI_CORREZIONE) if ((f.get(c) || "") !== (s[c] || "")) campi[c] = f.get(c);
    try {
      if (Object.keys(campi).length) await invia("/api/scheda/correggi", { id: s.id_foto, campi });
      if (f.get("r-nome") && f.get("r-spiegazione"))
        await invia("/api/luoghi_noti", { nome: f.get("r-nome"), spiegazione: f.get("r-spiegazione") });
      Object.assign(stato.risultati[stato.aperta], campi);
      $("f-esito").textContent = T("Salvata ✓ Aggiorno la ricerca…");
      // l'indice si ricostruisce in sottofondo: si riapre la scheda quando contiene la correzione
      for (let k = 0; k < 40 && Object.keys(campi).length; k++) {
        await new Promise((r) => setTimeout(r, 500));
        const n = await api("/api/scheda", { id: s.id_foto }).catch(() => null);
        const norm = (x) => String(x || "").split(/\s+/).join(" ").trim().toLowerCase();
        if (n && n.corretta && Object.entries(campi).every(([c, v]) => norm(n[c]) === norm(v))) break;
      }
      apri(stato.aperta);
    } catch (err) { $("f-esito").textContent = T("Errore:") + " " + err.message; }
  });
}
$("p-correggi").addEventListener("click", apriCorrezione);
// ------------------------------------------------------------------ server acceso solo finché serve
// La pagina dice al server che è aperta; senza pagine (e senza lavori) il server si chiude da solo dopo pochi minuti.
setInterval(() => { fetch("/api/vivo", { cache: "no-store" }).catch(() => {}); }, 20000);
$("f-chiudi").addEventListener("click", async () => {
  if (!confirm(T("Chiudere Labellula? La ricerca non sarà più disponibile finché non la riapri con l'icona."))) return;
  try {
    await invia("/api/spegni");
    document.body.innerHTML = `<main class="chiusa"><h1>Labellula</h1><p>${T("Labellula è chiusa. Per riaprirla usa l'icona sul desktop.")}</p></main>`;
  } catch (e) { alert(T("Errore:") + " " + e.message); }
});
$("b-salva").addEventListener("click", () => {
  const f = stato.filtri;
  const salvate = memoria.leggi("salvate", []).filter((x) => JSON.stringify(x) !== JSON.stringify(f));
  salvate.unshift(f);
  memoria.scrivi("salvate", salvate.slice(0, 12));
  mostraUltime();
  $("b-salva").textContent = T("★ Salvata");
  setTimeout(() => { $("b-salva").textContent = T("☆ Salva ricerca"); }, 1500);
});
async function caricaModelli() {
  try {
    const r = await api("/api/modelli");
    const sel = $("c-modello");
    sel.length = 0;
    const nomi = r.modelli.map((m) => m.nome);
    if (r.attuale && !nomi.includes(r.attuale)) nomi.unshift(r.attuale);
    for (const m of r.modelli) sel.add(new Option(`${m.nome} (${m.parametri}, ${m.dimensione_gb} GB)`, m.nome));
    if (r.attuale && !r.modelli.some((m) => m.nome === r.attuale)) sel.add(new Option(`${r.attuale} (${T("non installato?")})`, r.attuale), 0);
    sel.value = r.attuale;
    $("c-modello-nota").textContent = r.modelli.length > 1
      ? T("Le schede riportano sempre il modello che le ha scritte.") : T("Altri modelli: «ollama pull <nome>» (es. gemma3:12b).");
  } catch { $("c-modello-nota").textContent = T("Ollama non risponde."); }
}
function mostraEsitoOllama(r, usato) {
  const el = $("c-ollama-esito");
  el.hidden = false;
  el.className = "rientro piccolo " + (r.ok ? "esito-ok" : "esito-ko");
  if (!r.ok) { el.textContent = "✗ " + (r.errore || T("Ollama non risponde.")); return; }
  const modelli = (r.modelli_visione || []).map((m) => m.nome).join(", ") || T("nessun modello che vede le immagini");
  el.textContent = "✓ " + T("Ollama {v} risponde su {u} (rete {r}). Modelli: {m}.", { v: r.versione, u: r.url, r: T(r.rete), m: modelli }) +
    (r.ricerca_significato ? "" : " " + T("Manca bge-m3 per la ricerca per significato.")) +
    (usato ? (r.modello ? " " + T("In uso con {m}.", { m: r.modello }) : "") : " " + T("Premi «Usa» per descrivere le foto con questo Ollama.")) +
    (r.avviso ? " ⚠ " + r.avviso : "");
}
async function provaOllama(usa) {
  const indirizzo = $("c-ollama").value.trim();
  $("c-ollama-esito").hidden = false;
  $("c-ollama-esito").className = "rientro piccolo";
  $("c-ollama-esito").textContent = T("Provo a raggiungere Ollama…");
  try {
    const r = await invia(usa ? "/api/ollama" : "/api/ollama/prova", { indirizzo, modello: $("c-modello").value });
    mostraEsitoOllama(r, usa);
    if (usa && r.ok) {
      await caricaFiltri();
      await caricaModelli();
      const locale = document.querySelector('input[name="motore"][value="locale"]');
      if (locale) { locale.disabled = false; locale.checked = true; }
    }
  } catch (e) {
    const vecchio = /non trovato|non disponibile in questo server/.test(e.message);
    mostraEsitoOllama({ ok: false, errore: vecchio
      ? T("Il server di Labellula aperto è una versione precedente: chiudi e riapri Labellula (doppio clic sull'icona), poi riprova.")
      : e.message });
  }
}
$("c-ollama-prova").addEventListener("click", () => provaOllama(false));
$("c-ollama-usa").addEventListener("click", () => provaOllama(true));
$("c-ollama").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); provaOllama(false); } });
// Il motore in uso è già scelto; senza scheda video adatta è il processore, che non chiede nessun codice.
function scegliMotore() {
  const voce = (v) => document.querySelector(`input[name="motore"][value="${v}"]`);
  const m = stato.info.motore, hw = stato.info.hardware || {};
  $("c-riga-remoto").hidden = m !== "remoto";
  voce("locale").disabled = m === "remoto" || (m !== "openai" && hw.verdetto === "insufficiente" && !stato.info.ollama_remoto);
  const scelto = m === "remoto" ? "remoto" : m === "processore" || voce("locale").disabled ? "processore" : "locale";
  voce(scelto).checked = true;
}
$("b-descrivi").addEventListener("click", () => {
  const u = stato.info.ollama_url || "";
  $("c-ollama").value = /localhost|127\.0\.0\.1/.test(u) ? "" : u.replace(/^http:\/\//, "").replace(/:11434$/, "");
  $("c-archivio-attuale").textContent = stato.info.archivio || "";
  $("c-versione").textContent = stato.info.prompt || "ultimo";
  const hw = stato.info.hardware || {};
  const nomi = { ok: "adatto", limite: "al limite", da_provare: "da provare", insufficiente: "non adatto" };
  $("c-hardware").hidden = !hw.verdetto;
  if (hw.verdetto) {
    $("c-hardware").textContent = T("Questo computer{s}: {v} per descrivere in locale.", { s: hw.schede ? " (" + hw.schede + ")" : "", v: T(nomi[hw.verdetto] || hw.verdetto) }) + " " +
      (hw.prova && hw.prova.secondi_a_foto ? T("Prova: {s} s a foto con {m}.", { s: hw.prova.secondi_a_foto, m: hw.prova.modello }) + " " : "") + (LINGUA === "it" ? (hw.consiglio || "") : "");
    if (stato.info.ollama_remoto) $("c-hardware").textContent += " " + T("Le foto vengono descritte dall'Ollama di un altro computer della rete ({u}).", { u: stato.info.ollama_url });
  }
  scegliMotore();
  caricaModelli();
  $("d-descrivi").showModal();
  apriCartella(memoria.leggi("cartella", "") || stato.info.archivio || "");
});
$("c-su").addEventListener("click", () => apriCartella(sfoglia.padre || ""));
$("c-vai").addEventListener("click", () => apriCartella($("c-percorso").value.trim()));
$("c-percorso").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); apriCartella($("c-percorso").value.trim()); } });
$("c-conta").addEventListener("click", contaFoto);
$("c-avvia").addEventListener("click", avviaLavoro);
$("c-archivio").addEventListener("click", impostaArchivio);
async function fermaLavoro(subito) {
  $("d-ferma").close();
  try { await invia("/api/lavoro/ferma", { subito }); } catch { /* niente */ }
  seguiLavoro();
}
$("l-ferma").addEventListener("click", () => $("d-ferma").showModal());
$("f-dopo").addEventListener("click", () => fermaLavoro(false));
$("f-subito").addEventListener("click", () => fermaLavoro(true));
$("l-chiudi").addEventListener("click", () => { $("lavoro").hidden = true; $("fascia-testo").hidden = false; });
const GUIDA = "https://github.com/dinobaldi/labellula/blob/main/docs/GUIDA.md";
function mostraRete(r) {
  if (!r || !r.da_questo_computer) return;
  const indirizzi = (r.indirizzi || []).map((ip) => `http://${ip}:${r.porta}`).join("  oppure  ");
  $("r-stato").innerHTML = r.attiva && r.password
    ? T("<b>Attivo.</b> Dal telefono, sulla stessa Wi-Fi, apri: <b>{i}</b>", { i: esc(indirizzi) })
    : r.configurata && !r.attiva ? T("Impostato: chiudi e riapri Labellula (icona sul desktop) per attivarlo.")
    : !r.configurata && r.attiva ? T("Disattivato: chiudi e riapri Labellula per chiudere l'accesso dalla rete.")
    : T("Non attivo: la ricerca si apre solo da questo computer.");
  $("r-disattiva").hidden = !r.configurata;
  $("r-attiva").textContent = r.configurata ? T("Cambia la password") : T("Attiva l'accesso dalla rete");
}
async function impostaRete(attiva) {
  const p1 = $("r-password").value, p2 = $("r-conferma").value;
  const esito = $("r-esito");
  esito.hidden = false;
  if (attiva && (p1 || !stato.info.rete.password)) {
    if (p1.length < 8) { esito.textContent = T("La password deve avere almeno 8 caratteri."); return; }
    if (p1 !== p2) { esito.textContent = T("Le due password non coincidono."); return; }
  }
  try {
    const r = await invia("/api/rete", { attiva, password: attiva ? p1 : "" });
    if (!r.ok) { esito.textContent = r.errore; return; }
    $("r-password").value = $("r-conferma").value = "";
    stato.info.rete = r;
    mostraRete(r);
    esito.textContent = r.riavvio
      ? T("Salvato. Chiudi e riapri Labellula (doppio clic sull'icona) per applicare. La prima volta il firewall può chiedere il permesso: consentilo sulle reti private.")
      : T("Salvato.");
  } catch (e) { esito.textContent = T("Errore:") + " " + e.message; }
}
$("r-attiva").addEventListener("click", () => impostaRete(true));
$("r-disattiva").addEventListener("click", () => impostaRete(false));
function apriAiuto() { document.querySelectorAll("dialog[open]").forEach((d) => d.close()); $("a-guida").href = GUIDA; $("d-aiuto").showModal(); }
$("b-aiuto").addEventListener("click", apriAiuto);
document.addEventListener("click", (e) => { if (e.target.closest(".apri-aiuto")) apriAiuto(); });
// Il piede dice dove vanno le foto da descrivere: «nessuna foto lascia la macchina» vale solo con l'Ollama locale.
// Versione nel piede e, se su GitHub c'è una versione più nuova, un avviso (controllo al massimo una volta al giorno).
async function controllaAggiornamento(info) {
  const v = $("f-versione");
  v.textContent = "Labellula " + (info.versione || "");
  v.title = T("Versioni e novità");
  let a;
  try { a = await api("/api/aggiornamento"); } catch { return; }
  if (!a || !a.nuova) return;
  v.textContent = T("Labellula {a} · disponibile la {n}", { a: a.attuale, n: a.ultima });
  v.href = a.url;
  v.classList.add("nuova");
  v.title = T("Novità e come aggiornare");
  if (!info.in_demo && !info.archivio_mancante && !info.riavvio_necessario) {
    $("fascia-testo").hidden = false;
    $("fascia-testo").innerHTML = T("<b>È disponibile Labellula {n}</b> (tu hai la {a}): <a href=\"{u}\" target=\"_blank\" rel=\"noopener\">novità</a> · per aggiornare scarica di nuovo il progetto e rilancia l'installatore, oppure <code>git pull</code> (guida §9).",
      { n: esc(a.ultima), a: esc(a.attuale), u: esc(a.url) });
  }
}

function aggiornaPiede(info) {
  $("piede-privacy").textContent =
    info.motore === "remoto" ? T("Elaborazione remota attiva: al servizio arriva solo una copia ridotta delle foto, senza metadati, che non viene salvata. Ricerca e schede restano su questo computer.")
    : info.motore === "openai" ? T("Le foto da descrivere vanno al servizio configurato (copia ridotta, senza metadati). Ricerca e schede restano su questo computer.")
    : info.ollama_remoto ? T("Le foto da descrivere vanno all'Ollama di un altro computer della tua rete. Ricerca e schede restano su questo computer.")
    : T("Tutto gira su questo computer: nessuna foto lascia la macchina.");
}
// Stato del servizio: ogni GPU (solo il modello della scheda) libera, al lavoro, in pausa o spenta, e la coda.
function mostraServizio(s) {
  const el = $("cr-servizio");
  if (!s || !s.gpu) { el.hidden = !s; if (s === null) el.textContent = T("Stato del servizio non disponibile."); return; }
  const icona = { "libera": "🟢", "al lavoro": "🟡", "in pausa": "🟠", "spenta": "⚫" };
  const righe = s.gpu.map((g) => `<li>${icona[g.stato] || "⚪"} <b>${esc(g.gpu)}</b>: ${esc(T(g.stato))}` +
    (g.motivo ? ` (${esc(T(g.motivo))})` : "") + "</li>").join("");
  const pronte = s.gpu.filter((g) => g.stato === "libera" || g.stato === "al lavoro").length;
  const attesa = s.attesa_stimata_s ? " " + T("Attesa stimata: {d}.", { d: durata(s.attesa_stimata_s) }) : "";
  el.innerHTML = `<b>${T("Stato del servizio")}</b><ul class="servizio">${righe || "<li>" + T("Nessuna GPU collegata in questo momento.") + "</li>"}</ul>` +
    T("Foto in coda: {n}.", { n: s.in_coda }) + attesa + (pronte ? "" : " " + T("Ora nessuna GPU è disponibile: le foto aspettano che se ne liberi una."));
  el.hidden = false;
}
function mostraRemoto(r) {
  if ("servizio" in r) mostraServizio(r.servizio);
  const el = $("cr-stato");
  el.hidden = false;
  el.className = "piccolo " + (r.errore ? "esito-ko" : r.attivo ? "esito-ok" : "");
  $("cr-locale").hidden = !r.attivo;
  if (r.errore) { el.textContent = "✗ " + r.errore; return; }
  el.textContent = r.attivo
    ? "✓ " + T("Elaborazione remota attiva (codice {c}).", { c: r.codice }) + (r.crediti != null ? " " + T("Crediti rimasti: {n}.", { n: r.crediti }) : "") +
      (r.scade ? " " + T("Valido fino al {d}.", { d: new Date(r.scade + "T12:00").toLocaleDateString(LOCALE) }) : "")
    : (r.codice ? T("Codice salvato ({c}), elaborazione remota non attiva.", { c: r.codice }) : "");
  if (!el.textContent) el.hidden = true;
}
async function usaRemoto(attiva) {
  $("cr-stato").hidden = false; $("cr-stato").className = "piccolo"; $("cr-stato").textContent = T("Controllo il codice…");
  try {
    const r = await invia("/api/remoto", { codice: $("cr-codice").value.trim(), attiva });
    mostraRemoto(r);
    if (r.ok) { $("cr-codice").value = ""; stato.info.motore = r.motore || (r.attivo ? "remoto" : "ollama"); scegliMotore(); aggiornaPiede(stato.info); }
  } catch (e) { mostraRemoto({ errore: e.message }); }
}
$("cr-usa").addEventListener("click", () => usaRemoto(true));
$("cr-locale").addEventListener("click", () => usaRemoto(false));
$("cr-codice").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); usaRemoto(true); } });
$("c-apri-crediti").addEventListener("click", () => $("b-crediti").click());
// ------------------------------------------------------------------ suggerimenti (vanno al servizio, che apre una issue)
$("f-suggerimenti").addEventListener("click", async () => {
  $("s-stato").textContent = ""; $("s-stato").className = "piccolo"; $("s-invia").disabled = false;
  $("s-codice-riga").hidden = true;
  $("d-suggerimenti").showModal();
  $("s-testo").focus();
  try { const r = await api("/api/remoto"); $("s-codice-riga").hidden = !r.codice || (stato.info.rete && stato.info.rete.da_questo_computer === false); } catch { /* niente */ }
});
$("s-invia").addEventListener("click", async () => {
  const testo = $("s-testo").value.trim();
  if (testo.length < 5) { $("s-stato").textContent = T("Scrivi almeno qualche parola."); return; }
  $("s-invia").disabled = true; $("s-stato").className = "piccolo"; $("s-stato").textContent = T("Invio…");
  try {
    await invia("/api/suggerimento", { testo, email: $("s-email").value.trim(), lingua: LINGUA,
      con_codice: !$("s-codice-riga").hidden && $("s-codice").checked });
    $("s-stato").className = "piccolo esito-ok"; $("s-stato").textContent = "✓ " + T("Grazie! Il suggerimento è arrivato.");
    $("s-testo").value = "";
  } catch (e) { $("s-stato").className = "piccolo esito-ko"; $("s-stato").textContent = "✗ " + e.message; $("s-invia").disabled = false; }
});
$("b-crediti").addEventListener("click", async () => {
  const a = $("cr-acquista");
  if (stato.info.url_acquisto) { a.href = stato.info.url_acquisto; a.removeAttribute("aria-disabled"); $("cr-nota").textContent = ""; }
  else { a.removeAttribute("href"); a.setAttribute("aria-disabled", "true"); $("cr-nota").textContent = T("Per ricevere un codice scrivi a dino@compvter.it."); }
  $("cr-stato").hidden = true;
  $("d-crediti").showModal();
  try { mostraRemoto(await api("/api/remoto", { verifica: "1" })); } catch { /* niente */ }
});
document.addEventListener("keydown", (e) => {
  if (e.target.matches("input, select, textarea") || document.querySelector("dialog[open]")) return;
  if (e.key === "/" ) { e.preventDefault(); $("q").focus(); return; }
  if (e.key === "?") { apriAiuto(); return; }
  if ($("pannello").hidden) return;
  if (e.key === "Escape") chiudi();
  if (e.key === "ArrowLeft") $("prec").click();
  if (e.key === "ArrowRight") $("succ").click();
});
window.addEventListener("popstate", () => { stato.simili = null; stato.filtri = daHash(); scriviForm(stato.filtri); cerca(true); });

// ------------------------------------------------------------------ lingua
(() => {
  const sel = $("lingua");
  for (const [c, nome] of Object.entries(LINGUE)) sel.add(new Option(c.toUpperCase() + " · " + nome, c));
  sel.value = LINGUA;
  sel.addEventListener("change", async () => {
    const l = sel.value;
    try { localStorage.setItem("labellula.lingua", l); } catch { /* niente */ }
    if (stato.info.rete && stato.info.rete.da_questo_computer) {
      try {
        await invia("/api/lingua", { lingua: l });
        alert(T("Le nuove schede saranno scritte in {l}. Per riscrivere quelle esistenti: «＋ Descrivi foto» › «Aggiorna».", { l: LINGUE[l] }));
      } catch { /* la lingua della pagina cambia comunque */ }
    }
    location.reload();
  });
  traduciPagina();
})();

(async () => {
  try { await caricaFiltri(); } catch (e) { $("stato").textContent = T("Errore:") + " " + e.message; return; }
  stato.filtri = daHash();
  scriviForm(stato.filtri);
  mostraUltime();
  await caricaLibro();
  cerca(true);
  seguiLavoro();
})();
