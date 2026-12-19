# -*- coding: utf-8 -*-
"""给 /bill/ 页面加匿名浏览上报与「把账单发到邮箱」线索入口。幂等：已含 leadForm 的页面跳过。

用法：python3 scripts/patch_bill_lead.py [文件，默认 bill/index.html]
"""
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else 'bill/index.html'
MARK = 'id="leadForm"'

LEAD_OLD = ('<p class="lead">选一个你在用的模型，填月用量，30 秒算出每月在 AI 上花多少钱、含重试的真实成本，'
            '以及同模态更便宜的替代。全部在浏览器本地计算，不上传你的用量。</p>')
LEAD_NEW = ('<p class="lead">选一个你在用的模型，填月用量，30 秒算出每月在 AI 上花多少钱、含重试的真实成本，'
            '以及同模态更便宜的替代。计算全部在浏览器本地完成；页面只上报一次匿名浏览（不含身份、不种 cookie），'
            '留邮箱才会把邮箱和这笔账单交给我们。</p>')

HELPERS = """  var SB = 'https://br-witty-goat-8c4caec3.supabase.aidap-global.cn-beijing.volces.com';
  var SBKEY = 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZS1wbGF0Zm9ybSIsInJvbGUiOiJhbm9uIiwiZXhwIjozNjk0ODc3MjEwfQ.oe0fUebJkvBX1nOaOOt6ZWmZmLVj-rEMd-1LXttsjuA';
  var SID = (function(){ try{ var k = 'pv_sid', s = localStorage.getItem(k); if(!s){ s = Math.random().toString(36).slice(2) + Date.now().toString(36); localStorage.setItem(k, s); } return s; }catch(e){ return ''; } })();
  var REF = (function(){ try{ var q = (new URLSearchParams(location.search).get('src') || '').slice(0, 40); return q || (document.referrer ? new URL(document.referrer).hostname : ''); }catch(e){ return ''; } })();

  function post(table, body){
    try{
      return fetch(SB + '/rest/v1/' + table, {method: 'POST', keepalive: true,
        headers: {'apikey': SBKEY, 'Authorization': 'Bearer ' + SBKEY, 'Content-Type': 'application/json', 'Prefer': 'return=minimal'},
        body: JSON.stringify(body)});
    }catch(e){ return Promise.reject(e); }
  }
  function sendLead(model, inM, outM, withRetry, top){
    var em = ($('leadEmail').value || '').trim(), co = ($('leadCompany').value || '').trim(), msg = $('leadMsg');
    if(em.indexOf('@') < 1){ msg.textContent = '邮箱格式不对'; return; }
    var summary = 'bill|' + (model ? model.id : '') + '|' + Math.round(withRetry) + '|' + (top ? Math.round(top.cost) : '') + (co ? '|' + co : '');
    msg.textContent = '发送中…';
    post('subscribers', {email: em, path: location.pathname, ref: summary.slice(0, 80), ua: (navigator.userAgent || '').slice(0, 120)})
      .then(function(r){
        msg.textContent = r.ok ? ('已收到。我会把这笔账单和候选替代发到 ' + em + '，只发这一封。')
                               : (r.status === 409 ? '这个邮箱已经留过了，我按最新这笔账单回你。' : '提交失败，稍后再试。');
      })
      .catch(function(){ msg.textContent = '网络错误，稍后再试。'; });
  }
  function leadBox(){
    return '<div class="card" style="margin:14px 0 0;background:#0A0F15">' +
      '<div style="font-weight:600;margin-bottom:6px">把这笔账单发到我的邮箱</div>' +
      '<p class="note" style="margin:0 0 10px">只发这一封：你的月账单、候选替代，以及换模型前要自己核对的三件事。不发广告，不加入任何列表。</p>' +
      '<form id="leadForm" style="display:flex;gap:8px;flex-wrap:wrap;margin:0">' +
      '<input id="leadEmail" type="email" required placeholder="you@company.com" style="flex:1 1 220px;padding:10px 12px;background:#0B1118;border:1px solid var(--line);border-radius:8px;color:var(--tx);font-size:15px">' +
      '<input id="leadCompany" type="text" placeholder="公司（可不填）" style="flex:0 1 180px;padding:10px 12px;background:#0B1118;border:1px solid var(--line);border-radius:8px;color:var(--tx);font-size:15px">' +
      '<button type="submit" class="primary" style="padding:10px 18px">发送</button></form>' +
      '<p class="note" id="leadMsg" style="margin:8px 0 0">邮箱只用于回这一封账单。</p></div>';
  }
  post('pageviews', {path: location.pathname, ref: REF, ua: (navigator.userAgent || '').slice(0, 120), sid: SID}).catch(function(){});

"""

ANCHOR_PRESETS = '  var PRESETS = {'
ANCHOR_BOX = ("    h += '</div>';\n\n"
              "    h += '<div class=\"card\"><h2 style=\"margin-top:0\">保存一张账单图</h2>")
ANCHOR_WIRE = '    box.innerHTML = h;\n    drawCard('
ANCHOR_LI = '  <li>不做什么：不提供采购或投资建议；不判定 LiteLLM 与渠道哪一方正确；不把「便宜」当推荐。</li>'
LI_NEW = (ANCHOR_LI + '\n  <li>统计：页面加载时上报一次匿名浏览（路径、来源、UA 截断、本地随机访客号），'
          '不种 cookie、不取 IP；只有你主动留邮箱，我们才会收到邮箱。</li>')

s = open(PATH, encoding='utf-8').read()
if MARK in s:
    print('already patched')
    sys.exit(0)

missing = [name for name, anchor in (('lead', LEAD_OLD), ('presets', ANCHOR_PRESETS),
                                     ('box', ANCHOR_BOX), ('wire', ANCHOR_WIRE),
                                     ('li', ANCHOR_LI)) if anchor not in s]
if missing:
    print('anchor not found:', ','.join(missing))
    sys.exit(1)

s = s.replace(LEAD_OLD, LEAD_NEW, 1)
s = s.replace(ANCHOR_PRESETS, HELPERS + ANCHOR_PRESETS, 1)
s = s.replace(ANCHOR_BOX, "    h += leadBox();\n" + ANCHOR_BOX, 1)
s = s.replace(ANCHOR_WIRE,
              "    box.innerHTML = h;\n"
              "    var lf = $('leadForm');\n"
              "    if(lf){ lf.addEventListener('submit', function(e){ e.preventDefault(); "
              "sendLead(cur, inM, outM, withRetry, cand.list[0] || null); }); }\n"
              "    drawCard(", 1)
s = s.replace(ANCHOR_LI, LI_NEW, 1)

open(PATH, 'w', encoding='utf-8').write(s)
print('patched', PATH)