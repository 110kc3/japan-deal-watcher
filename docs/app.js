'use strict';

const L = window.DealLogic;
const PARCEL_KEY = 'jdw_parcel_v3';
const HIDDEN_KEY = 'jdw_hidden_v3';
const SHORTLIST_SIZE = 5;
const VERDICT_CLASS = { buy: 'verdict-buy', verify: 'verdict-verify', watch: 'verdict-watch', reject: 'verdict-reject' };
const IDENTITY_LABELS = { match: 'zgodny', uncertain: 'niepewny', mismatch: 'inny produkt' };
const VIEW_ORDER = ['opportunities', 'auctions', 'mercari', 'rejected', 'search_streams', 'finished_auctions'];

const state = {
  data: null,
  view: 'opportunities',
  category: 'all',
  query: '',
  sort: 'decision',
  batteryFreeOnly: false,
  showWatchlist: false,
  expanded: new Set(),
  hidden: new Set(readStored(HIDDEN_KEY, [])),
  parcel: readStored(PARCEL_KEY, []),
  calculatorRecord: null,
  returnFocusTo: null
};

const $ = (id) => document.getElementById(id);

function readStored(key, fallback) {
  try {
    const value = JSON.parse(localStorage.getItem(key));
    return Array.isArray(value) ? value : fallback;
  } catch (error) {
    return fallback;
  }
}

function store(key, value) {
  try {
    localStorage.setItem(key, JSON.stringify(value));
  } catch (error) {
    showToast('Nie udało się zapisać w pamięci przeglądarki.');
  }
}

function el(tag, attributes, children) {
  const node = document.createElement(tag);
  Object.entries(attributes || {}).forEach(([name, value]) => {
    if (value === null || value === undefined || value === false) return;
    if (name === 'class') node.className = value;
    else if (name === 'text') node.textContent = value;
    else if (name.startsWith('on')) node.addEventListener(name.slice(2), value);
    else node.setAttribute(name, value === true ? '' : String(value));
  });
  [].concat(children || []).forEach((child) => {
    if (child === null || child === undefined || child === false) return;
    node.append(child instanceof Node ? child : document.createTextNode(String(child)));
  });
  return node;
}

function externalLink(url, text, className) {
  const safe = L.safeExternalUrl(url);
  if (!safe) return null;
  return el('a', { href: safe, target: '_blank', rel: 'noopener noreferrer', class: className }, [text]);
}

function meta() {
  return state.data.meta;
}

function nowMs() {
  return Date.now();
}

function isStale(record) {
  const age = L.minutesSince(record.observed_at, nowMs());
  return age === null || age > meta().decision_rules.stale_after_minutes;
}

function visibleRecords() {
  return [...(state.data.auctions || []), ...(state.data.mercari_deals || [])];
}

function matchesFilters(record) {
  if (state.hidden.has(record.id)) return false;
  if (state.category !== 'all' && record.category_id !== state.category) return false;
  if (state.batteryFreeOnly && record.has_battery) return false;
  if (!state.query) return true;
  const haystack = [record.seller_title, record.model, record.category_name].join(' ').toLowerCase();
  return haystack.includes(state.query);
}

function sortRecords(records) {
  const sorted = [...records];
  if (state.sort === 'price') sorted.sort((a, b) => (a.price_jpy || 0) - (b.price_jpy || 0));
  if (state.sort === 'fresh') sorted.sort((a, b) => String(b.observed_at || '').localeCompare(String(a.observed_at || '')));
  return sorted;
}

function shortlist() {
  const byId = new Map(visibleRecords().map((record) => [record.id, record]));
  return meta().shortlist_ids.map((id) => byId.get(id)).filter(Boolean).filter(matchesFilters);
}

function watchlist() {
  const shortlisted = new Set(meta().shortlist_ids);
  return visibleRecords().filter((record) => !shortlisted.has(record.id) && matchesFilters(record));
}

