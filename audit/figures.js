/* AI 模型价格库 · 页面数字回填
 * 取站内当日快照 /price/site/feed.json，回填所有 [data-fig] 节点。
 * 约定：
 *   - 在 <tr data-mid="模型id"> 内的 [data-fig]，自动用该行模型；
 *   - 其它位置的 [data-fig] 可自带 data-mid="模型id"；
 *   - 无模型上下文的用页面级 key：count / paid / vendors / date / curCost / recCost / minCost。
 * 任何失败都静默退出，页面保留写死的静态值（宁可旧，不留空）。
 */
(function () {
  var FEED = '/price/site/feed.json';
  var P = (window.PRICELIB = {
    ready: false, date: '', count: 0, paid: 0, vendors: 0, ctx100k: 0,
    m: {}, base: null, mix: null, baseId: 'openai/gpt-6.2-sol'
  });

  function usd(x) { return '$' + x.toFixed(2); }
  function num(x) { return String(Math.round(x * 10000) / 10000); }
  function cost(m) { return 70 * m.i + 30 * m.o; }

  function fill() {
    var bm = P.m[P.baseId];
    if (bm) P.base = cost(bm);
    var light = P.m['deepseek/deepseek-v4.1-flash'];
    if (light && P.base !== null) P.mix = 0.7 * cost(light) + 0.3 * P.base;

    document.querySelectorAll('[data-fig]').forEach(function (el) {
      try {
        var key = el.getAttribute('data-fig');
        var tr = el.closest ? el.closest('tr[data-mid]') : null;
        var mid = (tr && tr.getAttribute('data-mid')) || el.getAttribute('data-mid');
        var m = mid ? P.m[mid] : null;
        if (mid === '__mix__' && P.mix !== null) {
          var cm = P.mix;
          if (key === 'cost') el.textContent = usd(cm);
          else if (key === 'save') el.textContent = (P.base !== null) ? usd(P.base - cm) : '\u2014';
          else if (key === 'pct') el.textContent = (P.base !== null) ? '-' + (100 * (P.base - cm) / P.base).toFixed(1) + '%' : '';
          else if (key === 'vs') el.textContent = (P.base !== null && cm < P.base) ? '\u7701 ' + (100 * (P.base - cm) / P.base).toFixed(1) + '%' : '\u2014';
        } else if (m) {
          var c = cost(m);
          if (key === 'io') el.textContent = num(m.i) + ' / ' + num(m.o);
          else if (key === 'ratio') el.textContent = (m.o / m.i).toFixed(2) + '\u00d7';
          else if (key === 'ctx') el.textContent = Math.round(m.ctx / 1000) + 'k';
          else if (key === 'cost') el.textContent = usd(c);
          else if (key === 'save') el.textContent = (P.base !== null && c < P.base) ? usd(P.base - c) : '\u2014';
          else if (key === 'pct') el.textContent = (P.base !== null && c < P.base) ? '-' + (100 * (P.base - c) / P.base).toFixed(1) + '%' : '';
          else if (key === 'pctN') el.textContent = (P.base !== null && c < P.base) ? (100 * (P.base - c) / P.base).toFixed(1) : '';
          else if (key === 'vs') {
            if (mid === P.baseId) el.textContent = '\u2014';
            else if (P.base !== null && c < P.base) el.textContent = '\u7701 ' + (100 * (P.base - c) / P.base).toFixed(1) + '%';
            else if (P.base !== null && Math.abs(c - P.base) < 0.005) el.textContent = '0%';
            else el.textContent = '\u2014';
          }
        } else {
          if (key === 'count') el.textContent = P.count;
          else if (key === 'paid') el.textContent = P.paid;
          else if (key === 'vendors') el.textContent = P.vendors;
          else if (key === 'ctx100k') el.textContent = P.ctx100k;
          else if (key === 'date') el.textContent = P.date;
          else if (key === 'curCost' && P.base !== null) el.textContent = usd(P.base);
          else if (key === 'recCost' && P.mix !== null) el.textContent = usd(P.mix);
          else if (key === 'recSave' && P.mix !== null && P.base !== null) el.textContent = usd(P.base - P.mix);
          else if (key === 'recPct' && P.mix !== null && P.base !== null) el.textContent = (100 * (P.base - P.mix) / P.base).toFixed(1);
          else if (key === 'minCost' && P.m['deepseek/deepseek-v4.1-flash:batch']) el.textContent = usd(cost(P.m['deepseek/deepseek-v4.1-flash:batch']));
        }
      } catch (e) { /* 单节点失败不影响其它 */ }
    });
  }

  try {
    fetch(FEED, { cache: 'no-store' })
      .then(function (r) { return r.json(); })
      .then(function (f) {
        var ms = (f && f.models) || [];
        if (!ms.length) return;
        var v = {}, paid = 0, c100 = 0;
        ms.forEach(function (raw) {
          var m = { i: +raw.input_per_mtok_usd || 0, o: +raw.output_per_mtok_usd || 0, ctx: +raw.context || 0 };
          P.m[raw.id] = m;
          if (raw.vendor) v[raw.vendor] = 1;
          if (m.i > 0 && m.o > 0) paid++;
          if (m.ctx >= 100000) c100++;
        });
        P.count = ms.length; P.paid = paid; P.vendors = Object.keys(v).length;
        P.ctx100k = c100; P.date = f.generated_at || ''; P.ready = true;
        fill();
      })
      .catch(function () { /* 静默：保留静态值 */ });
  } catch (e) { /* 无 fetch 的旧浏览器：保留静态值 */ }
})();
