"""Gera relatorio-descoberta.html (standalone, dados embutidos) a partir de results.json."""
import json, os

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = r'''<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>WatchJobs - Descoberta de fontes por perfil: medido x estimado</title>
<style>
  :root{--navy:#12304f;--bg:#f4f6f9;--line:#dbe2ea;--ok:#17692f;--okbg:#dff3e4;--bad:#a12622;--badbg:#fde4e2;--warn:#8a4b00;--warnbg:#ffe9c9;--mid:#1b4f9c;--midbg:#dbe9ff;--mut:#667}
  *{box-sizing:border-box}
  body{font-family:"Segoe UI",Arial,sans-serif;margin:0;background:var(--bg);color:#1d2733;font-size:14px}
  header{background:var(--navy);color:#fff;padding:18px 28px}
  header h1{margin:0;font-size:20px} header p{margin:4px 0 0;font-size:13px;opacity:.85}
  main{max-width:1280px;margin:0 auto;padding:18px 28px 70px}
  h2{font-size:16px;margin:30px 0 8px;color:var(--navy)}
  h2 small{font-weight:400;color:var(--mut);font-size:12px;margin-left:8px}
  .card{background:#fff;border:1px solid var(--line);border-radius:8px;padding:14px 18px;margin-bottom:14px}
  .banner{background:var(--warnbg);border:1px solid #f0c98f;color:#5a3300;border-radius:8px;padding:10px 16px;margin-bottom:14px;font-size:13px}
  .cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(285px,1fr));gap:12px}
  .rc{background:#fff;border:2px solid var(--line);border-radius:10px;padding:12px 14px;cursor:pointer;transition:.15s}
  .rc:hover{border-color:#9fb3c8} .rc.sel{border-color:var(--navy);box-shadow:0 2px 10px rgba(18,48,79,.15)}
  .rc h3{margin:0;font-size:14px;color:var(--navy)} .rc .sub{font-size:11px;color:var(--mut);margin:2px 0 8px;min-height:28px}
  .rc .big{font-size:26px;font-weight:700;color:var(--navy);line-height:1}
  .rc .big small{font-size:11px;font-weight:400;color:var(--mut);margin-left:4px}
  .kv{display:grid;grid-template-columns:1fr auto;gap:2px 10px;font-size:12px;margin-top:8px}
  .kv div:nth-child(odd){color:var(--mut)} .kv div:nth-child(even){text-align:right;font-weight:600}
  .tag{display:inline-block;font-size:11px;border-radius:10px;padding:1px 8px;white-space:nowrap;font-weight:600}
  .t-ok{background:var(--okbg);color:var(--ok)} .t-bad{background:var(--badbg);color:var(--bad)}
  .t-warn{background:var(--warnbg);color:var(--warn)} .t-mid{background:var(--midbg);color:var(--mid)}
  .t-es{background:#eee;color:#555} .t-pl{background:#efe3ff;color:#5b2a99}
  .tabs{display:flex;gap:4px;flex-wrap:wrap;border-bottom:2px solid var(--line);margin:22px 0 10px}
  .tab{padding:8px 16px;border:1px solid var(--line);border-bottom:none;border-radius:8px 8px 0 0;background:#e9eef4;cursor:pointer;font-size:13px;font-weight:600;color:#456}
  .tab.sel{background:var(--navy);color:#fff;border-color:var(--navy)}
  .toolbar{display:flex;gap:10px;align-items:center;flex-wrap:wrap;margin-bottom:8px;font-size:13px}
  .seg{display:inline-flex;border:1px solid #9fb3c8;border-radius:6px;overflow:hidden}
  .seg button{border:0;background:#fff;padding:5px 12px;cursor:pointer;font-size:12px}
  .seg button.on{background:var(--navy);color:#fff}
  input[type=text],select{border:1px solid #b9c6d4;border-radius:6px;padding:5px 8px;font-size:12px;background:#fff}
  table{border-collapse:collapse;width:100%;font-size:12.5px}
  th,td{border-bottom:1px solid #e5eaf0;padding:6px 8px;text-align:left;vertical-align:top}
  th{background:#eef3f8;font-weight:600;position:sticky;top:0;white-space:nowrap}
  td.n,th.n{text-align:right;white-space:nowrap}
  .scroll{max-height:430px;overflow:auto;border:1px solid var(--line);border-radius:6px}
  .gwrap{position:relative;padding-top:58px;padding-bottom:4px}
  .grow{display:flex;border-bottom:1px dashed #e3e9ef;align-items:stretch}
  .glbl{width:208px;flex:none;padding:4px 8px 4px 0;font-size:12px;cursor:pointer;display:flex;flex-direction:column;justify-content:center}
  .glbl:hover b{text-decoration:underline} .glbl.sel{background:#eef3f8;border-radius:4px}
  .glbl span{font-size:10.5px;color:var(--mut)}
  .gtrack{position:relative;flex:1;margin-right:14px}
  .gbar{position:absolute;border-radius:3px;height:13px;cursor:pointer;min-width:2px;opacity:.93}
  .gbar:hover{outline:2px solid #1d2733;z-index:5}
  .gbar.fail{background-image:repeating-linear-gradient(45deg,rgba(255,255,255,.55) 0 3px,transparent 3px 6px);box-shadow:inset 0 0 0 1.5px var(--bad)}
  .gbar.nm{background:#9aa5b1!important}
  .gest{position:absolute;height:9px;border:1.5px dashed #8896a6;border-radius:3px;background:rgba(150,165,180,.18)}
  .gest i{position:absolute;top:-2px;bottom:-2px;width:2px;background:#5b6b7c}
  .mlayer{position:absolute;left:208px;right:14px;top:0;bottom:22px;pointer-events:none}
  .mline{position:absolute;top:50px;bottom:0;width:0;border-left:2px dashed #c0392b}
  .mlbl{position:absolute;font-size:10px;color:#c0392b;white-space:nowrap;transform:translateX(-4px);font-weight:600}
  .axis{position:relative;height:22px;margin-left:208px;margin-right:14px;border-top:1px solid #9fb3c8}
  .axis div{position:absolute;top:0;font-size:10.5px;color:var(--mut);border-left:1px solid #cfd8e2;padding-left:3px;height:18px}
  .gridv{position:absolute;top:50px;bottom:22px;border-left:1px solid #eef1f5}
  #tip{position:fixed;z-index:99;background:#1d2733;color:#fff;font-size:12px;padding:7px 10px;border-radius:6px;pointer-events:none;display:none;max-width:420px;line-height:1.4}
  .fun{display:grid;grid-template-columns:190px 1fr 60px;gap:4px 10px;align-items:center;font-size:12.5px}
  .fbar{height:18px;border-radius:4px;background:linear-gradient(90deg,#3b78d8,#12304f)}
  .legend span{margin-right:14px;font-size:12px;display:inline-flex;align-items:center;gap:5px}
  .sw{width:14px;height:10px;border-radius:2px;display:inline-block}
  .ind{font-weight:700}
  .in{color:var(--ok)} .lo{color:#1b4f9c} .hi{color:var(--bad)}
  tr.selcol td.sc, th.sc.selcol{background:#f3f8ff}
  .vgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(285px,1fr));gap:12px}
  .vcard{background:#fff;border:1px solid var(--line);border-radius:8px;padding:12px 14px}
  .vcard h4{margin:0 0 6px;font-size:13px;color:var(--navy);display:flex;justify-content:space-between;align-items:center}
  .crit{display:grid;grid-template-columns:22px 1fr;gap:2px 6px;font-size:12px;margin:5px 0;border-top:1px solid #edf1f5;padding-top:5px}
  .crit .ico{font-weight:700;font-size:15px}
  .crit small{color:var(--mut);grid-column:2}
  .bars{display:grid;grid-template-columns:150px 1fr;gap:3px 10px;font-size:12px;align-items:center}
  .bar2{height:13px;border-radius:3px;margin:1px 0;min-width:2px}
  .find{border-left:4px solid var(--mid);background:#fff;border-radius:0 8px 8px 0;padding:9px 14px;margin-bottom:10px;border-top:1px solid var(--line);border-right:1px solid var(--line);border-bottom:1px solid var(--line)}
  .find.bad{border-left-color:var(--bad)} .find.warn{border-left-color:#e08a1e} .find.ok{border-left-color:#2e9e55}
  .find h4{margin:0 0 3px;font-size:13px} .find p,.find ul{margin:3px 0;font-size:12.5px} .find ul{padding-left:18px}
  .mut{color:var(--mut)} code{background:#eef3f8;padding:0 4px;border-radius:3px;font-size:12px}
  .fitbar{display:inline-block;height:8px;border-radius:2px;vertical-align:middle;margin-right:5px}
  a{color:#1b4f9c}
  footer{font-size:11px;color:var(--mut);margin-top:30px}
</style>
</head>
<body>
<header>
  <h1>Descoberta de fontes por perfil &mdash; medido x estimado</h1>
  <p id="sub"></p>
</header>
<main>
  <div id="banners"></div>
  <h2>Resumo por nicho / execu&ccedil;&atilde;o <small>clique em um cart&atilde;o para abrir a execu&ccedil;&atilde;o</small></h2>
  <div class="cards" id="cards"></div>

  <div class="tabs" id="tabs"></div>
  <div id="runTitle" class="mut" style="margin:-2px 0 6px"></div>

  <h2>Linha do tempo <small>segundos desde o in&iacute;cio da execu&ccedil;&atilde;o do nicho (t0)</small></h2>
  <div class="card">
    <div class="toolbar">
      <span class="seg" id="modeSeg"><button data-m="itens" class="on">Mostrar itens</button><button data-m="tipico">S&oacute; tempo t&iacute;pico por etapa</button></span>
      <span class="legend" id="legend"></span>
    </div>
    <div class="gwrap" id="gantt"></div>
    <div class="mut" style="font-size:12px;margin-top:6px" id="ganttNote"></div>
  </div>

  <h2>Detalhe da etapa <small id="stageName"></small></h2>
  <div class="card" id="detail"></div>

  <h2>Tempo medido x estimado por etapa <small>faixa estimada do prot&oacute;tipo (m&iacute;n / t&iacute;pico / m&aacute;x); medido = dura&ccedil;&atilde;o da etapa (1&ordm; in&iacute;cio at&eacute; &uacute;ltimo fim)</small></h2>
  <div class="card"><div class="scroll" style="max-height:none"><table id="cmp"></table></div><div class="mut" style="font-size:12px;margin-top:6px" id="cmpNote"></div></div>

  <h2>Funil <small id="funTitle"></small></h2>
  <div class="two" style="display:grid;grid-template-columns:minmax(300px,1fr) minmax(300px,1.2fr);gap:14px">
    <div class="card"><div class="fun" id="funnel"></div></div>
    <div class="card"><div class="scroll" style="max-height:none"><table id="funTable"></table></div></div>
  </div>

  <h2>Rastro da busca <small id="rastroTitle"></small></h2>
  <div class="card" id="rastro"></div>

  <h2>Compara&ccedil;&atilde;o entre nichos e entre run 1 e run 2 do aeroespacial</h2>
  <div class="card" id="compare"></div>

  <h2>Veredito contra o crit&eacute;rio <small>&ge; 3 fontes v&aacute;lidas E &ge; 10 vagas relevantes em &le; 40 s com custo &lt; US$ 0,02 por perfil</small></h2>
  <div class="vgrid" id="verdict"></div>
  <div class="mut" style="font-size:12px;margin-top:8px" id="verdictNote"></div>

  <h2>Achados e limites <small>gerados a partir dos dados desta execu&ccedil;&atilde;o</small></h2>
  <div id="findings"></div>
  <footer id="foot"></footer>
</main>
<div id="tip"></div>
<script>
const D = __DATA__;
const PROVN = ({ddg:'DuckDuckGo',brave:'Brave Search',tavily:'Tavily',searxng:'SearXNG'})[D.busca||'ddg'];
const PROVD = (D.busca||'ddg')==='ddg';
const EST = D.estimativas, RUNS = D.runs;
const STAGES = [
  {id:'E0',nome:'E0 Perfil + ficha',cor:'#64748b'},
  {id:'E1',nome:'E1 Resposta imediata',cor:'#9aa5b1',nm:1},
  {id:'E2',nome:'E2 Planejador por IA',cor:'#d98e04'},
  {id:'E3a',nome:'E3a Fontes atuais (Gupy portal)',cor:'#2e9e55'},
  {id:'E3b',nome:'E3b Busca web ('+PROVN+')',cor:'#e08a1e'},
  {id:'E4',nome:'E4 Filtro de dom\u00ednios',cor:'#0f9aa8'},
  {id:'E5',nome:'E5 Sondagem',cor:'#3b78d8'},
  {id:'E6',nome:'E6 Coleta imediata',cor:'#8b5cf6'},
  {id:'E7',nome:'E7 Relev\u00e2ncia (Jev)',cor:'#d6336c'},
  {id:'E8',nome:'E8 Rank + selo NOVO',cor:'#9aa5b1',nm:1},
  {id:'E9',nome:'E9 Aprendizado (ficha)',cor:'#9aa5b1',nm:1}
];
const GSTAGES0 = ['E0','E3a','E3b','E4','E5','E6','E7'];
const e2m = r=>!!(r.planner&&r.planner.e2_medido);
const gst = r=>e2m(r)?['E0','E2',...GSTAGES0.slice(1)]:GSTAGES0;
const GSTAGES = ['E0','E2',...GSTAGES0.slice(1)];
const S = {run:0, stage:'E5', mode:'itens', cf:'', ct:'', jc:'', jt:'', js:''};
const $ = (s,el=document)=>el.querySelector(s);
const esc = s => String(s==null?'':s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const f1 = (x,d=1)=> x==null?'\u2014':Number(x).toFixed(d).replace('.',',');
const fs = (x,d=1)=> x==null?'\u2014':f1(x,d)+' s';
const usd = (x,d=5)=> 'US$ '+Number(x).toFixed(d).replace('.',',');
const cur = ()=>RUNS[S.run];
const stg = id=>STAGES.find(s=>s.id===id);
const median = a=>{if(!a.length)return null;const b=[...a].sort((x,y)=>x-y),m=b.length>>1;return b.length%2?b[m]:(b[m-1]+b[m])/2};
const evs = (run,st)=>run.eventos.filter(e=>e.stage===st&&e.start_s!=null);
function span(run,st){const e=evs(run,st);if(!e.length)return null;const a=Math.min(...e.map(x=>x.start_s)),b=Math.max(...e.map(x=>x.end_s));return {a,b,d:b-a,n:e.length,med:median(e.map(x=>x.end_s-x.start_s))}}
const rlabel = r=>r.nicho+' ('+r.run+')';
const motLabel = m=>({fora_do_ar:'fora do ar (manuten\u00e7\u00e3o)',lista_montada_vazia:'lista montada vazia ou redirecionada',ats_sem_leitor:'ATS sem leitor no prot\u00f3tipo',slug_ats_inexistente:'empresa inexistente no ATS',ats_sem_vagas_abertas:'empresa sem vagas abertas no ATS agora',ats_formato_mudou:'ALERTA: formato do ATS/portal mudou',ranking_evitar:'ignorado pelo ranking'}[m]||m||'');
// HANDOFF 6.6-10: motivo do candidato com o detalhe do ranking (sondagens sem relevante e vencimento da entrada)
const motC = c=>c.motivo==='ranking_evitar'&&c.ranking?`ignorado pelo ranking (0 relevantes em ${c.ranking.sondagens} sondagens; vence ${String(c.ranking.vence||'').slice(8,10)}/${String(c.ranking.vence||'').slice(5,7)})`:motLabel(c.motivo);
const oriLbl = o=>o==='ranking area'?'semente do ranking':o;
const alertasFmt = r=>r.alertas_formato||[];
const alertaFmtHtml = r=>alertasFmt(r).length?`<div class="banner" style="margin:6px 0"><b>ALERTA ats_formato_mudou</b> (o endere\u00e7o ou o formato de um leitor mudou; veja o README, "Como reagir ao alerta ats_formato_mudou"): <ul style="margin:4px 0 0 18px">${alertasFmt(r).map(a=>`<li><b>${esc(a.ats)}</b> em ${esc(a.fonte||'')}: ${esc(a.porque)} &mdash; HTTP ${esc(a.status==null?'?':a.status)}, chaves [${esc((a.chaves||[]).join(', '))}], <span class="mut">${esc(a.url)}</span></li>`).join('')}</ul></div>`:'';
const tagStatus = s=>({ACEITO:'t-ok',REJEITADO:'t-bad',ADIADO:'t-warn',IGNORADO:'t-es'}[s]||'t-es');
function vagasFonteNova(r){return r.vagas.filter(j=>j.new_source)}

/* ---------- veredito ---------- */
function verdict(r){
  const f=r.funil,m=r.marcos,c=r.custo, e2=EST.E2, e2c=r.custo.e2_estimado_usd, med=e2m(r);
  const cust=c.usd+(med?(c.e2_usd||0):0);
  const crit=[
    {n:'\u2265 3 fontes v\u00e1lidas (aceitas na sondagem e com \u2265 1 vaga coletada)',v:f.aceitos_com_vagas,ok:f.aceitos_com_vagas>=3,
     d:`${f.aceitos} aceitas na sondagem; ${f.aceitos-f.aceitos_com_vagas} sem vagas coletadas (limita\u00e7\u00e3o do coletor, vazio ou falha) n\u00e3o contam`},
    {n:'\u2265 10 vagas relevantes (fit \u2265 0,7) com local/modo compat\u00edvel',v:f.relevantes_local_ok,ok:f.relevantes_local_ok>=10,
     d:`${f.relevantes} relevantes no conte\u00fado: ${f.relevantes_local_ok} compat\u00edveis, ${f.relevantes-f.relevantes_local_ok-f.relevantes_local_desconhecido} incompat\u00edveis (n\u00e3o contam), ${f.relevantes_local_desconhecido} com local/modo n\u00e3o informado (n\u00e3o contam; ${f.relevantes_local_ok+f.relevantes_local_desconhecido} se contarem); ${f.relevantes_fonte_nova} de fontes novas${f.fase1?`; fase 1 (1\u00aa entrega, ${f1(m.fim_s)} s): ${f.fase1.relevantes_compativeis} compat\u00edveis; fase 2 (${f.fase2.parou_por}): +${f.fase2.compativeis_ganhas||0}`:''}${f.flex&&f.flex.executada?`; com flexibiliza\u00e7\u00e3o (passos 0\u20134, cortes ${f.flex.cortes.join('/')}): ${f.flex.total} (${f.flex.por_passo.join(' / ')}) \u2014 n\u00e3o conta no crit\u00e9rio`:''}`},
    {n:med?'\u2264 40 s (tempo medido, inclui E2)':'\u2264 40 s (sem E2, tempo medido)',v:m.fim_s,ok:m.fim_s<=40,d:med?`E2 medido (${r.planner.modelo})`:`E2 n\u00e3o medido; cen\u00e1rio abaixo`,t:1},
    {n:med?'custo < US$ 0,02 (medido: Jev em E7 + planejador E2)':'custo < US$ 0,02 (medido: Jev em E7)',v:cust,ok:cust<0.02,d:med?`Jev ${usd(c.usd)} + E2 ${usd(c.e2_usd||0)}; n\u00e3o inclui a API de busca paga`:`n\u00e3o inclui E2 nem a API de busca paga (n\u00e3o medidos)`,c:1}
  ];
  const sc=med?null:{ // cenario com E2 estimado
    t:[m.fim_s+e2[0],m.fim_s+e2[1],m.fim_s+e2[2]], c:c.usd+e2c
  };
  return {crit,sc,all:crit.every(x=>x.ok),passed:crit.filter(x=>x.ok).length};
}

/* ---------- cabecalho / cartoes ---------- */
function renderTop(){
  $('#sub').textContent = `Gerado em ${D.gerado_em.replace('T',' ')} \u00b7 User-Agent ${D.user_agent} \u00b7 ${RUNS.length} execu\u00e7\u00f5es em sequ\u00eancia \u00b7 Jev ${D.jev.modelo}: ${D.jev.tokens_in} tokens, ${usd(D.jev.usd)} (teto ${usd(D.jev.teto_usd,2)})`;
  const bl = RUNS.reduce((a,r)=>a+r.consultas.filter(q=>q.status==='BLOQUEADO').length,0);
  const tot = RUNS.reduce((a,r)=>a+r.consultas.length,0);
  const okq = RUNS.reduce((a,r)=>a+r.consultas.filter(q=>q.status==='OK').length,0);
  let h='';
  if(bl>0) h+=`<div class="banner"><b>Aten\u00e7\u00e3o:</b> o ${PROVN} devolveu desafio anti-bot (HTTP 202 / &ldquo;anomaly&rdquo;) em ${bl} consulta(s); as demais foram puladas para n\u00e3o insistir (${okq} de ${tot} consultas retornaram resultados). N\u00e3o contornamos o bloqueio. Consequ\u00eancia: <b>nenhum candidato de origem &ldquo;busca web&rdquo; foi avaliado</b>; os n\u00fameros abaixo cobrem principalmente candidatos do plano da IA.</div>`;
  const nm2=RUNS.filter(r=>!e2m(r)).length, m2=RUNS.length-nm2;
  const falhou=RUNS.filter(r=>r.planner&&r.planner.erro);
  if(nm2) h+=`<div class="banner" style="background:#e8f0fb;border-color:#b6cdee;color:#1b3a63">E1 ${m2?'':'e E2 '}<b>n\u00e3o ${m2?'foi medido':'foram medidos'}</b>${m2?'':' (o plano de IA veio de plans.json, escrito manualmente; use <code>--planner openai</code> para medir o E2)'}. ${nm2} de ${RUNS.length} execu\u00e7\u00f5es sem E2 medido; estimativas aparecem separadas e nunca entram no tempo medido.</div>`;
  else h+=`<div class="banner" style="background:#e8f0fb;border-color:#b6cdee;color:#1b3a63">E2 (planejador por IA) <b>medido</b> com ${esc(RUNS[0].planner.modelo)} em todas as execu\u00e7\u00f5es; E1 (resposta imediata do corpus) n\u00e3o \u00e9 medido neste prot\u00f3tipo.</div>`;
  if(falhou.length) h+=`<div class="banner"><b>Aten\u00e7\u00e3o:</b> o planejador falhou em ${falhou.length} execu\u00e7\u00e3o(\u00f5es) (${esc(falhou[0].planner.erro)}); nelas foi usado o plano de plans.json.</div>`;
  const fmt={};RUNS.forEach(r=>alertasFmt(r).forEach(a=>{fmt[a.ats]=(fmt[a.ats]||0)+1}));
  if(Object.keys(fmt).length) h+=`<div class="banner"><b>ALERTA ats_formato_mudou:</b> ${Object.entries(fmt).map(([k,v])=>esc(k)+' '+v).join(', ')} (o endere\u00e7o ou o formato de um leitor mudou; detalhes no topo de cada execu\u00e7\u00e3o afetada).</div>`;
  $('#banners').innerHTML=h;
}
function renderCards(){
  $('#cards').innerHTML = RUNS.map((r,i)=>{
    const m=r.marcos,f=r.funil,v=verdict(r);
    return `<div class="rc ${i===S.run?'sel':''}" data-i="${i}">
      <h3>${esc(r.nicho)} <span class="tag t-mid">${esc(r.run)}</span>${alertasFmt(r).length?' <span class="tag t-bad" title="ats_formato_mudou">alerta de formato</span>':''} <span class="tag ${v.all?'t-ok':'t-bad'}" style="float:right">${v.passed}/4 crit\u00e9rios</span></h3>
      <div class="sub">${esc(r.titulo)}</div>
      <div class="big">${f1(m.fim_s)} s<small>1\u00aa entrega (fim da fase 1${f.fase1&&f.fase1.fechou_por?': '+esc(f.fase1.fechou_por):''}; ${e2m(r)?'inclui E2':'sem E2'})</small></div>
      <div class="kv">
        <div>at\u00e9 o 1\u00ba candidato</div><div>${fs(m.primeiro_candidato_s)}</div>
        <div>at\u00e9 a 1\u00aa fonte aceita</div><div>${fs(m.primeira_fonte_aceita_s)}</div>
        <div>at\u00e9 a 1\u00aa vaga relevante</div><div>${fs(m.primeira_vaga_relevante_s)}</div>
        <div>fontes v\u00e1lidas (com vagas) / aceitas / sondadas</div><div>${f.aceitos_com_vagas} / ${f.aceitos} / ${f.sondados}</div>
        <div>vagas coletadas</div><div>${f.vagas_coletadas}</div>
        <div>relevantes (compat\u00edveis / n\u00e3o informado)</div><div>${f.relevantes} (${f.relevantes_local_ok} / ${f.relevantes_local_desconhecido})</div>
        ${f.fase1?`<div>fase 1 (1\u00aa entrega): compat\u00edveis em ${f1(f.fase1.fim_s)} s</div><div>${f.fase1.relevantes_compativeis}</div>
        ${f.fase1.fim_trabalho_s!=null?`<div>trabalho da fase 1 em voo: compat\u00edveis ao terminar (${f1(f.fase1.fim_trabalho_s)} s)</div><div>${f.fase1.compativeis_fim_trabalho}</div>`:''}
        ${f.fase1.jev_fila!=null?`<div>trocas no teto do Jev (fase 1${f.fase2.trocas_teto!=null?' / fase 2':''})</div><div>${f.fase1.jev_fila?`${f.fase1.trocas_teto}${f.fase2.trocas_teto!=null?' / '+f.fase2.trocas_teto:''}`:'fila desligada (--sem-fila-jev)'}</div>`:''}
        <div>fase 2 (completar at\u00e9 ${f.fase2.meta})</div><div>${f.fase2.executada?`${esc(f.fase2.parou_por)} \u00b7 ${f.fase2.rodadas} rod. \u00b7 +${f.fase2.vagas_novas} vagas \u00b7 +${f.fase2.compativeis_ganhas} compat. \u00b7 ${f1(f.fase2.duracao_s)} s \u00b7 ${usd(f.fase2.usd)}`:esc(f.fase2.parou_por)}</div>
        <div>fontes aprendidas (usadas / com vagas / relevantes)</div><div>${f.fontes_aprendidas.usadas} / ${f.fontes_aprendidas.com_vagas} / ${f.fontes_aprendidas.relevantes}</div>`:''}
        ${f.flex&&f.flex.executada?`<div>flexibiliza\u00e7\u00e3o (vagas por passo 0\u20134)</div><div>${f.flex.por_passo.join(' / ')} \u00b7 ${f1(f.flex.duracao_s)} s \u00b7 ${usd(f.flex.usd)}</div>`:''}
        <div>custo medido (Jev${e2m(r)?' + E2':''})</div><div>${usd(r.custo.usd+(e2m(r)?(r.custo.e2_usd||0):0))}</div>
      </div></div>`;}).join('');
  document.querySelectorAll('.rc').forEach(e=>e.onclick=()=>{S.run=+e.dataset.i;S.cf=S.ct=S.jc=S.jt=S.js='';renderAll();window.scrollTo({top:$('#tabs').offsetTop-10,behavior:'smooth'})});
}
function renderTabs(){
  $('#tabs').innerHTML=RUNS.map((r,i)=>`<div class="tab ${i===S.run?'sel':''}" data-i="${i}">${esc(r.nicho)} \u00b7 ${esc(r.run)}</div>`).join('');
  document.querySelectorAll('.tab').forEach(e=>e.onclick=()=>{S.run=+e.dataset.i;S.cf=S.ct=S.jc=S.jt=S.js='';renderAll()});
  const r=cur(),p=r.profile;
  $('#runTitle').innerHTML=`<b>${esc(r.titulo)}</b> &mdash; perfil: ${esc(p.area)}, ${esc(p.nivel)}, ${esc(p.modo)}, ${esc(p.local)} \u00b7 ${r.requisicoes.total} requisi\u00e7\u00f5es (${Object.entries(r.requisicoes.por_etapa).map(([k,v])=>k+': '+v).join(', ')})${alertaFmtHtml(r)}`;
}

/* ---------- Gantt ---------- */
const tip=$('#tip');
function showTip(ev,html){tip.innerHTML=html;tip.style.display='block';const x=Math.min(ev.clientX+14,innerWidth-440);tip.style.left=x+'px';tip.style.top=(ev.clientY+16)+'px'}
function hideTip(){tip.style.display='none'}
function renderGantt(){
  const r=cur(),m=r.marcos,typ=S.mode==='tipico';
  let T=Math.max(m.fim_s,...gst(r).map(s=>{const sp=span(r,s);return sp?sp.b:0}))*1.03;
  if(typ) T=Math.max(T,...gst(r).map(s=>{const sp=span(r,s);return sp?sp.a+EST[s][2]:0}));
  T=Math.max(T,5);
  const step=T<=20?2:(T<=60?5:10);
  const pct=x=>(x/T*100);
  let h='';
  const marks=[['1\u00ba candidato',m.primeiro_candidato_s],['1\u00aa fonte aceita',m.primeira_fonte_aceita_s],['1\u00aa vaga relevante',m.primeira_vaga_relevante_s],['fim',m.fim_s]];
  let lv=0;const used=[];
  h+=`<div class="mlayer">`;
  for(let t=0;t<=T;t+=step) h+=`<div class="gridv" style="left:${pct(t)}%"></div>`;
  marks.forEach(([n,t])=>{
    if(t==null){return}
    const lvl=used.filter(u=>Math.abs(u.t-t)<T*0.2).length%4; used.push({t});
    h+=`<div class="mline" style="left:${pct(t)}%"></div><div class="mlbl" style="left:${pct(t)}%;top:${lvl*12}px">${n} ${f1(t)} s</div>`;
  });
  h+=`</div>`;
  gst(r).forEach(id=>{
    const st=stg(id),list=evs(r,id),sp=span(r,id);
    const nl=list.length?Math.max(...list.map(e=>e.lane))+1:1;
    const rowH=typ?36:Math.max(26,nl*16+8);
    let body='';
    if(typ){
      if(sp){body+=`<div class="gbar" data-st="${id}" data-sp="1" style="left:${pct(sp.a)}%;width:${Math.max(pct(sp.d),0.4)}%;top:4px;background:${st.cor}"></div>`;
        const es=EST[id];body+=`<div class="gest" style="left:${pct(sp.a)}%;width:${pct(es[2])}%;top:21px"><i style="left:${es[1]/es[2]*100}%"></i></div>`}
    } else {
      list.forEach((e,i)=>{
        const w=Math.max(pct(e.end_s-e.start_s),0.3);
        body+=`<div class="gbar ${e.ok===false?'fail':''}" data-st="${id}" data-i="${r.eventos.indexOf(e)}" style="left:${pct(e.start_s)}%;width:${w}%;top:${4+e.lane*16}px;background:${st.cor}"></div>`;
      });
    }
    const sub = sp?`${fs(sp.d)} \u00b7 ${sp.n} ${sp.n===1?'item':'itens'}`:'sem eventos';
    h+=`<div class="grow" style="height:${rowH}px"><div class="glbl ${S.stage===id?'sel':''}" data-st="${id}"><b>${st.nome}</b><span>${sub}${typ&&sp?` \u00b7 mediana/item ${fs(sp.med,2)}`:''}</span></div><div class="gtrack">${body}</div></div>`;
  });
  h+=`<div class="axis">`;
  for(let t=0;t<=T;t+=step) h+=`<div style="left:${pct(t)}%">${t} s</div>`;
  h+=`</div>`;
  $('#gantt').innerHTML=h;
  $('#legend').innerHTML=gst(r).map(s=>`<span><i class="sw" style="background:${stg(s).cor}"></i>${s}</span>`).join('')+
    `<span><i class="sw gbar fail" style="position:static;background-color:#ccc"></i>falha / limita\u00e7\u00e3o / bloqueio</span>`+(typ?`<span><i class="sw" style="border:1.5px dashed #8896a6"></i>faixa estimada (at\u00e9 o m\u00e1x; risco = t\u00edpico)</span>`:'');
  $('#ganttNote').innerHTML=(e2m(r)?`E2 (planejador por IA, ${esc(r.planner.modelo)}) <b>medido</b> e inclu\u00eddo no total; E1 (corpus atual) n\u00e3o \u00e9 medido: estimativa ${EST.E1[0]}\u2013${EST.E1[2]} s.`:`E1 (corpus atual) e E2 (planejador por IA) <b>n\u00e3o foram medidos</b>: estimativas ${EST.E1[0]}\u2013${EST.E1[2]} s e ${EST.E2[0]}\u2013${EST.E2[2]} s (t\u00edpico ${EST.E2[1]} s), exibidas s\u00f3 na tabela e no cen\u00e1rio do veredito.`)+` Marcos: \u201c1\u00ba candidato\u201d = fim do filtro E4; E7 s\u00f3 come\u00e7a depois do fim de E3a e E6 (escolha conservadora do prot\u00f3tipo; pipeline encurtaria o tempo at\u00e9 a 1\u00aa vaga relevante).`;
  document.querySelectorAll('.glbl').forEach(e=>e.onclick=()=>{S.stage=e.dataset.st;S.cf=S.ct=S.jc=S.jt=S.js='';renderGantt();renderDetail();$('#stageName').scrollIntoView({behavior:'smooth',block:'start'})});
  document.querySelectorAll('.gbar[data-st]').forEach(e=>{
    e.onclick=()=>{S.stage=e.dataset.st;S.cf=S.ct=S.jc=S.jt=S.js='';renderGantt();renderDetail()};
    e.onmousemove=ev=>{
      if(e.dataset.sp){const sp=span(r,e.dataset.st);showTip(ev,`<b>${stg(e.dataset.st).nome}</b><br>in\u00edcio ${fs(sp.a,2)} \u2192 fim ${fs(sp.b,2)}<br>dura\u00e7\u00e3o da etapa ${fs(sp.d,2)} \u00b7 ${sp.n} itens \u00b7 mediana/item ${fs(sp.med,2)}<br>estimado ${EST[e.dataset.st].join(' / ')} s`);return}
      const x=r.eventos[+e.dataset.i];
      showTip(ev,`<b>${esc(x.stage)}</b> \u00b7 ${esc(x.item)}<br>in\u00edcio ${fs(x.start_s,2)} \u2192 fim ${fs(x.end_s,2)} \u00b7 dura\u00e7\u00e3o ${fs(x.end_s-x.start_s,2)}<br>status: ${x.ok===true?'ok':(x.ok===false?'falha/limita\u00e7\u00e3o':'n/a')} \u00b7 lane ${x.lane+1}<br><span style="opacity:.85">${esc(x.detail)}</span>`)};
    e.onmouseleave=hideTip;
  });
}

/* ---------- Detalhe ---------- */
function candTable(r,opts){
  let rows=r.candidatos.filter(c=>opts.fil?opts.fil(c):true);
  const statuses=[...new Set(rows.map(c=>c.status))];
  return `<div class="toolbar"><label>Status <select id="cf"><option value="">todos</option>${statuses.map(s=>`<option ${S.cf===s?'selected':''}>${s}</option>`).join('')}</select></label>
    <input type="text" id="ct" placeholder="buscar dom\u00ednio, motivo, estrat\u00e9gia\u2026" value="${esc(S.ct)}" size="34"><span class="mut" id="cc"></span></div>
    <div class="scroll"><table><thead><tr><th>#</th><th>Dom\u00ednio / chave</th><th>Origem</th><th>Status</th><th>Motivo</th><th>Estrat\u00e9gia</th><th>ATS / slug</th><th class="n">E5 (s)</th><th>E6</th><th class="n">Vagas</th><th>Detalhe</th></tr></thead><tbody id="cb"></tbody></table></div>`;
}
function fillCands(r,opts){
  const q=S.ct.toLowerCase();
  const rows=r.candidatos.filter(c=>(opts.fil?opts.fil(c):true)&&(!S.cf||c.status===S.cf)&&(!q||JSON.stringify(c).toLowerCase().includes(q)));
  $('#cb').innerHTML=rows.map((c,i)=>{
    const d=c.e5_start_s!=null?c.e5_end_s-c.e5_start_s:null, e6=c.e6;
    return `<tr><td>${c.posicao||''}</td><td><b>${esc(c.key)}</b>${c.nome?`<br><span class="mut">${esc(c.nome)}</span>`:''}</td>
      <td>${c.origem.map(o=>`<span class="tag ${(o==='plano IA'||o==='slug Gupy')?'t-pl':'t-mid'}">${esc(oriLbl(o))}</span>`).join(' ')}</td>
      <td><span class="tag ${tagStatus(c.status)}">${esc(c.status)}</span>${c.status==='ACEITO'&&c.fonte_valida===false?' <span class="tag t-warn" title="aceita na sondagem, mas nenhuma vaga coletada: n\u00e3o conta como fonte v\u00e1lida">sem vagas</span>':''}${c.desistencia_antecipada?' <span class="tag t-es" title="p\u00e1gina de vagas est\u00e1tica sem lista: a sondagem desistiu antes de explorar mais">desist\u00eancia antecipada</span>':''}</td><td>${esc(motC(c))}</td><td>${esc(c.estrategia||'')}</td>
      <td>${c.ats?esc(c.ats+' / '+c.slug):''}</td><td class="n">${d!=null?f1(d):''}</td>
      <td>${e6?`<span class="tag ${e6.status==='OK'?'t-ok':(e6.status==='VAZIO'?'t-warn':'t-bad')}" title="${esc(e6.detalhe)}">${esc(e6.status)}</span>`:''}</td>
      <td class="n">${e6?e6.vagas+(e6.total_na_fonte>e6.vagas?' / '+e6.total_na_fonte:''):''}</td><td class="mut">${esc(c.detalhe||'')}${e6&&e6.status!=='OK'?'<br>E6: '+esc(e6.detalhe):''}${e6&&e6.status==='OK'&&e6.descartadas_local?'<br>E6: '+e6.descartadas_local+' vagas de outro local descartadas':''}</td></tr>`}).join('')||'<tr><td colspan="11" class="mut">nenhum candidato</td></tr>';
  $('#cc').textContent=rows.length+' linha(s)';
}
function planTerms(r){
  const p=r.plan||{},u=r.plano_uso||{},pt=u.gupy_por_termo||{};
  const prio=p.terms_pt_prioritarios||(p.terms_pt||[]).slice(0,4), res=p.terms_pt_reserva||(p.terms_pt||[]).slice(prio.length), ca=p.terms_cache||[], cu=p.terms_curados||[];
  const tag=(t,k)=>`<span class="tag ${k}" style="margin:0 4px 4px 0">${esc(t)}${cu.includes(t)?' (curado)':ca.includes(t)?' (cache)':''}</span>`;
  const rows=Object.entries(pt).map(([t,x])=>`<tr><td>${esc(t)}</td><td class="n">${x.vagas}</td><td class="n">${x.relevantes}</td></tr>`).join('');
  return `<p style="margin:6px 0"><b>Termos priorit\u00e1rios</b> (rodam j\u00e1): ${prio.map(t=>tag(t,'t-ok')).join('')||'\u2014'}</p>
    <p style="margin:6px 0"><b>Termos de reserva</b> (s\u00f3 se faltarem vagas): ${res.map(t=>tag(t,'t-es')).join('')||'\u2014'} <span class="mut">${u.reserva_usada?'reserva usada neste run':'reserva n\u00e3o usada'}${u.gupy_consultas!=null?` \u00b7 ${u.gupy_consultas} consultas \u00e0 Gupy`:''}${u.teto_e3a?` \u00b7 <b>teto da E3a atingido (${u.teto_e3a==='tempo'?'tempo':'consultas'})</b>`:''}${u.gupy_podadas?` \u00b7 ${u.gupy_podadas} termo(s) n\u00e3o consultado(s): cont\u00eam todas as palavras de uma consulta j\u00e1 lida por inteiro (a Gupy exige todas as palavras, ent\u00e3o n\u00e3o trariam nada novo)`:''}${u.gupy_cabecas&&u.gupy_cabecas.length?` \u00b7 cabe\u00e7a(s) consultada(s) no lugar das especialidades: ${u.gupy_cabecas.map(esc).join(', ')}`:''}</span></p>
    ${rows?`<div class="scroll" style="max-height:220px"><table><thead><tr><th>Termo efetivo na Gupy portal</th><th class="n">Vagas coletadas</th><th class="n">Relevantes</th></tr></thead><tbody>${rows}</tbody></table></div>`:''}`;
}
function btTable(r){
  const bt=r.vagas.filter(j=>j.tipo==='banco_de_talentos');
  if(!bt.length) return '';
  return `<h4 style="margin:14px 0 6px">Bancos de talentos (${bt.length}) <small class="mut">n\u00e3o s\u00e3o vagas abertas: fora de relevantes e da meta</small></h4><div class="scroll" style="max-height:200px"><table><thead><tr><th>T\u00edtulo</th><th>Empresa</th><th>Local</th><th class="n">Fit</th></tr></thead><tbody>${bt.map(j=>`<tr><td><a href="${esc(j.url)}" target="_blank" rel="noopener">${esc(j.title)}</a></td><td>${esc(j.company)}</td><td>${esc(j.location)}</td><td class="n">${j.fit==null?'\u2014':f1(j.fit,2)}</td></tr>`).join('')}</tbody></table></div>`;
}
function jobsTable(r,def){
  return `<div class="toolbar"><label>Classe <select id="jc"><option value="">todas</option><option value="relevante">relevante (\u2265 0,7)</option><option value="borderline">borderline (0,5\u20130,7)</option><option value="descartada">descartada (&lt; 0,5)</option><option value="banco_de_talentos">banco de talentos</option><option value="nc">n\u00e3o classificada</option></select></label>
    <label>Fonte <select id="js"><option value="">todas</option><option value="nova">fontes novas (E6)</option><option value="gupy-portal">gupy-portal (E3a)</option></select></label>
    <input type="text" id="jt" placeholder="buscar t\u00edtulo, empresa, local\u2026" value="${esc(S.jt)}" size="34"><span class="mut" id="jcnt"></span></div>
    <div class="scroll"><table><thead><tr><th>T\u00edtulo</th><th>Empresa</th><th>Local</th><th>Fonte</th><th class="n">Fit</th><th>Classe</th><th>Local ok</th><th>Passo</th></tr></thead><tbody id="jb"></tbody></table></div>`;
}
function fillJobs(r){
  const q=S.jt.toLowerCase();
  const rows=r.vagas.filter(j=>(!S.jc||(S.jc==='nc'?(j.fit==null&&j.tipo!=='banco_de_talentos'):(S.jc==='banco_de_talentos'?j.tipo==='banco_de_talentos':j.fit_class===S.jc)))&&(!S.js||(S.js==='nova'?j.new_source:j.source===S.js))&&(!q||(j.title+' '+j.company+' '+j.location+' '+j.snippet).toLowerCase().includes(q)));
  rows.sort((a,b)=>((a.passo==null?9:a.passo)-(b.passo==null?9:b.passo))||((b.fit==null?-1:b.fit)-(a.fit==null?-1:a.fit)));
  $('#jb').innerHTML=rows.slice(0,300).map(j=>{
    const bt=j.tipo==='banco_de_talentos',cl=j.fit_class,cls=bt?'t-mid':(cl==='relevante'?'t-ok':(cl==='borderline'?'t-warn':'t-es'));
    const lo=j.local_ok===true?'<span class="tag t-ok">sim</span>':(j.local_ok===false?'<span class="tag t-bad">n\u00e3o</span>':'<span class="tag t-es">?</span>');
    return `<tr><td><a href="${esc(j.url)}" target="_blank" rel="noopener">${esc(j.title)}</a><br><span class="mut">${esc(j.snippet.slice(0,110))}</span></td><td>${esc(j.company)}</td><td>${esc(j.location)}</td><td>${esc(j.source)}</td>
      <td class="n">${j.fit==null?'\u2014':`<i class="fitbar" style="width:${Math.round(j.fit*50)}px;background:${j.fit>=0.7?'#2e9e55':(j.fit>=0.5?'#e08a1e':'#b8c2cc')}"></i>${f1(j.fit,2)}`}</td>
      <td><span class="tag ${cls}">${bt?'banco de talentos':(cl||'n\u00e3o classificada')}</span></td><td>${lo}${j.city_match===true?' <span class="mut">(cidade)</span>':''}</td>
      <td>${j.passo==null?'<span class="mut">\u2014</span>':`<span class="tag ${j.passo===0?'t-ok':'t-warn'}" title="${esc(j.passo_rotulo)}">${j.passo===0?'original':'+ '+esc(j.passo_rotulo)}</span>`}</td></tr>`}).join('')||'<tr><td colspan="8" class="mut">nenhuma vaga</td></tr>';
  $('#jcnt').textContent=rows.length+' vaga(s)'+(rows.length>300?' (mostrando 300)':'');
}
function evTable(r,st){
  const l=evs(r,st);
  return `<div class="scroll" style="max-height:260px"><table><thead><tr><th>Item</th><th class="n">In\u00edcio</th><th class="n">Fim</th><th class="n">Dura\u00e7\u00e3o</th><th>Status</th><th>Detalhe</th></tr></thead><tbody>${l.sort((a,b)=>a.start_s-b.start_s).map(e=>`<tr><td>${esc(e.item)}</td><td class="n">${f1(e.start_s,2)}</td><td class="n">${f1(e.end_s,2)}</td><td class="n">${f1(e.end_s-e.start_s,2)}</td><td><span class="tag ${e.ok===true?'t-ok':(e.ok===false?'t-bad':'t-es')}">${e.ok===true?'ok':(e.ok===false?'falha':'n/a')}</span></td><td>${esc(e.detail)}</td></tr>`).join('')}</tbody></table></div>`;
}
function renderDetail(){
  const r=cur(),id=S.stage,st=stg(id),sp=span(r,id),f=r.funil,p0=r.profile;
  $('#stageName').textContent=st.nome+(sp?` \u00b7 ${fs(sp.d,2)} (${sp.n} itens)`:'');
  let h='',after=()=>{};
  const head=`<p class="mut" style="margin:0 0 8px">Estimado no prot\u00f3tipo: ${EST[id].join(' / ')} s (m\u00edn / t\u00edpico / m\u00e1x).</p>`;
  if(id==='E0') h=head+`<p>Lookup da ficha por fam\u00edlia/UF (dict em mem\u00f3ria). Nicho desconhecido: <b>miss</b>. Medido: ${fs(sp&&sp.d,4)}.</p>`;
  else if(id==='E2') h=head+`<p>${e2m(r)?`Plano gerado por ${esc(r.planner.modelo)} (${usd(r.planner.usd)}).`:'Plano lido de <code>plans.json</code> (E2 n\u00e3o medido).'} Pa\u00eds do perfil: <b>${esc(p0.pais||'Brasil')}</b>${p0.pais&&!/^(brasil|brazil)$/i.test(p0.pais)?' (prompt em ingl\u00eas)':' (prompt em portugu\u00eas)'}. 6 a 8 termos curtos (1 a 3 palavras) com as especialidades do cargo, em ordem de uso; os 4 primeiros s\u00e3o priorit\u00e1rios.</p>`+planTerms(r)+evTable(r,'E2');
  else if(id==='E3a') h=head+`<p>API p\u00fablica da Gupy portal com a \u00e1rea do perfil e os termos <b>priorit\u00e1rios</b> do plano (<code>terms_pt_prioritarios</code>); os de <b>reserva</b> s\u00f3 rodam se faltarem vagas (&lt; 10 vagas no estado; teto da E3a inteira: 20 s e 30 consultas)${r.profile.uf?` e <code>state</code>=${esc(r.profile.uf)}`:''}${/REMOTO/.test(r.profile.modo)&&!/PRESENCIAL/.test(r.profile.modo)?' e <code>workplaceType=remote</code>':''}; 1 req/s; cidade s\u00f3 filtrada localmente. Vagas coletadas: <b>${f.vagas_e3a}</b>.</p>`+planTerms(r)+evTable(r,'E3a')+`<h4 style="margin:14px 0 6px">Vagas da Gupy portal</h4>`+jobsTable(r);
  else if(id==='E3b') h=head+`<p>Provedor: ${PROVN}${PROVD?' (HTML, s\u00f3 de prot\u00f3tipo; em produ\u00e7\u00e3o seria API paga)':' (API)'}. At\u00e9 3 em paralelo, em paralelo ao E2/E3a/E5.</p>`+evTable(r,'E3b')+
    `<div class="scroll" style="max-height:260px;margin-top:10px"><table><thead><tr><th>Consulta</th><th>Status</th><th class="n">Resultados</th><th>Dom\u00ednios</th></tr></thead><tbody>${r.consultas.map(q=>`<tr><td>${esc(q.query)}</td><td><span class="tag ${q.status==='OK'?'t-ok':(q.status==='BLOQUEADO'?'t-bad':'t-warn')}">${q.status}</span></td><td class="n">${q.n_resultados}</td><td>${[...new Set(q.resultados.map(x=>{try{return new URL(x.url).hostname}catch(e){return ''}}))].map(esc).join(', ')}</td></tr>`).join('')}</tbody></table></div>`;
  else if(id==='E4') h=head+`<p>${esc(evs(r,'E4')[0].detail)}. Ignorados por pol\u00edtica: <b>${f.ignorados_politica}</b>;${f.ignorados_ranking!=null?` ignorados pelo ranking (lista evitar): <b>${f.ignorados_ranking}</b>; sementes do ranking por \u00e1rea: <b>${f.sementes_ranking}</b> (entregaram ${f.sementes_ranking_entregaram||0})${f.ranking_vencidas?`; entradas do ranking vencidas e descartadas: ${f.ranking_vencidas}`:''};`:''}${f.irrelevantes!=null?` resultados da busca sem cidade/UF nem \u00e1rea (n\u00e3o sondados): <b>${f.irrelevantes}</b>;`:''} duplicados mesclados: <b>${f.duplicados}</b>. Tabela completa (inclui ignorados e adiados):</p>`+candTable(r,{}),after=()=>fillCands(r,{});
  else if(id==='E5') h=head+`<p>At\u00e9 8 candidatos em paralelo, prazo de 10 s cada, m\u00e1x. 20 por nicho (al\u00e9m dos palpites de slug Gupy, que custam 1 GET). Em cada candidato: p\u00e1ginas e home s\u00e3o lidas em paralelo (at\u00e9 3 por vez, 2,5 req/s por host; o sitemap \u00e9 lido em paralelo se a p\u00e1gina n\u00e3o decidir) e a URL do resultado vai direto quando j\u00e1 parece p\u00e1gina de vagas. Se essa p\u00e1gina \u00e9 est\u00e1tica e n\u00e3o tem ATS, JSON-LD, link de vaga nem feed, a sondagem consulta s\u00f3 o sitemap (at\u00e9 3 s) e, se ele tamb\u00e9m n\u00e3o render, <b>desiste antes</b> (motivo <code>sem_vagas_legiveis_por_maquina</code>, \u201cdesist\u00eancia antecipada\u201d): ${r.candidatos.filter(c=>c.desistencia_antecipada).length} neste nicho. Aceitos: <b>${f.aceitos}</b> de ${f.sondados} sondados.</p>`+candTable(r,{fil:c=>c.status!=='IGNORADO'}),after=()=>fillCands(r,{fil:c=>c.status!=='IGNORADO'});
  else if(id==='E6') h=head+`<p>Coleta das fontes ACEITAS, or\u00e7amento de 8 s por fonte. <b>Fontes v\u00e1lidas</b> (aceitas com \u2265 1 vaga coletada): <b>${f.aceitos_com_vagas}</b> de ${f.aceitos} aceitas; as sem vagas (limita\u00e7\u00e3o do coletor, vazio, falha) n\u00e3o contam. Vagas de fontes novas: <b>${f.vagas_e6}</b>.</p>`+candTable(r,{fil:c=>c.status==='ACEITO'})+`<h4 style="margin:14px 0 6px">Vagas das fontes novas</h4>`+jobsTable(r),after=()=>{fillCands(r,{fil:c=>c.status==='ACEITO'});};
  else if(id==='E7') h=head+`<p>Jev (${esc(D.jev.modelo)}, concorr\u00eancia 6): ${f.classificadas} de ${f.vagas_unicas} vagas \u00fanicas classificadas (teto 60, fontes novas primeiro). Relevantes: <b>${f.relevantes}</b>, borderline: <b>${f.borderline}</b>${f.banco_talentos!=null?`, bancos de talentos (fora das m\u00e9tricas): <b>${f.banco_talentos}</b>`:''}. Custo medido: <b>${usd(r.custo.usd)}</b> (${r.custo.tokens_in} tokens).</p>`+jobsTable(r)+btTable(r);
  $('#detail').innerHTML=h;
  after();
  if($('#jb')){ $('#jc').value=S.jc; $('#js').value=S.js; if(id==='E3a'&&!S.js){S.js='gupy-portal';$('#js').value=S.js} if(id==='E6'&&!S.js){S.js='nova';$('#js').value=S.js} fillJobs(r);
    $('#jc').onchange=e=>{S.jc=e.target.value;fillJobs(r)}; $('#js').onchange=e=>{S.js=e.target.value;fillJobs(r)}; $('#jt').oninput=e=>{S.jt=e.target.value;fillJobs(r)}; }
  if($('#cb')){
    const opts=id==='E5'?{fil:c=>c.status!=='IGNORADO'}:(id==='E6'?{fil:c=>c.status==='ACEITO'}:{});
    $('#cf').onchange=e=>{S.cf=e.target.value;fillCands(r,opts)}; $('#ct').oninput=e=>{S.ct=e.target.value;fillCands(r,opts)};
  }
}

/* ---------- Tabela medido x estimado ---------- */
function band(d,e){return d<e[0]?['lo','abaixo da faixa']:(d>e[2]?['hi','acima da faixa']:['in','dentro da faixa'])}
function renderCmp(){
  let h=`<thead><tr><th>Etapa</th><th class="n">Est. m\u00edn</th><th class="n">Est. t\u00edpico</th><th class="n">Est. m\u00e1x</th>${RUNS.map((r,i)=>`<th class="sc n ${i===S.run?'selcol':''}">${esc(r.nicho)}<br>${esc(r.run)}</th>`).join('')}</tr></thead><tbody>`;
  STAGES.forEach(s=>{
    const e=EST[s.id];
    h+=`<tr><td><b>${s.nome}</b>${s.nm?' <span class="tag t-es">n\u00e3o medida</span>':''}${s.id==='E2'&&!RUNS.every(e2m)?' <span class="tag t-es">s\u00f3 com --planner openai</span>':''}</td><td class="n">${f1(e[0],2)}</td><td class="n">${f1(e[1],2)}</td><td class="n">${f1(e[2],2)}</td>`;
    RUNS.forEach((r,i)=>{
      const sp=span(r,s.id);let c='';
      if(s.nm||!sp) c=`<span class="mut">n\u00e3o medido</span>`;
      else{const [k,t]=band(sp.d,e);const sym=k==='in'?'\u25cf':(k==='hi'?'\u25b2':'\u25bc');c=`<span class="ind ${k}" title="${t}">${sym} ${f1(sp.d,sp.d<1?2:1)} s</span>`}
      h+=`<td class="sc n ${i===S.run?'selcol':''}">${c}</td>`});
    h+='</tr>';
  });
  h+=`<tr><td><b>Total medido${RUNS.every(e2m)?' (com E2)':' (sem E2 quando n\u00e3o medido)'}</b></td><td class="n">\u2014</td><td class="n">25,0</td><td class="n">45,0</td>${RUNS.map((r,i)=>{const t=r.marcos.fim_s;return `<td class="sc n ${i===S.run?'selcol':''}"><span class="ind ${t<=25?'in':(t<=45?'lo':'hi')}">${f1(t)} s</span></td>`}).join('')}</tr>`;
  h+=`<tr><td><b>Total + E2 estimado (cen\u00e1rio)</b></td><td class="n">\u2014</td><td class="n">\u2014</td><td class="n">\u2014</td>${RUNS.map((r,i)=>{const v=verdict(r).sc;return `<td class="sc n ${i===S.run?'selcol':''}"><span class="mut">${v?f1(v.t[0])+'\u2013'+f1(v.t[2])+' s':'E2 j\u00e1 inclu\u00eddo'}</span></td>`}).join('')}</tr></tbody>`;
  $('#cmp').innerHTML=h;
  $('#cmpNote').innerHTML=`<span class="ind in">\u25cf</span> dentro da faixa m\u00edn\u2013m\u00e1x \u00b7 <span class="ind lo">\u25bc</span> abaixo \u00b7 <span class="ind hi">\u25b2</span> acima. Total prot\u00f3tipo: ~25 s t\u00edpico (pior caso ~45 s). Medido = dura\u00e7\u00e3o de parede da etapa; E5/E6 se sobrep\u00f5em e E3a/E3b rodam em paralelo, ent\u00e3o a soma das etapas \u00e9 maior que o total.`+(RUNS.some(r=>r.consultas.some(q=>q.status==='BLOQUEADO'))?` <b>E3b</b>: o tempo medido reflete respostas de bloqueio e o espa\u00e7amento de 1 req/s por host; n\u00e3o representa uma busca real.`:'');
}

/* ---------- Funil ---------- */
const FUN=[['consultas_ok','Consultas web com resultado'],['dominios_brutos','Dom\u00ednios (busca + plano)'],['pos_filtro','Candidatos p\u00f3s-filtro'],['em_espera','Em espera (sem vaga antes; n\u00e3o sondados)'],['ignorados_ranking','Ignorados pelo ranking'],['sementes_ranking','Sementes do ranking (entregaram)'],['sementes_vagas_teto','Vagas de semente excedentes (fora do Jev)'],['sondados','Sondados (m\u00e1x. 14)'],['aceitos','Aceitas na sondagem (E5)'],['aceitos_com_vagas','Fontes v\u00e1lidas (aceitas com vagas)'],['vagas_coletadas','Vagas coletadas (E3a + E6)'],['vagas_unicas','Vagas \u00fanicas'],['classificadas','Classificadas pelo Jev'],['relevantes','Relevantes (fit \u2265 0,7)'],['relevantes_local_ok','Relevantes com local ok'],['banco_talentos','Bancos de talentos (fora das m\u00e9tricas)']];
// sementes do ranking: total e, entre parenteses, quantas entregaram vaga
const funV=(f,k)=>(f[k]||0)+(k==='sementes_ranking'&&f[k]?` (${f.sementes_ranking_entregaram||0})`:'');
function renderFunnel(){
  const r=cur(),f=r.funil;f.consultas_ok=f.consultas_ok||0;
  $('#funTitle').textContent=rlabel(r)+` \u00b7 consultas planejadas: ${f.consultas}`;
  const mx=Math.max(...FUN.map(([k])=>f[k]||0),1);
  $('#funnel').innerHTML=FUN.map(([k,l])=>`<div>${l}</div><div><div class="fbar" style="width:${Math.max((Math.sqrt(f[k]||0)/Math.sqrt(mx))*100,(f[k]?2:0))}%"></div></div><div style="text-align:right;font-weight:700">${funV(f,k)}</div>`).join('')+`<div class="mut" style="grid-column:1/-1;font-size:11px">largura em escala de raiz quadrada (para caberem 0\u2013100 e 0\u201330 no mesmo gr\u00e1fico)</div>`;
  $('#funTable').innerHTML=`<thead><tr><th>Etapa</th>${RUNS.map((x,i)=>`<th class="n sc ${i===S.run?'selcol':''}">${esc(x.nicho)}<br>${esc(x.run)}</th>`).join('')}</tr></thead><tbody>${FUN.map(([k,l])=>`<tr><td>${l}</td>${RUNS.map((x,i)=>`<td class="n sc ${i===S.run?'selcol':''}">${funV(x.funil,k)}</td>`).join('')}</tr>`).join('')}</tbody>`;
}

/* ---------- Rastro ---------- */
function achouTxt(a){
  if(!a) return '';
  const p=[];
  if(a.vagas!=null) p.push(`<b>${a.vagas}</b> vaga(s)`);
  if(a.jsonld_vagas!=null) p.push(`JSON-LD: <b>${a.jsonld_vagas}</b> vaga(s)`);
  if(a.itens_no_feed!=null) p.push(`feed: <b>${a.itens_no_feed}</b> itens${a.itens_de_vaga!=null?` (${a.itens_de_vaga} com cara de vaga)`:''}`);
  if(a.urls_de_vaga_no_sitemap!=null) p.push(`sitemap: ${a.urls_de_vaga_no_sitemap} URLs de vaga`);
  if(a.ats) p.push(`ATS <b>${esc(a.ats)}</b>`);
  if(a.links_de_vaga) p.push(`${a.links_de_vaga} link(s) de vaga`);
  if(a.feeds) p.push(`${a.feeds} feed(s)`);
  if(!p.length && a.links!=null) p.push(`${a.links} links; sem vaga, ATS nem JSON-LD`);
  let h=p.join(' \u00b7 ');
  if(a.titulo) h=`<span class="mut">\u201c${esc(a.titulo)}\u201d</span> `+h;
  if(a.amostra&&a.amostra.length) h+=`<br><span class="mut">${a.amostra.map(esc).join(' | ')}</span>`;
  return h;
}
function trRows(list){
  return list.map(t=>{
    const st=t.status==null?`<span class="tag t-bad">${esc(t.erro||'erro')}</span>`:`<span class="tag ${t.status<300?'t-ok':(t.status<400?'t-warn':'t-bad')}">${t.status}</span>${t.erro?' <span class="mut">'+esc(t.erro)+'</span>':''}`;
    const como=t.como||(/\/robots\.txt$/.test(t.url)?'robots.txt (permiss\u00e3o de acesso)':'');
    return `<tr><td class="n">${f1(t.t,1)}</td><td>${esc(t.etapa)}</td><td>${esc(como)}</td><td style="word-break:break-all"><a href="${esc(t.url)}" target="_blank" rel="noopener">${esc(t.url)}</a>${t.para?`<br><span class="mut">\u2192 ${esc(t.para)}</span>`:''}</td><td>${st}</td><td class="n">${t.ms}</td><td>${achouTxt(t.achou)}</td></tr>`}).join('');
}
const TR_HEAD='<thead><tr><th class="n">t (s)</th><th>Etapa</th><th>Por que foi aqui</th><th>P\u00e1gina</th><th>HTTP</th><th class="n">ms</th><th>O que achou</th></tr></thead>';
function renderRastro(){
  const r=cur(),T=r.rastro||[],f=r.funil;
  $('#rastroTitle').textContent=rlabel(r)+' \u00b7 '+T.length+' requisi\u00e7\u00f5es registradas';
  const cls=(js,fn)=>js.filter(fn).length;
  const srcRow=(key,origem,stat,paginas,coletadas)=>{
    const js=r.vagas.filter(j=>j.source===key);
    return `<tr><td><b>${esc(key)}</b></td><td>${origem}</td><td>${stat}</td><td class="n">${paginas==null?'':paginas}</td><td class="n">${coletadas==null?'':coletadas}</td><td class="n">${js.length}</td><td class="n"><b>${cls(js,j=>j.fit_class==='relevante')}</b></td><td class="n">${cls(js,j=>j.fit_class==='relevante'&&j.local_ok===true)}</td><td class="n">${cls(js,j=>j.fit_class==='borderline')}</td><td class="n">${cls(js,j=>j.fit_class==='descartada')}</td></tr>`};
  const cands=r.candidatos.filter(c=>c.status!=='IGNORADO').sort((a,b)=>(a.posicao||99)-(b.posicao||99));
  let h=`<p class="mut" style="margin:0 0 10px">Tudo o que o run fez, na ordem: <b>1)</b> de onde vieram as vagas; <b>2)</b> o que foi buscado na web; <b>3)</b> o que foi consultado na Gupy; <b>4)</b> p\u00e1gina a p\u00e1gina de cada fonte sondada (o que foi pedido, por qu\u00ea, como respondeu e o que se achou); <b>5)</b> o que nem foi sondado.${T.length?'':' <b>Este relat\u00f3rio \u00e9 anterior ao rastro por p\u00e1gina: s\u00f3 as se\u00e7\u00f5es 1 a 3 t\u00eam dados.</b>'}</p>`;
  h+=`<h4 style="margin:6px 0">1) De onde vieram as vagas</h4><div class="scroll" style="max-height:none"><table><thead><tr><th>Fonte</th><th>Origem</th><th>Sondagem</th><th class="n">P\u00e1g. lidas</th><th class="n">Coletadas</th><th class="n">\u00danicas</th><th class="n">Relevantes</th><th class="n">Compat\u00edveis</th><th class="n">Borderline</th><th class="n">Descartadas</th></tr></thead><tbody>`
    +srcRow('gupy-portal','<span class="tag t-mid">portal Gupy</span>','<span class="tag t-ok">API</span>',null,f.vagas_e3a)
    +cands.map(c=>srcRow(c.key,c.origem.map(o=>`<span class="tag ${(o==='plano IA'||o==='slug Gupy')?'t-pl':'t-mid'}">${esc(oriLbl(o))}</span>`).join(' '),`<span class="tag ${tagStatus(c.status)}">${esc(c.status)}</span> <span class="mut">${esc(motLabel(c.motivo)||c.estrategia||'')}</span>`,c.paginas_lidas,c.e6?c.e6.vagas:null)).join('')
    +`</tbody></table></div><p class="mut" style="font-size:11.5px">Coletadas &minus; \u00fanicas = repetidas entre fontes (e vagas sem t\u00edtulo). Relevante = fit \u2265 0,7; compat\u00edvel = relevante com local/modo ok.</p>`;
  h+=`<h4 style="margin:14px 0 6px">2) Busca na web (${PROVN})</h4>`;
  h+=r.consultas.length?`<div class="scroll" style="max-height:none"><table><thead><tr><th>Consulta</th><th>Status</th><th class="n">Tent.</th><th class="n">Resultados</th><th>Detalhe</th><th>Dom\u00ednios devolvidos</th></tr></thead><tbody>${r.consultas.map(q=>`<tr><td>${esc(q.query)}</td><td><span class="tag ${q.status==='OK'?'t-ok':(q.status==='BLOQUEADO'?'t-bad':'t-warn')}">${q.status}</span></td><td class="n">${q.tentativas||1}</td><td class="n">${q.n_resultados}</td><td class="mut">${esc(q.detalhe)}${q.degradada?` <span class="tag t-warn" title="metade ou mais dos resultados sem cidade/UF nem \u00e1rea">degradada: ${q.irrelevantes} irrelevantes</span>`:''}</td><td>${q.resultados.length?`<details><summary>${[...new Set(q.resultados.map(x=>{try{return new URL(x.url).hostname.replace(/^www\./,'')}catch(e){return ''}}))].slice(0,6).map(esc).join(', ')}\u2026</summary>${q.resultados.map(x=>`<div><a href="${esc(x.url)}" target="_blank" rel="noopener">${esc(x.title||x.url)}</a></div>`).join('')}</details>`:'<span class="mut">nenhum</span>'}</td></tr>`).join('')}</tbody></table></div>`:'<p class="mut">nenhuma consulta</p>';
  if(!f.consultas_ok&&r.consultas.length) h+=`<div class="banner" style="margin-top:8px"><b>Nenhuma consulta web retornou resultado neste run.</b> Sem ela n\u00e3o h\u00e1 descoberta de fontes novas: s\u00f3 valem a Gupy, as fontes aprendidas e o plano da IA. Compare com um run em que a busca respondeu antes de comparar a quantidade de vagas.</div>`;
  const g=evs(r,'E3a').sort((a,b)=>a.start_s-b.start_s);
  h+=`<h4 style="margin:14px 0 6px">3) Portal da Gupy (${g.length} consultas)</h4>`;
  h+=g.length?`<div class="scroll" style="max-height:none"><table><thead><tr><th>Consulta</th><th>Filtros enviados</th><th>Status</th><th class="n">Total na API</th><th>Devolveu</th></tr></thead><tbody>${g.map(e=>`<tr><td>${esc(e.item)}</td><td class="mut">${e.filtros?Object.entries(e.filtros).map(([k,v])=>esc(k+'='+v)).join('<br>'):''}</td><td><span class="tag ${e.ok?'t-ok':'t-bad'}">${e.ok?'ok':'falha'}</span></td><td class="n">${e.total_api==null?'':e.total_api}</td><td>${e.vagas&&e.vagas.length?`<details><summary>${esc(e.detail)}</summary>${e.vagas.map(v=>`<div>${v.nova?'<span class="tag t-ok">nova</span>':'<span class="tag t-es">repetida</span>'} ${esc(v.t)} <span class="mut">\u00b7 ${esc(v.e)} \u00b7 ${esc(v.l)}</span></div>`).join('')}</details>`:esc(e.detail)}</td></tr>`).join('')}</tbody></table></div>`:'<p class="mut">a Gupy n\u00e3o foi consultada</p>';
  h+=`<h4 style="margin:14px 0 6px">4) Fontes sondadas, p\u00e1gina a p\u00e1gina (${cands.length})</h4>${r.prazo_e5?`<p class="mut" style="margin:0 0 6px">Prazo da sondagem: ${r.prazo_e5.k} requisi\u00e7\u00f5es na lat\u00eancia mediana medida${r.prazo_e5.latencia_mediana_ms!=null?` (${r.prazo_e5.latencia_mediana_ms} ms)`:''}, entre ${f1(r.prazo_e5.base_s)} e ${f1(r.prazo_e5.max_s)} s. Fila por prioridade: busca web/aprendidas, depois plano da IA, por \u00faltimo palpites de slug Gupy. Mem\u00f3ria negativa (esperas): ${esc(r.prazo_e5.esperas)}.</p>`:''}<div class="toolbar"><button id="rAll" type="button">Abrir todas</button><button id="rNone" type="button">Fechar todas</button><span class="mut">as fontes aprendidas v\u00eam abertas</span></div>`;
  h+=cands.map(c=>{
    const k0=c.key.split('/')[0].replace(/^www\./,''),sub=c.key.split('/')[1]||'';
    const tl=T.filter(t=>t.fonte===k0&&(!sub||t.url.includes(sub))).sort((a,b)=>a.t-b.t);
    const js=r.vagas.filter(j=>j.source===c.key).sort((a,b)=>(b.fit||0)-(a.fit||0));
    const e6=c.e6;
    const ent=c.result_url?`<div style="margin:4px 0"><b>${c.entrada_montada?'URL de lista montada (termo da \u00e1rea + lugar do perfil)':c.origem.includes('ranking area')?'URL de entrada da semente do ranking (fonte que deu compat\u00edvel nesta \u00e1rea)':c.entrada_aprendida?'URL de entrada aprendida':'URL do resultado da busca'}:</b> <a href="${esc(c.result_url)}" target="_blank" rel="noopener">${esc(c.result_url)}</a></div>`:`<div style="margin:4px 0" class="mut">sem URL de entrada: a sondagem come\u00e7ou pela home do site${c.origem.includes('fonte aprendida')?' (a mem\u00f3ria n\u00e3o tinha a p\u00e1gina que deu vagas)':''}</div>`;
    const qs=(c.queries||[]).filter(Boolean);
    return `<details style="border:1px solid var(--line);border-radius:6px;margin:6px 0;padding:6px 10px;background:#fff" ${c.origem.includes('fonte aprendida')||c.origem.includes('lista montada')||c.origem.includes('ranking area')?'open':''}><summary style="cursor:pointer"><b>${esc(c.key)}</b> <span class="tag ${tagStatus(c.status)}">${esc(c.status)}</span> <span class="mut">${esc(motLabel(c.motivo)||c.estrategia||'')} \u00b7 ${tl.length} requisi\u00e7\u00e3o(\u00f5es) \u00b7 ${c.paginas_lidas||0} p\u00e1g. lidas \u00b7 ${e6?e6.vagas+' vaga(s) coletada(s)':'sem coleta'} \u00b7 ${js.filter(j=>j.fit_class==='relevante').length} relevante(s)</span> ${c.origem.map(o=>`<span class="tag t-mid">${esc(oriLbl(o))}</span>`).join(' ')}</summary>
      ${ent}${c.reprobada?`<div style="margin:4px 0"><span class="tag t-warn">re-sondada</span> a 1\u00aa sondagem terminou em <b>${esc(motLabel(c.reprobada.motivo))}</b> com ${c.reprobada.paginas||0} p\u00e1g.; ${c.reprobada.por==='promissora'?`mas tinha sinal de vaga (lista de vagas ou \u201cN vagas\u201d no t\u00edtulo), ent\u00e3o foi sondada de novo com prazo maior${c.reprobada.prazo?` (${f1(c.reprobada.prazo)} s)`:''}`:c.reprobada.por==='entrada_aprendida'?'a busca web n\u00e3o trouxe URL deste lugar, ent\u00e3o a fonte foi sondada de novo pela entrada aprendida':c.reprobada2&&c.reprobada2.antes==='url_da_busca'?`depois a busca web trouxe ${esc(c.reprobada2.url)} e a fonte foi sondada de novo por ela`:'depois a busca web trouxe esta URL e a fonte foi sondada de novo por ela'}.${c.reprobada2?'':' A tabela abaixo mostra as duas.'}</div>${c.reprobada2?`<div style="margin:4px 0"><span class="tag t-warn">re-sondada 2\u00aa vez</span> a sondagem ${c.reprobada2.antes==='promissora'?'com prazo maior':'pela URL da busca'} terminou em <b>${esc(motLabel(c.reprobada2.motivo))}</b> com ${c.reprobada2.paginas||0} p\u00e1g.; ent\u00e3o a fonte foi sondada uma \u00faltima vez pela ${c.reprobada2.por==='entrada_aprendida'?'entrada aprendida':'URL da busca'}. A tabela abaixo mostra as tr\u00eas.</div>`:''}`:''}${qs.length?`<div class="mut" style="margin:4px 0">apareceu nas buscas: ${[...new Set(qs)].map(esc).join(' \u00b7 ')}</div>`:''}
      <div style="margin:4px 0"><b>Sondagem (E5):</b> ${esc(c.detalhe||'')}${c.e5_start_s!=null?` <span class="mut">(${f1(c.e5_end_s-c.e5_start_s)} s${c.prazo_e5?` de ${f1(c.prazo_e5)} s de prazo`:''}; come\u00e7ou em ${f1(c.e5_start_s)} s)</span>`:''}${c.promissora?' <span class="tag t-mid">sinal de vaga</span>':''}</div>
      ${e6?`<div style="margin:4px 0"><b>Coleta (E6):</b> <span class="tag ${e6.status==='OK'?'t-ok':(e6.status==='VAZIO'?'t-warn':'t-bad')}">${esc(e6.status)}</span> ${esc(e6.detalhe)}</div>`:''}
      ${tl.length?`<div class="scroll" style="max-height:340px"><table>${TR_HEAD}<tbody>${trRows(tl)}</tbody></table></div>`:'<div class="mut">nenhuma requisi\u00e7\u00e3o registrada (ou relat\u00f3rio antigo)</div>'}
      ${js.length?`<div style="margin:8px 0 2px"><b>Vagas desta fonte</b> (${js.length})</div><div class="scroll" style="max-height:260px"><table><thead><tr><th>T\u00edtulo</th><th>Local</th><th class="n">Fit</th><th>Classe</th><th>Local ok</th></tr></thead><tbody>${js.slice(0,60).map(j=>`<tr><td><a href="${esc(j.url)}" target="_blank" rel="noopener">${esc(j.title)}</a></td><td>${esc(j.location)}</td><td class="n">${j.fit==null?'\u2014':f1(j.fit,2)}</td><td>${esc(j.tipo==='banco_de_talentos'?'banco de talentos':(j.fit_class||'n\u00e3o classificada'))}</td><td>${j.local_ok===true?'sim':(j.local_ok===false?'n\u00e3o':'?')}</td></tr>`).join('')}</tbody></table></div>`:''}
    </details>`}).join('')||'<p class="mut">nenhuma fonte sondada</p>';
  const ig=r.candidatos.filter(c=>c.status==='IGNORADO'),by={};
  ig.forEach(c=>{(by[c.motivo||'ignorado']=by[c.motivo||'ignorado']||[]).push(c.key)});
  h+=`<h4 style="margin:14px 0 6px">5) N\u00e3o sondadas (${ig.length}) e adiadas</h4>`;
  const ad=r.candidatos.filter(c=>c.status==='ADIADO');
  h+=Object.keys(by).length||ad.length?`<table><thead><tr><th>Motivo</th><th class="n">Qtde</th><th>Dom\u00ednios</th></tr></thead><tbody>${Object.entries(by).map(([m,l])=>`<tr><td>${esc(m==='em_espera'?'em espera (j\u00e1 testado sem vaga para este filtro; ver mem\u00f3ria negativa)':m==='ranking_evitar'?'ignorado pelo ranking (3+ sondagens sem relevante na massa; vale 30 dias)':m)}</td><td class="n">${l.length}</td><td class="mut">${l.map(esc).join(', ')}</td></tr>`).join('')}${ad.length?`<tr><td>adiadas (limite de candidatos)</td><td class="n">${ad.length}</td><td class="mut">${ad.map(c=>esc(c.key)).join(', ')}</td></tr>`:''}</tbody></table>`:'<p class="mut">nenhuma</p>';
  const es=ig.filter(c=>c.espera);
  if(es.length)h+=`<h4 style="margin:14px 0 6px">Em espera: por que e at\u00e9 quando</h4><p class="mut" style="margin:0 0 6px">Tipo "filtro" vale s\u00f3 para esta \u00e1rea/n\u00edvel/modo/local; "estrutural" vale para todos. A espera dobra a cada falha seguida.</p><table><thead><tr><th>Fonte</th><th>Tipo</th><th>Motivo gravado</th><th class="n">Falhas</th><th>\u00daltima</th><th>At\u00e9</th></tr></thead><tbody>${es.map(c=>`<tr><td>${esc(c.key)}</td><td>${esc(c.espera.tipo)}</td><td>${esc(c.espera.motivo||'')}</td><td class="n">${c.espera.falhas}</td><td class="mut">${esc((c.espera.ultima||'').replace('T',' '))}</td><td class="mut">${esc(c.espera.ate.replace('T',' '))}</td></tr>`).join('')}</tbody></table>`;
  else if(ig.some(c=>c.motivo==='em_espera'))h+='<p class="mut">Este relat\u00f3rio n\u00e3o registrou o motivo das esperas (gerado antes da v8.3).</p>';
  $('#rastro').innerHTML=h;
  const ab=v=>document.querySelectorAll('#rastro details').forEach(d=>{if(d.querySelector(':scope > summary > b'))d.open=v});
  $('#rAll').onclick=()=>ab(true);$('#rNone').onclick=()=>ab(false);
}

/* ---------- Comparacao ---------- */
function renderCompare(){
  const mets=[['Tempo total (s)',r=>r.marcos.fim_s,1],['At\u00e9 1\u00ba candidato (s)',r=>r.marcos.primeiro_candidato_s,1],['At\u00e9 1\u00aa fonte aceita (s)',r=>r.marcos.primeira_fonte_aceita_s,1],['Fontes aceitas',r=>r.funil.aceitos,0],['Fontes v\u00e1lidas (com vagas)',r=>r.funil.aceitos_com_vagas,0],['Vagas coletadas',r=>r.funil.vagas_coletadas,0],['Relevantes',r=>r.funil.relevantes,0],['Custo Jev (US$)',r=>r.custo.usd,5]];
  const cols=['#3b78d8','#2e9e55','#e08a1e','#8b5cf6'];
  let h=`<div style="display:grid;grid-template-columns:repeat(auto-fit,minmax(340px,1fr));gap:18px">`;
  mets.forEach(([n,fn,d])=>{
    const vals=RUNS.map(fn),mx=Math.max(...vals.map(v=>v||0),1e-9);
    h+=`<div><b style="font-size:12.5px">${n}</b><div class="bars">${RUNS.map((r,i)=>`<div>${esc(r.nicho)} ${esc(r.run)}</div><div style="display:flex;align-items:center;gap:6px"><div class="bar2" style="width:${(vals[i]||0)/mx*70}%;background:${cols[i%4]}"></div><span>${vals[i]==null?'\u2014':f1(vals[i],d)}</span></div>`).join('')}</div></div>`});
  h+=`</div>`;
  // etapa a etapa
  h+=`<h4 style="margin:18px 0 6px">Dura\u00e7\u00e3o por etapa (s)</h4><div class="scroll" style="max-height:none"><table><thead><tr><th>Etapa</th>${RUNS.map(r=>`<th class="n">${esc(r.nicho)} ${esc(r.run)}</th>`).join('')}<th class="n">\u0394 aeroespacial run 2 \u2212 run 1</th></tr></thead><tbody>`;
  const a1=RUNS.findIndex(r=>r.nicho==='aeroespacial'&&r.run==='run 1'),a2=RUNS.findIndex(r=>r.nicho==='aeroespacial'&&r.run==='run 2');
  GSTAGES.forEach(s=>{
    const v=RUNS.map(r=>span(r,s));
    const dl=(a1>=0&&a2>=0&&v[a1]&&v[a2])?v[a2].d-v[a1].d:null;
    h+=`<tr><td>${stg(s).nome}</td>${v.map(x=>`<td class="n">${x?f1(x.d,x.d<1?2:1):'\u2014'}</td>`).join('')}<td class="n">${dl==null?'\u2014':(dl>0?'+':'')+f1(dl,2)}</td></tr>`});
  h+=`<tr><td><b>Total</b></td>${RUNS.map(r=>`<td class="n"><b>${f1(r.marcos.fim_s)}</b></td>`).join('')}<td class="n">${a1>=0&&a2>=0?(RUNS[a2].marcos.fim_s-RUNS[a1].marcos.fim_s>0?'+':'')+f1(RUNS[a2].marcos.fim_s-RUNS[a1].marcos.fim_s,2):'\u2014'}</td></tr></tbody></table></div>`;
  if(a1>=0&&a2>=0){
    const A=RUNS[a1],B=RUNS[a2],dif=[];
    A.candidatos.forEach(c=>{const o=B.candidatos.find(x=>x.key===c.key);if(o&&(o.status!==c.status||o.motivo!==c.motivo))dif.push(`<li><b>${esc(c.key)}</b>: run 1 = ${esc(c.status)} (${esc(motLabel(c.motivo)||c.estrategia||'')}), run 2 = ${esc(o.status)} (${esc(motLabel(o.motivo)||o.estrategia||'')})</li>`)});
    const dt=Math.abs(B.marcos.fim_s-A.marcos.fim_s);
    h+=`<h4 style="margin:18px 0 6px">Variabilidade: aeroespacial run 1 \u00d7 run 2</h4><p style="font-size:12.5px;margin:2px 0">Tempo total ${fs(A.marcos.fim_s)} \u00d7 ${fs(B.marcos.fim_s)} (diferen\u00e7a ${fs(dt)}, ${f1(dt/Math.max(A.marcos.fim_s,B.marcos.fim_s)*100,0)}%). Fontes aceitas ${A.funil.aceitos} \u00d7 ${B.funil.aceitos}; vagas ${A.funil.vagas_coletadas} \u00d7 ${B.funil.vagas_coletadas}; relevantes ${A.funil.relevantes} \u00d7 ${B.funil.relevantes}.</p>${dif.length?`<p style="font-size:12.5px;margin:4px 0">Candidatos cujo resultado mudou entre as execu\u00e7\u00f5es:</p><ul style="font-size:12.5px;margin:2px 0">${dif.join('')}</ul>`:'<p style="font-size:12.5px;margin:4px 0">Nenhum candidato mudou de resultado.</p>'}`;
  }
  $('#compare').innerHTML=h;
}

/* ---------- Veredito ---------- */
function renderVerdict(){
  $('#verdict').innerHTML=RUNS.map(r=>{
    const v=verdict(r);
    return `<div class="vcard"><h4>${esc(r.nicho)} \u00b7 ${esc(r.run)} <span class="tag ${v.all?'t-ok':'t-bad'}">${v.all?'ATENDE':'N\u00c3O ATENDE'} (${v.passed}/4)</span></h4>
      ${v.crit.map(c=>`<div class="crit"><div class="ico ${c.ok?'in':'hi'}">${c.ok?'\u2713':'\u2717'}</div><div><b>${c.n}</b>: ${c.t?fs(c.v):(c.c?usd(c.v):c.v)}</div><small>${c.d}</small></div>`).join('')}
      ${v.sc?`<div class="crit"><div class="ico mut">\u2248</div><div><b>Cen\u00e1rio com E2 estimado</b> (n\u00e3o medido): ${f1(v.sc.t[0])} / ${f1(v.sc.t[1])} / ${f1(v.sc.t[2])} s \u2192 ${v.sc.t[2]<=40?'<span class="in ind">dentro de 40 s mesmo no pior E2</span>':(v.sc.t[0]<=40?'<span class="ind lo">depende do E2</span>':'<span class="hi ind">estoura 40 s</span>')}; custo ${usd(v.sc.c)}</div><small>E2 = ${EST.E2.join(' / ')} s (m\u00edn/t\u00edpico/m\u00e1x) e ~US$ ${f1(r.custo.e2_estimado_usd,4)} por plano, valores do prot\u00f3tipo</small></div>`:`<div class="crit"><div class="ico in">\u2713</div><div><b>E2 medido</b> (${esc(r.planner.modelo)}): ${fs(span(r,'E2').d,2)}, ${usd(r.custo.e2_usd||0)}</div></div>`}</div>`}).join('');
  $('#verdictNote').innerHTML=`Fonte v\u00e1lida = ACEITO na sondagem (E5), como definido; a linha de detalhe mostra quantas realmente renderam vagas. Relevantes incluem as vagas do Gupy portal (fonte j\u00e1 existente); o detalhe separa as de fontes novas. Custo medido = Jev na E7 (US$ 0,042/1M tokens)${RUNS.every(e2m)?' + planejador E2':'; n\u00e3o inclui o LLM do planejador quando E2 n\u00e3o foi medido'}; n\u00e3o inclui a API de busca paga.`;
}

/* ---------- Achados ---------- */
function renderFindings(){
  const F=[];
  const nq=RUNS.reduce((a,r)=>a+r.consultas.length,0),bq=RUNS.reduce((a,r)=>a+r.consultas.filter(q=>q.status==='BLOQUEADO').length,0),sq=RUNS.reduce((a,r)=>a+r.consultas.filter(q=>q.status==='PULADA').length,0),okq=RUNS.reduce((a,r)=>a+r.consultas.filter(q=>q.status==='OK').length,0);
  const orgBusca=RUNS.reduce((a,r)=>a+r.candidatos.filter(c=>c.origem.includes('busca web')).length,0);
  const agro=RUNS.find(r=>r.nicho==='agronomia');
  const orgAgro=agro?agro.candidatos.filter(c=>c.origem.includes('busca web')&&/agrobase|bne|gupy/i.test(c.key)):[];
  if(okq===0) F.push(['bad','Busca web: n\u00e3o foi poss\u00edvel medir a descoberta org\u00e2nica',`<p>Das ${nq} consultas planejadas em ${RUNS.length} execu\u00e7\u00f5es, ${bq} receberam desafio anti-bot do ${PROVN}, ${sq} foram puladas por n\u00e3o insistirmos e ${okq} retornaram resultados. Candidatos de origem \u201cbusca web\u201d: <b>${orgBusca}</b>.</p><p>Por isso <b>n\u00e3o d\u00e1 para afirmar</b> se, no nicho agronomia, a busca encontraria Agrobase, BNE ou Gupy fora do plano${agro?` (candidatos de busca com esses nomes: ${orgAgro.length})`:''}. A hip\u00f3tese central \u2014 buscar portais nichados desconhecidos \u2014 continua <b>n\u00e3o validada</b>. ${PROVD?'Provedor de prot\u00f3tipo; em produ\u00e7\u00e3o seria API paga (custo e tempo da E3b n\u00e3o representados). ':''}N\u00e3o contornamos o bloqueio.</p>`]);
  else F.push(['ok','Busca web',`<p>${okq} de ${nq} consultas retornaram resultados; ${orgBusca} candidatos de origem busca web. ${agro?`No agronomia, candidatos de busca com Agrobase/BNE/Gupy: ${orgAgro.length?orgAgro.map(c=>esc(c.key)).join(', '):'nenhum'}.`:''}</p>`]);
  // alucinacao
  const al=RUNS.map(r=>{const inv=r.alucinacao.invalidos;return `<li><b>${esc(r.nicho)} (${esc(r.run)})</b>: ${inv.length} inv\u00e1lido(s) de ${r.alucinacao.sondados} dom\u00ednios de empregadores efetivamente sondados (${r.alucinacao.employers_plano} no plano)${inv.length?': '+inv.map(esc).join(', '):''}${(r.alucinacao.removidos_do_banco||[]).length?` \u00b7 <b>removidos do banco de empregadores</b> (n\u00e3o ser\u00e3o mais sondados): ${r.alucinacao.removidos_do_banco.map(esc).join(', ')}`:''}</li>`}).join('');
  const totInv=RUNS.reduce((a,r)=>a+r.alucinacao.invalidos.length,0),totSond=RUNS.reduce((a,r)=>a+r.alucinacao.sondados,0);
  F.push([totInv?'warn':'ok','Planejador por IA: dom\u00ednios inventados',`<p>Dom\u00ednio inv\u00e1lido = DNS inexistente ou 404 na home. ${totInv} de ${totSond} sondagens de empregadores do plano (${f1(totInv/Math.max(totSond,1)*100,0)}%, somando as execu\u00e7\u00f5es; aeroespacial conta duas vezes).</p><ul>${al}</ul><p class="mut">Amostra pequena: o plano foi escrito pelo assistente, n\u00e3o por um LLM pequeno em produ\u00e7\u00e3o; a taxa real de alucina\u00e7\u00e3o de um modelo barato pode ser maior. Dom\u00ednios que existem mas redirecionam ou s\u00e3o lentos n\u00e3o contam como inv\u00e1lidos.</p>`]);
  // bloqueios
  const blk={};
  RUNS.forEach(r=>r.candidatos.forEach(c=>{if(['captcha/403','robots','robots inacessivel','erro_conexao','fora_do_ar'].includes(c.motivo)){(blk[c.motivo]=blk[c.motivo]||new Set()).add(c.key)}}));
  const e6b=[];RUNS.forEach(r=>r.candidatos.forEach(c=>{if(c.e6&&c.e6.status==='BLOQUEADO')e6b.push(c.key)}));
  F.push([Object.keys(blk).length?'warn':'ok','Fontes bloqueadas ou inacess\u00edveis',Object.keys(blk).length?`<ul>${Object.entries(blk).map(([k,v])=>`<li><b>${esc(motLabel(k))}</b>: ${[...v].map(esc).join(', ')}</li>`).join('')}${e6b.length?`<li>Coleta (E6) bloqueada: ${e6b.map(esc).join(', ')}</li>`:''}</ul><p class="mut">Todos registrados como BLOQUEADO/REJEITADO/ADIADO e <b>n\u00e3o contornados</b>. Falhas de conex\u00e3o/robots 5xx podem ser transit\u00f3rias; site fora do ar (manuten\u00e7\u00e3o: t\u00edtulo de manuten\u00e7\u00e3o, HTTP 503) n\u00e3o conta seca nem espera: o mesmo dom\u00ednio teve resultado diferente entre execu\u00e7\u00f5es (ver compara\u00e7\u00e3o).</p>`:'<p>Nenhum bloqueio (403/429/captcha/robots) nesta amostra.</p>']);
  // extracao
  const sem={},lim=[],limAts=[],tmo={},e6t=[];
  RUNS.forEach(r=>r.candidatos.forEach(c=>{
    if(c.motivo==='sem_vagas_legiveis_por_maquina')(sem[c.key]=sem[c.key]||[]).push(r.id);
    if(c.motivo==='timeout')(tmo[c.key]=tmo[c.key]||[]).push(r.id);
    if(c.e6&&c.e6.status==='LIMITACAO'){lim.push(`${esc(c.key)} (${esc(c.ats||'')}, ${esc(r.id)})`);limAts.push(esc(c.ats||'?'));}
    if(c.e6&&['TIMEOUT','FALHA','VAZIO','FORMATO_MUDOU'].includes(c.e6.status))e6t.push(`${esc(c.key)} [${c.e6.status}] (${esc(r.id)})`);
  }));
  const nsem=Object.keys(sem).length,ntm=Object.keys(tmo).length;
  F.push(['warn','Extra\u00e7\u00e3o que falhou',`<ul><li><b>${nsem}</b> dom\u00ednio(s) sem ATS/JSON-LD/sitemap/feed leg\u00edvel por m\u00e1quina: ${Object.keys(sem).map(esc).join(', ')||'\u2014'}. Sites corporativos com vagas em JavaScript ou ATS n\u00e3o detectado ficam sem fonte.</li>
    <li><b>${ntm}</b> dom\u00ednio(s) estouraram o prazo de 10 s: ${Object.keys(tmo).map(k=>esc(k)+' ('+tmo[k].length+' exec.)').join(', ')||'\u2014'}. N\u00e3o \u00e9 prova de aus\u00eancia de vagas.${RUNS.some(r=>r.candidatos.some(c=>c.desistencia_antecipada))?` ${RUNS.reduce((a,r)=>a+r.candidatos.filter(c=>c.desistencia_antecipada).length,0)} sondagem(ns) desistiram antes (p\u00e1gina de vagas est\u00e1tica sem lista), contadas no item acima.`:''}</li>
    <li>Fontes ACEITAS mas <b>sem coletor no prot\u00f3tipo</b> (E6 com status LIMITACAO${lim.length?'; ATS: '+[...new Set(limAts)].join(', '):''}): ${lim.join('; ')||'nenhuma'}. Renderam 0 vagas e <b>n\u00e3o contam como fonte v\u00e1lida</b> no crit\u00e9rio de \u2265 3 fontes.</li>
    ${e6t.length?`<li>Coletas com problema: ${e6t.join('; ')}.</li>`:''}</ul>`]);
  // E3a
  const z=RUNS.filter(r=>r.funil.vagas_e3a===0);
  if(z.length) F.push(['warn','Fontes j\u00e1 conectadas (Gupy portal) n\u00e3o t\u00eam oferta para o nicho',`<p>Em ${z.map(r=>esc(r.id)).join(', ')} a API da Gupy devolveu <b>0 vagas</b> para todos os termos do plano (inclusive com filtro remoto). N\u00e3o \u00e9 falha do filtro: n\u00e3o h\u00e1 oferta indexada ali para esses termos; o nicho depende de fontes novas.</p>`]);
  // tempo
  const tt=RUNS.map(r=>{const e5=span(r,'E5'),e6=span(r,'E6'),e7=span(r,'E7');return `<li><b>${esc(r.id)}</b>: total ${fs(r.marcos.fim_s)}; E5 ${fs(e5&&e5.d)} (${f1(e5?e5.d/r.marcos.fim_s*100:0,0)}% do total), E6 ${fs(e6&&e6.d)}, E7 ${fs(e7&&e7.d)}</li>`}).join('');
  const over=RUNS.filter(r=>r.marcos.fim_s>40).length,overE2=RUNS.filter(r=>!e2m(r)&&r.marcos.fim_s+EST.E2[2]>40).length,semE2=RUNS.filter(r=>!e2m(r)).length;
  F.push(['ok','Onde o tempo \u00e9 gasto',`<ul>${tt}</ul><p>${over?`${over} execu\u00e7\u00e3o(\u00f5es) passaram de 40 s.`:'Nenhuma execu\u00e7\u00e3o passou de 40 s.'} A sondagem (E5) domina por causa de sites lentos e do prazo de 10 s; a 1\u00aa fonte aceita aparece entre ${fs(Math.min(...RUNS.filter(r=>r.marcos.primeira_fonte_aceita_s).map(r=>r.marcos.primeira_fonte_aceita_s)))} e ${fs(Math.max(...RUNS.filter(r=>r.marcos.primeira_fonte_aceita_s).map(r=>r.marcos.primeira_fonte_aceita_s)))}.${semE2?` Somando E2 estimado (+${EST.E2[0]}\u2013${EST.E2[2]} s), ${overE2} de ${semE2} execu\u00e7\u00f5es sem E2 medido passariam de 40 s no pior caso do E2.`:''}</p>`]);
  // variacao
  const a1=RUNS.find(r=>r.nicho==='aeroespacial'&&r.run==='run 1'),a2=RUNS.find(r=>r.nicho==='aeroespacial'&&r.run==='run 2');
  if(a1&&a2) F.push(['ok','Variabilidade entre execu\u00e7\u00f5es',`<p>Aeroespacial run 1 \u00d7 run 2: ${fs(a1.marcos.fim_s)} \u00d7 ${fs(a2.marcos.fim_s)}; E5 ${fs(span(a1,'E5').d)} \u00d7 ${fs(span(a2,'E5').d)}. Duas execu\u00e7\u00f5es n\u00e3o bastam para uma distribui\u00e7\u00e3o; use como indica\u00e7\u00e3o de ordem de grandeza.</p>`]);
  // vieses
  const jn=RUNS.reduce((a,r)=>a+r.funil.classificadas,0);
  F.push(['warn','Vieses e limites desta medi\u00e7\u00e3o',`<ul>
    ${semE2?'<li><b>E2 n\u00e3o medido</b> em '+semE2+' execu\u00e7\u00e3o(\u00f5es): tempo/custo do planejador s\u00e3o estimativas do prot\u00f3tipo e o plano veio de plans.json (escrito manualmente; qualidade possivelmente melhor que a de um modelo barato). Rode com <code>--planner openai</code>.</li>':'<li><b>E2 medido</b> com um LLM barato: a qualidade do plano (dom\u00ednios inventados, termos) \u00e9 parte do resultado.</li>'}
    ${PROVD?'<li><b>DuckDuckGo \u00e9 s\u00f3 provedor de prot\u00f3tipo</b>: E3b n\u00e3o representa uma API de busca paga (use --search brave|tavily).</li>':''}
    <li><b>Amostra pequena</b>: 3 nichos, 4 execu\u00e7\u00f5es, 1 hor\u00e1rio, 1 rede. Tempos de sites externos variam com hor\u00e1rio e cache.</li>
    <li><b>Relev\u00e2ncia</b> = julgamento do Jev (${jn} classifica\u00e7\u00f5es) sobre t\u00edtulo/empresa/local/trecho de 300 caracteres, sem r\u00f3tulo humano; fit \u2265 0,7 pode superestimar (ex.: t\u00e9cnico de enfermagem para perfil de enfermeiro) ou subestimar vagas sem descri\u00e7\u00e3o.</li>
    <li>Relevantes do <b>Gupy portal</b> n\u00e3o s\u00e3o descoberta: j\u00e1 eram coletados sem a arquitetura nova. Reporte sempre as de fontes novas separadamente.</li>
    <li>Prot\u00f3tipo l\u00ea no m\u00e1ximo ${50} vagas por fonte, 8 p\u00e1ginas por fonte JSON-LD/sitemap e s\u00f3 coleta Greenhouse, Lever, Ashby e Gupy de empresa; 1 req/s por host torna 8 p\u00e1ginas incompat\u00edveis com o or\u00e7amento de 8 s.</li>
    <li>E7 roda depois de E6 (n\u00e3o em pipeline); local ok depende de campos da fonte (UF/remoto) e \u00e9 \u201c?\u201d quando ausente.</li></ul>`]);
  $('#findings').innerHTML=F.map(([k,t,b])=>`<div class="find ${k}"><h4>${t}</h4>${b}</div>`).join('');
  $('#foot').textContent='Relat\u00f3rio standalone gerado por gerar_relatorio.py a partir de results.json. Nenhum dado de produ\u00e7\u00e3o foi lido ou gravado.';
}

function renderAll(){renderCards();renderTabs();renderGantt();renderDetail();renderCmp();renderFunnel();renderRastro();renderCompare();renderVerdict();renderFindings()}
document.querySelectorAll('#modeSeg button').forEach(b=>b.onclick=()=>{S.mode=b.dataset.m;document.querySelectorAll('#modeSeg button').forEach(x=>x.classList.toggle('on',x===b));renderGantt()});
renderTop();renderAll();
</script>
</body>
</html>
'''


def main():
    import argparse
    ap = argparse.ArgumentParser(description="Gera o relatorio HTML a partir de results.json")
    ap.add_argument("--in", dest="inp", default="results.json")
    ap.add_argument("--out", default="relatorio-descoberta.html")
    a = ap.parse_args()
    data = json.load(open(os.path.join(HERE, a.inp), encoding="utf-8"))
    for r in data["runs"]:
        r["funil"].setdefault("consultas_ok", 0)
    blob = json.dumps(data, ensure_ascii=False).replace("</", "<\\/")
    out = TEMPLATE.replace("__DATA__", blob)
    with open(os.path.join(HERE, a.out), "w", encoding="utf-8") as f:
        f.write(out)
    print(a.out + ":", len(out) // 1024, "KB")


if __name__ == "__main__":
    main()