function verdictChip(record) {
  const decision = record.decision;
  const stale = isStale(record);
  const label = stale && decision.verdict === 'buy' ? 'Do sprawdzenia (dane nieaktualne)' : decision.verdict_label;
  return el('span', { class: `chip ${VERDICT_CLASS[stale && decision.verdict === 'buy' ? 'verify' : decision.verdict]}` }, [label]);
}

function freshnessText(record) {
  const age = L.formatAge(L.minutesSince(record.observed_at, nowMs()));
  const prefix = record.source === 'yahoo' ? 'Yahoo' : 'Mercari';
  return `${prefix} · sprawdzono ${age}`;
}

function metric(label, value, className) {
  return el('span', { class: 'metric' }, [el('span', { class: 'metric-label', text: label }), el('strong', { class: className, text: value })]);
}

function contributionClass(value) {
  if (value === null || value === undefined) return '';
  return value >= 0 ? 'positive' : 'negative';
}

function recordCard(record) {
  const decision = record.decision;
  const expanded = state.expanded.has(record.id);
  const detailsId = `details-${record.id}`;
  const countdown = record.ends_at ? L.formatCountdown(record.ends_at, nowMs()) : null;
  const primary = externalLink(record.links.primary_url, record.source === 'yahoo' ? 'Licytuj ↗' : 'ZenMarket ↗', 'button');
  const image = el('img', { class: 'thumb', src: L.safeImageUrl(record.image_url), alt: '', loading: 'lazy', width: 64, height: 64 });
  image.addEventListener('error', () => { image.src = L.PLACEHOLDER_IMAGE; }, { once: true });

  return el('article', { class: 'card', id: `card-${record.id}` }, [
    el('div', { class: 'card-summary' }, [
      image,
      el('div', { class: 'card-info' }, [
        el('div', { class: 'card-meta' }, [
          verdictChip(record),
          el('span', { class: isStale(record) ? 'meta-text stale' : 'meta-text', 'data-freshness-id': record.id, text: freshnessText(record) }),
          countdown ? el('span', { class: 'meta-text countdown', 'data-ends-at': record.ends_at, text: `koniec za ${countdown}` }) : null
        ]),
        el('h3', { class: 'card-title', title: record.seller_title || record.model, text: record.seller_title || 'Brak tytułu sprzedawcy' }),
        el('p', { class: 'card-target', text: `Cel: ${record.model}` }),
        el('div', { class: 'metrics' }, [
          metric('Cena', L.formatJpy(record.price_jpy)),
          metric('Koszt w PL', L.formatPln(record.landed_cost_pln)),
          metric('Wkład', L.formatPln(record.est_margin_pln, true), contributionClass(record.est_margin_pln)),
          metric('Pesymist.', L.formatPln(record.downside_margin_pln, true), contributionClass(record.downside_margin_pln)),
          metric('Limit', L.formatJpy(decision.max_bid_jpy))
        ])
      ])
    ]),
    el('div', { class: 'card-actions' }, [
      primary,
      el('button', { type: 'button', class: 'button secondary', 'aria-expanded': String(expanded), 'aria-controls': detailsId, onclick: () => toggleDetails(record.id) }, [expanded ? 'Ukryj szczegóły' : 'Szczegóły']),
      el('button', { type: 'button', class: 'button ghost', 'aria-label': `Ukryj ofertę ${record.seller_title || record.model}`, onclick: () => hideRecord(record.id) }, ['Ukryj'])
    ]),
    expanded ? recordDetails(record, detailsId) : null
  ]);
}

function list(items, className) {
  const entries = items.filter(Boolean);
  if (!entries.length) return null;
  return el('ul', { class: className }, entries.map((item) => el('li', { text: item })));
}

function factRows(rows) {
  return el('dl', { class: 'facts' }, rows.flatMap(([label, value]) => [
    el('dt', { text: label }),
    el('dd', { text: value })
  ]));
}

function definitionRows(rows) {
  return el('dl', { class: 'breakdown' }, rows.flatMap(([label, value, className]) => [
    el('dt', { text: label }),
    el('dd', { class: className, text: value })
  ]));
}

