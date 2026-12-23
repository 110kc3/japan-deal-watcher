(function (root) {
  'use strict';

  const ALLOWED_HOSTS = ['zenmarket.jp', 'mercari.com', 'yahoo.co.jp', 'allegro.pl', 'olx.pl', 'buyee.jp', 'jauce.com', 'yimg.jp', 'mercdn.net'];
  const PLACEHOLDER_IMAGE = './assets/images/placeholder.svg';
  const SCENARIOS = {
    base: { sale: 1.0, cost: 1.0 },
    downside: { sale: 0.85, cost: 1.10 },
    upside: { sale: 1.10, cost: 1.0 }
  };

  function round2(value) {
    return Math.round((Number(value) + Number.EPSILON) * 100) / 100;
  }

  function isAllowedHost(hostname) {
    const host = String(hostname || '').toLowerCase();
    return ALLOWED_HOSTS.some((domain) => host === domain || host.endsWith('.' + domain));
  }

  function safeExternalUrl(url) {
    if (typeof url !== 'string' || !/^https:\/\//i.test(url.trim())) return null;
    try {
      const parsed = new URL(url.trim());
      if (parsed.protocol !== 'https:' || !isAllowedHost(parsed.hostname)) return null;
      return parsed.href;
    } catch (error) {
      return null;
    }
  }

  function safeImageUrl(url) {
    if (typeof url !== 'string') return PLACEHOLDER_IMAGE;
    const trimmed = url.trim();
    if (/^\.\/assets\/images\/[a-z0-9_-]+\.svg$/i.test(trimmed)) return trimmed;
    return safeExternalUrl(trimmed) || PLACEHOLDER_IMAGE;
  }

  function toNumber(value) {
    if (value === null || value === undefined || value === '' || typeof value === 'boolean') return null;
    const number = Number(value);
    return Number.isFinite(number) ? number : null;
  }

  function landedCost(priceJpy, categoryId, meta) {
    const model = meta.cost_model;
    const rateJpy = meta.exchange_rates.rate_jpy;
    const rateEur = meta.exchange_rates.rate_eur;
    const shares = model.category_shipping_shares || {};
    const shippingShare = shares[categoryId] !== undefined ? shares[categoryId] : model.default_shipping_share_pln;
    const pricePln = round2(Math.max(0, priceJpy) * rateJpy);
    const domesticPln = round2(model.zenmarket_fee_jpy * rateJpy);
    const proxyPln = round2(model.zenmarket_fee_eur * rateEur);
    const basePurchase = round2(pricePln + domesticPln + proxyPln);
    const subtotal = round2(basePurchase + shippingShare);
    const deposit = round2(subtotal * model.deposit_rate);
    const vat = round2(subtotal * model.vat_rate);
    return {
      price_pln_raw: pricePln,
      domestic_shipping_pln: domesticPln,
      zenmarket_fee_pln: proxyPln,
      shipping_share_pln: shippingShare,
      deposit_fee_pln: deposit,
      vat_pln: vat,
      landed_cost_pln: round2(basePurchase + shippingShare + deposit + vat)
    };
  }

  function scenario(salePln, landedPln, profile, fees, multipliers) {
    const proceeds = Math.max(0, salePln * (1 - fees.haggling_discount_rate) * multipliers.sale);
    const landed = Math.max(0, landedPln * multipliers.cost);
    const sellingFees = proceeds * fees.commission_rate + fees.fixed_fee_pln;
    const returns = proceeds * profile.return_allowance_rate;
    const cash = proceeds - landed - sellingFees - profile.delivery_packing_pln - returns;
    const timeCost = profile.handling_hours * profile.owner_hourly_rate_pln;
    const committed = landed + profile.delivery_packing_pln;
    return {
      sale_proceeds_pln: round2(proceeds),
      landed_cost_pln: round2(landed),
      selling_fees_pln: round2(sellingFees),
      delivery_packing_pln: round2(profile.delivery_packing_pln),
      return_allowance_pln: round2(returns),
      cash_contribution_pln: round2(cash),
      owner_time_cost_pln: round2(timeCost),
      decision_contribution_pln: round2(cash - timeCost),
      cash_roi_pct: Math.round((committed > 0 ? cash / committed * 100 : 0) * 10) / 10
    };
  }

  function scenarios(salePln, landedPln, meta) {
    const profile = meta.selling_profile;
    const fees = meta.channel_fees[profile.channel] || meta.channel_fees.allegro_lokalnie;
    const result = {};
    Object.keys(SCENARIOS).forEach((name) => {
      result[name] = scenario(salePln, landedPln, profile, fees, SCENARIOS[name]);
    });
    return result;
  }

  function minutesSince(isoTime, nowMs) {
    const time = Date.parse(isoTime || '');
    if (!Number.isFinite(time)) return null;
    return Math.max(0, Math.floor((nowMs - time) / 60000));
  }

  function formatAge(minutes) {
    if (minutes === null) return 'nieznany czas';
    if (minutes < 60) return `${minutes} min temu`;
    if (minutes < 48 * 60) return `${Math.floor(minutes / 60)} h temu`;
    return `${Math.floor(minutes / 1440)} dni temu`;
  }

  function staleNotice(ageMinutes, staleAfterMinutes) {
    if (ageMinutes !== null && ageMinutes <= staleAfterMinutes) return '';
    return `Ostatnie sprawdzenie Mercari: ${formatAge(ageMinutes)}. Skan działa zwykle co 7–8 h, a czasem dopiero po ponad dobie. Oferty mogły się zmienić – sprawdź ofertę przed zakupem.`;
  }

  function lowWatchlistNotice(health) {
    if (!health || !health.running_low) return '';
    return `Lista obserwowanych się kończy: dostępnych jest ${health.available} z ${health.records} ofert Mercari. Aplikacja nie szuka nowych ofert – użyj zakładki Wyszukiwania.`;
  }

  function formatCountdown(endIso, nowMs) {
    const end = Date.parse(endIso || '');
    if (!Number.isFinite(end)) return null;
    const minutes = Math.floor((end - nowMs) / 60000);
    if (minutes <= 0) return 'zakończona';
    if (minutes < 60) return `${minutes} min`;
    if (minutes < 1440) return `${Math.floor(minutes / 60)} h ${minutes % 60} min`;
    return `${Math.floor(minutes / 1440)} d ${Math.floor((minutes % 1440) / 60)} h`;
  }

  function formatPln(value, signed) {
    const number = toNumber(value);
    if (number === null) return '—';
    const rounded = Math.round(number);
    return `${signed && rounded > 0 ? '+' : ''}${rounded.toLocaleString('pl-PL')} zł`;
  }

  function formatJpy(value) {
    const number = toNumber(value);
    return number === null ? '—' : `${Math.round(number).toLocaleString('pl-PL')} JPY`;
  }

  function parcelWeight(items, weightConfig) {
    const net = items.reduce((sum, item) => sum + (toNumber(item.est_weight_g) || weightConfig.default_item_weight_g), 0);
    const total = items.length ? net + weightConfig.outer_box_buffer_g : 0;
    return { net, total, aviaEligible: total <= weightConfig.avia_max_weight_g };
  }

  function shippingCostJpy(method, weightG) {
    if (weightG <= 0 || weightG > method.max_weight_g) return null;
    const steps = Math.max(0, Math.ceil((weightG - method.step_weight_g) / method.step_weight_g));
    return method.base_jpy + steps * method.step_jpy;
  }

  const api = {
    ALLOWED_HOSTS,
    PLACEHOLDER_IMAGE,
    round2,
    safeExternalUrl,
    safeImageUrl,
    toNumber,
    landedCost,
    scenarios,
    minutesSince,
    formatAge,
    staleNotice,
    lowWatchlistNotice,
    formatCountdown,
    formatPln,
    formatJpy,
    parcelWeight,
    shippingCostJpy
  };

  if (typeof module !== 'undefined' && module.exports) {
    module.exports = api;
  } else {
    root.DealLogic = api;
  }
})(typeof self !== 'undefined' ? self : this);
