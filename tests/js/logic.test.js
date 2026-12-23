'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const logic = require('../../docs/logic.js');

test('external links accept only https on allowlisted hosts', () => {
  assert.equal(logic.safeExternalUrl('https://zenmarket.jp/en/auction.aspx?itemCode=x1'), 'https://zenmarket.jp/en/auction.aspx?itemCode=x1');
  assert.equal(logic.safeExternalUrl('https://jp.mercari.com/item/m1'), 'https://jp.mercari.com/item/m1');
  for (const unsafe of [
    'javascript:alert(1)',
    '//evil.example/x',
    '/\\evil.example/x',
    'http://zenmarket.jp/x',
    'https://zenmarket.jp.evil.example/x',
    'https://evilzenmarket.jp/x',
    ' data:text/html,<script>alert(1)</script>',
    null,
    42
  ]) {
    assert.equal(logic.safeExternalUrl(unsafe), null, String(unsafe));
  }
});

test('images fall back to the placeholder unless local or allowlisted', () => {
  assert.equal(logic.safeImageUrl('./assets/images/psp.svg'), './assets/images/psp.svg');
  assert.equal(logic.safeImageUrl('https://static.mercdn.net/item/1.jpg'), 'https://static.mercdn.net/item/1.jpg');
  assert.equal(logic.safeImageUrl('./assets/images/../../x.svg'), logic.PLACEHOLDER_IMAGE);
  assert.equal(logic.safeImageUrl('//evil.example/x.png'), logic.PLACEHOLDER_IMAGE);
  assert.equal(logic.safeImageUrl('" onerror="alert(1)'), logic.PLACEHOLDER_IMAGE);
});

test('formatters tolerate strings and missing numbers', () => {
  assert.equal(logic.formatPln('<img>'), '—');
  assert.equal(logic.formatJpy(undefined), '—');
  assert.equal(logic.formatPln(null), '—');
  assert.equal(logic.formatCountdown('not a date', Date.now()), null);
  assert.equal(logic.formatCountdown('2020-01-01T00:00:00Z', Date.now()), 'zakończona');
});

test('browser economics match the Python cases', { skip: !process.env.PARITY_CASES }, () => {
  const { meta, cases } = JSON.parse(fs.readFileSync(path.resolve(process.env.PARITY_CASES), 'utf8'));
  assert.ok(cases.length > 0);
  for (const item of cases) {
    const costs = logic.landedCost(item.price_jpy, item.category_id, meta);
    for (const key of Object.keys(item.costs)) {
      if (key in costs) assert.ok(Math.abs(costs[key] - item.costs[key]) <= 0.011, `${item.label} ${key}: ${costs[key]} vs ${item.costs[key]}`);
    }
    const scenarios = logic.scenarios(item.sale_pln, item.costs.landed_cost_pln, meta);
    for (const name of ['base', 'downside', 'upside']) {
      for (const key of ['sale_proceeds_pln', 'selling_fees_pln', 'return_allowance_pln', 'cash_contribution_pln', 'decision_contribution_pln']) {
        assert.ok(Math.abs(scenarios[name][key] - item.scenarios[name][key]) <= 0.011, `${item.label} ${name}.${key}: ${scenarios[name][key]} vs ${item.scenarios[name][key]}`);
      }
      assert.ok(Math.abs(scenarios[name].cash_roi_pct - item.scenarios[name].cash_roi_pct) <= 0.11, `${item.label} ${name}.cash_roi_pct`);
    }
  }
});

test('stale notice gives the age and says that scanning is paused', () => {
  assert.equal(logic.staleNotice(180, 180), '');
  assert.match(logic.staleNotice(181, 180), /3 h temu.*Skanowanie jest wstrzymane/);
  assert.match(logic.staleNotice(null, 180), /nieznany czas/);
});

test('low watchlist notice needs an explicit flag from the feed', () => {
  assert.equal(logic.lowWatchlistNotice({ available: 1, records: 99 }), '');
  assert.equal(logic.lowWatchlistNotice(undefined), '');
  assert.match(logic.lowWatchlistNotice({ available: 17, records: 99, running_low: true }), /17 z 99/);
});