function scenarioRows(scenario) {
  return [
    ['Sprzedaż po targowaniu', L.formatPln(scenario.sale_proceeds_pln)],
    ['Koszt w PL', `−${L.formatPln(scenario.landed_cost_pln)}`],
    ['Prowizje sprzedaży', `−${L.formatPln(scenario.selling_fees_pln)}`],
    ['Pakowanie i dostawa', `−${L.formatPln(scenario.delivery_packing_pln)}`],
    ['Rezerwa na zwroty', `−${L.formatPln(scenario.return_allowance_pln)}`],
    ['Twój czas', `−${L.formatPln(scenario.owner_time_cost_pln)}`],
    ['Wkład', L.formatPln(scenario.decision_contribution_pln, true), contributionClass(scenario.decision_contribution_pln)]
  ];
}

function currentReasons(record) {
  if (!isStale(record)) return record.decision.reasons;
  const age = L.formatAge(L.minutesSince(record.observed_at, nowMs()));
  return [...record.decision.reasons, `Dane nieaktualne (sprawdzono: ${age}) – sprawdź, czy oferta jest nadal dostępna`];
}

function recordDetails(record, detailsId) {
  const decision = record.decision;
  const valuation = decision.valuation;
  const costs = decision.costs;
  const scenarios = decision.scenarios || {};
  const profile = meta().selling_profile;
  const sections = [
    el('h4', { text: 'Dlaczego taki werdykt' }),
    list(currentReasons(record), 'reasons') || el('p', { text: 'Wszystkie bramki spełnione.' }),
    decision.risks.length ? el('h4', { text: 'Ryzyka' }) : null,
    list(decision.risks, 'reasons'),
    el('h4', { text: 'Oferta' }),
    factRows([
      ['Tytuł sprzedawcy', record.seller_title || 'brak'],
      ['Zgodność z celem', `${IDENTITY_LABELS[decision.identity.status] || decision.identity.status} – ${decision.identity.reasons.join('; ')}`],
      ['Stan wg opisu', record.condition_badge || 'nieznany'],
      ['Obserwacja', record.observed_at || 'brak'],
      ['Koniec aukcji', record.ends_at || '—']
    ]),
    record.description_snippet ? el('p', { class: 'snippet', lang: 'ja', text: record.description_snippet }) : null,
    el('h4', { text: 'Wycena w Polsce' }),
    factRows([
      ['Podstawa', valuation.evidence_label],
      ['Wartość bazowa', L.formatPln(valuation.base_pln)],
      ['Potwierdzone sprzedaże', `${valuation.sold_sample_size} z ${valuation.window_days} dni (wymagane ${meta().decision_rules.min_sold_sample})`],
      ['Kanał sprzedaży', `${meta().channel_fees[profile.channel]?.name || profile.channel}${profile.confirmed ? '' : ' (założenie)'}`]
    ])
  ];
  if (costs) {
    sections.push(el('h4', { text: 'Koszt sprowadzenia' }), definitionRows([
      ['Cena', `${L.formatJpy(record.price_jpy)} (${L.formatPln(costs.price_pln_raw)})`],
      ['Wysyłka w Japonii', L.formatPln(costs.domestic_shipping_pln)],
      ['Prowizja ZenMarket', L.formatPln(costs.zenmarket_fee_pln)],
      ['Udział w wysyłce do PL', L.formatPln(costs.shipping_share_pln)],
      ['Opłata za doładowanie', L.formatPln(costs.deposit_fee_pln)],
      ['VAT importowy', L.formatPln(costs.vat_pln)],
      ['Razem', L.formatPln(costs.landed_cost_pln)]
    ]));
  }
  if (scenarios.base) {
    sections.push(
      el('h4', { text: 'Scenariusz bazowy' }), definitionRows(scenarioRows(scenarios.base)),
      el('h4', { text: 'Scenariusz pesymistyczny (−15% ceny, +10% kosztu)' }), definitionRows(scenarioRows(scenarios.downside))
    );
  }
  if (record.target_note) {
    sections.push(el('h4', { text: 'Notatka z listy obserwowanych (nie opis tej oferty)' }), el('p', { class: 'muted', text: record.target_note }));
  }
  sections.push(el('div', { class: 'link-row' }, [
    el('button', { type: 'button', class: 'pill-link', onclick: () => addToParcel(record) }, ['+ Do paczki']),
    externalLink(record.links.source_url, 'Oryginał ↗', 'pill-link'),
    externalLink(record.links.buyee_url, 'Buyee ↗', 'pill-link'),
    externalLink(record.links.allegro_search, 'Allegro (ceny ofert) ↗', 'pill-link'),
    externalLink(record.links.olx_search, 'OLX (ceny ofert) ↗', 'pill-link'),
    el('button', { type: 'button', class: 'pill-link', onclick: (event) => openCalculator(record, event.currentTarget) }, ['Przelicz'])
  ]));
  return el('section', { class: 'card-details', id: detailsId, 'aria-label': 'Szczegóły oferty' }, sections);
}

function emptyState(title, lines) {
  return el('div', { class: 'empty' }, [el('p', { class: 'empty-title', text: title }), ...lines.filter(Boolean).map((line) => el('p', { class: 'muted', text: line }))]);
}

function hiddenNotice() {
  if (!state.hidden.size) return null;
  return el('button', { type: 'button', class: 'button ghost', onclick: () => { state.hidden.clear(); store(HIDDEN_KEY, []); render(); } }, [`Przywróć ukryte (${state.hidden.size})`]);
}

function renderOpportunities(feed) {
  const top = shortlist().slice(0, SHORTLIST_SIZE);
  const watch = sortRecords(watchlist());
  const counts = meta().counts;
  if (top.length) {
    feed.append(el('h2', { class: 'section-title', text: 'Do sprawdzenia lub zakupu' }), ...top.map(recordCard));
  } else {
    feed.append(emptyState('Brak ofert do sprawdzenia', [
      `Sprawdzono ${counts.observed} ofert: ${counts.rejected} odrzucono (inny produkt, niedostępne, za drogie lub nieopłacalne), ${watch.length} ma cenę powyżej limitu.`,
      'To normalny wynik, gdy nic nie przechodzi bramek.'
    ]));
  }
  if (watch.length) {
    feed.append(el('button', { type: 'button', class: 'button secondary wide', 'aria-expanded': String(state.showWatchlist), onclick: () => { state.showWatchlist = !state.showWatchlist; render(); } }, [
      state.showWatchlist ? 'Ukryj obserwowane' : `Pokaż obserwowane – cena powyżej limitu (${watch.length})`
    ]));
    if (state.showWatchlist) feed.append(...watch.map(recordCard));
  }
  const notice = hiddenNotice();
  if (notice) feed.append(notice);
}

function renderSource(feed, records, emptyTitle, emptyLines) {
  const filtered = sortRecords(records.filter(matchesFilters));
  if (!filtered.length) {
    feed.append(emptyState(emptyTitle, emptyLines));
  } else {
    feed.append(...filtered.map(recordCard));
  }
  const notice = hiddenNotice();
  if (notice) feed.append(notice);
}

function renderRejected(feed) {
  const rows = (state.data.rejected || []).filter((item) => !state.query || [item.seller_title, item.model].join(' ').toLowerCase().includes(state.query));
  feed.append(el('p', { class: 'muted', text: 'Dostępne oferty Mercari z listy obserwowanych, których nie polecamy. Sprawdź powody, zanim zmienisz listę obserwowanych.' }));
  if (!rows.length) {
    feed.append(emptyState('Brak odrzuconych dostępnych ofert', []));
    return;
  }
  feed.append(...rows.map((item) => el('article', { class: 'card compact' }, [
    el('h3', { class: 'card-title', text: item.seller_title || 'Brak tytułu sprzedawcy' }),
    el('p', { class: 'card-target', text: `Cel: ${item.model} · ${L.formatJpy(item.price_jpy)}` }),
    list(item.reasons, 'reasons'),
    el('div', { class: 'link-row' }, [externalLink(item.links.primary_url, 'Otwórz ↗', 'pill-link')])
  ])));
}

function renderSearchStreams(feed) {
  const streams = (state.data.search_streams || []).filter((stream) => {
    if (state.category !== 'all' && stream.category_id !== state.category) return false;
    if (state.batteryFreeOnly && stream.has_battery) return false;
    return !state.query || String(stream.model).toLowerCase().includes(state.query);
  });
  feed.append(el('p', { class: 'muted', text: 'Gotowe wyszukiwania. Ceny z wyszukiwań nie są dowodem sprzedaży – oceniaj każdą ofertę osobno.' }));
  feed.append(...streams.map((stream) => el('article', { class: 'card compact' }, [
    el('h3', { class: 'card-title', text: stream.model }),
    el('p', { class: 'card-target', text: stream.category_name }),
    stream.sniping_tip ? el('p', { class: 'muted', text: stream.sniping_tip }) : null,
    el('div', { class: 'link-row' }, [
      externalLink(stream.links.primary_url, 'Yahoo – kończące się ↗', 'pill-link'),
      externalLink(stream.links.mercari_search, 'Mercari ↗', 'pill-link'),
      externalLink(stream.links.yahoo_closed_archive, 'Zakończone na Yahoo ↗', 'pill-link'),
      externalLink(stream.links.allegro_search, 'Allegro ↗', 'pill-link'),
      externalLink(stream.links.olx_search, 'OLX ↗', 'pill-link')
    ])
  ])));
}

function renderFinished(feed) {
  const entries = state.data.finished_auctions || [];
  if (!entries.length) {
    feed.append(emptyState('Brak zarchiwizowanych aukcji', ['Archiwizowane są tylko aukcje zaobserwowane na żywo. Ostatnia obserwowana oferta nie jest potwierdzoną ceną końcową.']));
    return;
  }
  feed.append(...entries.map((entry) => el('article', { class: 'card compact' }, [
    el('h3', { class: 'card-title', text: entry.seller_title || entry.model }),
    el('p', { class: 'card-target', text: `Ostatnia zaobserwowana oferta ${L.formatJpy(entry.last_observed_price_jpy)} · koniec ${entry.ended_at}` }),
    el('div', { class: 'link-row' }, [externalLink(entry.links.primary_url, 'ZenMarket ↗', 'pill-link')])
  ])));
}

function sourceEmptyLines(source) {
  const health = meta().source_health[source];
  if (source === 'yahoo') {
    return [
      `Rekordy Yahoo: ${health.records}, trwające: ${health.available}. Ostatnia obserwacja: ${health.last_observed_at || 'brak'}.`,
      'Aukcje Yahoo nie są obecnie pobierane automatycznie – użyj zakładki Wyszukiwania.'
    ];
  }
  return [`Mercari: sprawdzono ${health.observed} z ${health.records}, dostępnych ${health.available}, błędów ${health.fetch_errors}.`];
}

function render() {
  const feed = $('feed');
  feed.replaceChildren();
  if (state.view === 'opportunities') renderOpportunities(feed);
  if (state.view === 'auctions') renderSource(feed, state.data.auctions || [], 'Brak trwających aukcji', sourceEmptyLines('yahoo'));
  if (state.view === 'mercari') renderSource(feed, state.data.mercari_deals || [], 'Brak ofert Kup teraz', sourceEmptyLines('mercari'));
  if (state.view === 'rejected') renderRejected(feed);
  if (state.view === 'search_streams') renderSearchStreams(feed);
  if (state.view === 'finished_auctions') renderFinished(feed);
}

function showBanner(id, text) {
  const banner = $(id);
  if (banner.textContent !== text) banner.textContent = text;
  banner.hidden = !text;
}

function renderHeader() {
  const m = meta();
  const generatedAge = L.minutesSince(m.generated_at, nowMs());
  const mercariAge = L.minutesSince(m.source_health.mercari.last_observed_at, nowMs());
  const rate = `100 JPY = ${(m.exchange_rates.rate_jpy * 100).toFixed(2)} zł${m.exchange_rates.is_live ? '' : ' (kurs zapasowy)'}`;
  const profile = m.selling_profile.confirmed ? 'profil sprzedaży potwierdzony' : 'profil sprzedaży niepotwierdzony';
  $('freshness').textContent = `Dane ${L.formatAge(generatedAge)} · ${rate} · ${profile}`;
  showBanner('staleBanner', L.staleNotice(mercariAge, m.decision_rules.stale_after_minutes));
  showBanner('lowWatchlistBanner', L.lowWatchlistNotice(m.source_health.mercari));
  $('count-opportunities').textContent = String(m.shortlist_ids.length);
  $('count-auctions').textContent = String(m.counts.auctions);
  $('count-mercari').textContent = String(m.counts.mercari_deals);
  $('count-rejected').textContent = String((state.data.rejected || []).length);
}

function renderCategoryOptions() {
  const select = $('categorySelect');
  (state.data.categories || []).forEach((category) => {
    select.append(el('option', { value: category.id, text: category.name }));
  });
  const calcSelect = $('calcCategory');
  const names = new Map((state.data.categories || []).map((category) => [category.id, category.name]));
  Object.entries(meta().cost_model.category_shipping_shares).forEach(([id, share]) => {
    calcSelect.append(el('option', { value: id, text: `${names.get(id) || id} (wysyłka ${share} zł)` }));
  });
}

function setView(view) {
  if (!VIEW_ORDER.includes(view)) return;
  state.view = view;
  document.querySelectorAll('.tab').forEach((tab) => tab.setAttribute('aria-pressed', String(tab.dataset.view === view)));
  render();
}

function toggleDetails(id) {
  if (state.expanded.has(id)) state.expanded.delete(id);
  else state.expanded.add(id);
  render();
  const card = document.getElementById(`card-${id}`);
  const toggle = card && card.querySelector('[aria-controls]');
  if (toggle) toggle.focus();
}

function hideRecord(id) {
  state.hidden.add(id);
  store(HIDDEN_KEY, [...state.hidden]);
  render();
  showToast('Ukryto ofertę.');
}

function showToast(message) {
  const toast = $('toast');
  toast.textContent = message;
  toast.hidden = false;
  clearTimeout(showToast.timer);
  showToast.timer = setTimeout(() => { toast.hidden = true; }, 2400);
}

function parcelEntry(record) {
  return {
    id: record.id,
    title: record.seller_title || record.model,
    price_jpy: record.price_jpy,
    landed_cost_pln: record.landed_cost_pln,
    est_margin_pln: record.est_margin_pln,
    est_weight_g: record.est_weight_g,
    has_battery: Boolean(record.has_battery)
  };
}

function addToParcel(record) {
  if (state.parcel.some((item) => item.id === record.id)) {
    showToast('Ta oferta jest już w paczce.');
    return;
  }
  state.parcel.push(parcelEntry(record));
  store(PARCEL_KEY, state.parcel);
  updateParcelCount();
  showToast('Dodano do planowanej paczki.');
}

function updateParcelCount() {
  $('parcelCount').textContent = String(state.parcel.length);
}

function renderParcel() {
  const m = meta();
  const weight = L.parcelWeight(state.parcel, m.weight_config);
  const batteries = state.parcel.filter((item) => item.has_battery).length;
  const landed = state.parcel.reduce((sum, item) => sum + (L.toNumber(item.landed_cost_pln) || 0), 0);
  const contribution = state.parcel.reduce((sum, item) => sum + (L.toNumber(item.est_margin_pln) || 0), 0);
  const methods = Object.values(m.shipping_methods).map((method) => {
    const jpy = L.shippingCostJpy(method, weight.total);
    return [`${method.name}`, jpy === null ? 'niedostępna dla tej wagi' : `${L.formatJpy(jpy)} (${L.formatPln(jpy * m.exchange_rates.rate_jpy)})`];
  });
  $('parcelSummary').replaceChildren(definitionRows([
    ['Pozycje', String(state.parcel.length)],
    ['Waga z kartonem (szac.)', `${weight.total} g`],
    ['Urządzenia z Li-Ion', `${batteries}${batteries > 2 ? ' – sprawdź limity przewoźnika' : ''}`, batteries > 2 ? 'negative' : ''],
    ['Suma kosztów w PL (z udziałami wysyłki)', L.formatPln(landed)],
    ['Suma wkładu bazowego', L.formatPln(contribution, true), contributionClass(contribution)],
    ...methods
  ]));
  const items = $('parcelItems');
  items.replaceChildren(...state.parcel.map((item) => el('li', { class: 'parcel-item' }, [
    el('span', { text: `${item.title} · ${L.formatJpy(item.price_jpy)} · ~${item.est_weight_g || m.weight_config.default_item_weight_g} g${item.has_battery ? ' · Li-Ion' : ''}` }),
    el('button', { type: 'button', class: 'button ghost', 'aria-label': `Usuń ${item.title}`, onclick: () => removeFromParcel(item.id) }, ['Usuń'])
  ])));
  if (!state.parcel.length) items.append(el('li', { class: 'muted', text: 'Paczka jest pusta.' }));
}

function removeFromParcel(id) {
  state.parcel = state.parcel.filter((item) => item.id !== id);
  store(PARCEL_KEY, state.parcel);
  updateParcelCount();
  renderParcel();
}

function openDialog(dialog, opener) {
  state.returnFocusTo = opener || document.activeElement;
  dialog.showModal();
}

function restoreFocus() {
  if (state.returnFocusTo && document.contains(state.returnFocusTo)) state.returnFocusTo.focus();
}

function openCalculator(record, opener) {
  state.calculatorRecord = record || null;
  if (record) {
    $('calculatorSubject').textContent = record.seller_title || record.model;
    $('calcPrice').value = record.price_jpy || 0;
    $('calcSale').value = Math.round(record.decision.valuation.base_pln || 0);
    $('calcCategory').value = record.category_id in meta().cost_model.category_shipping_shares ? record.category_id : $('calcCategory').options[0].value;
  } else {
    $('calculatorSubject').textContent = 'Wpisz cenę w Japonii i spodziewaną cenę sprzedaży w Polsce.';
  }
  runCalculator();
  openDialog($('calculatorDialog'), opener);
}

function runCalculator() {
  const m = meta();
  const price = Math.max(0, L.toNumber($('calcPrice').value) || 0);
  const sale = Math.max(0, L.toNumber($('calcSale').value) || 0);
  const costs = L.landedCost(price, $('calcCategory').value, m);
  const result = L.scenarios(sale, costs.landed_cost_pln, m);
  const profile = m.selling_profile;
  $('calcBreakdown').replaceChildren(...definitionRows([
    ['Cena', L.formatPln(costs.price_pln_raw)],
    ['Opłaty ZenMarket i wysyłka w JP', L.formatPln(costs.domestic_shipping_pln + costs.zenmarket_fee_pln)],
    ['Udział w wysyłce do PL', L.formatPln(costs.shipping_share_pln)],
    ['Doładowanie + VAT', L.formatPln(costs.deposit_fee_pln + costs.vat_pln)],
    ['Koszt w PL', L.formatPln(costs.landed_cost_pln)],
    ['Wkład bazowy', L.formatPln(result.base.decision_contribution_pln, true), contributionClass(result.base.decision_contribution_pln)],
    ['Wkład pesymistyczny', L.formatPln(result.downside.decision_contribution_pln, true), contributionClass(result.downside.decision_contribution_pln)],
    ['ROI gotówkowe', `${result.base.cash_roi_pct.toFixed(1)}%`]
  ]).childNodes);
  const failures = [];
  if (result.base.decision_contribution_pln < profile.min_contribution_pln) failures.push(`wkład poniżej ${profile.min_contribution_pln} zł`);
  if (result.base.cash_roi_pct < profile.min_cash_roi_pct) failures.push(`ROI poniżej ${profile.min_cash_roi_pct}%`);
  if (result.downside.decision_contribution_pln < 0) failures.push('strata w scenariuszu pesymistycznym');
  $('calcVerdict').textContent = failures.length ? `Nie spełnia progów: ${failures.join(', ')}.` : 'Spełnia progi opłacalności. Tożsamość, stan i dowody sprzedaży sprawdź osobno.';
  $('calcVerdict').className = `calc-verdict ${failures.length ? 'negative' : 'positive'}`;
  return { price, costs, result };
}

function addCalculationToParcel() {
  const { price, costs, result } = runCalculator();
  const record = state.calculatorRecord;
  const entry = {
    id: record ? record.id : `calc-${Date.now()}`,
    title: record ? (record.seller_title || record.model) : `Własna kalkulacja (${L.formatJpy(price)})`,
    price_jpy: price,
    landed_cost_pln: costs.landed_cost_pln,
    est_margin_pln: result.base.decision_contribution_pln,
    est_weight_g: record ? record.est_weight_g : meta().weight_config.category_weights[$('calcCategory').value],
    has_battery: record ? Boolean(record.has_battery) : false
  };
  if (state.parcel.some((item) => item.id === entry.id)) {
    showToast('Ta oferta jest już w paczce.');
    return;
  }
  state.parcel.push(entry);
  store(PARCEL_KEY, state.parcel);
  updateParcelCount();
  showToast('Dodano do planowanej paczki.');
}

function refreshCountdowns() {
  document.querySelectorAll('.countdown[data-ends-at]').forEach((node) => {
    const text = L.formatCountdown(node.dataset.endsAt, nowMs());
    node.textContent = text === 'zakończona' ? 'aukcja zakończona' : `koniec za ${text}`;
  });
}

function refreshFreshness() {
  const byId = new Map(visibleRecords().map((record) => [record.id, record]));
  document.querySelectorAll('[data-freshness-id]').forEach((node) => {
    const record = byId.get(node.dataset.freshnessId);
    if (!record) return;
    node.textContent = freshnessText(record);
    node.classList.toggle('stale', isStale(record));
    const chip = node.parentElement.querySelector('.chip');
    if (chip) chip.replaceWith(verdictChip(record));
  });
}

function bindControls() {
  document.querySelectorAll('.tab').forEach((tab) => tab.addEventListener('click', () => setView(tab.dataset.view)));
  $('searchInput').addEventListener('input', (event) => { state.query = event.target.value.trim().toLowerCase(); render(); });
  $('categorySelect').addEventListener('change', (event) => { state.category = event.target.value; render(); });
  $('sortSelect').addEventListener('change', (event) => { state.sort = event.target.value; render(); });
  $('batteryFreeToggle').addEventListener('change', (event) => { state.batteryFreeOnly = event.target.checked; render(); });
  $('openCalculatorButton').addEventListener('click', (event) => openCalculator(null, event.currentTarget));
  $('openParcelButton').addEventListener('click', (event) => { renderParcel(); openDialog($('parcelDialog'), event.currentTarget); });
  ['calcPrice', 'calcSale', 'calcCategory'].forEach((id) => $(id).addEventListener('input', runCalculator));
  $('calcAddToParcel').addEventListener('click', addCalculationToParcel);
  $('clearParcel').addEventListener('click', () => { state.parcel = []; store(PARCEL_KEY, []); updateParcelCount(); renderParcel(); });
  ['calculatorDialog', 'parcelDialog'].forEach((id) => {
    const dialog = $(id);
    dialog.addEventListener('close', restoreFocus);
    dialog.addEventListener('click', (event) => { if (event.target === dialog) dialog.close(); });
  });
}

function applyUrlView() {
  const view = new URLSearchParams(window.location.search).get('tab');
  if (view) setView(view);
}

async function loadFeed() {
  try {
    const response = await fetch('./data/deals.json', { cache: 'no-store' });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    state.data = await response.json();
  } catch (error) {
    $('freshness').textContent = 'Nie udało się wczytać danych.';
    $('feed').replaceChildren(emptyState('Brak danych', [`Błąd: ${error.message}`]));
    return;
  }
  renderCategoryOptions();
  renderHeader();
  updateParcelCount();
  applyUrlView();
  render();
  setInterval(() => { renderHeader(); refreshCountdowns(); refreshFreshness(); }, 30000);
}

if ('serviceWorker' in navigator) {
  navigator.serviceWorker.register('./sw.js').catch(() => {});
}
bindControls();
loadFeed();
