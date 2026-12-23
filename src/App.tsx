import { useEffect, useRef, useState } from 'react'
import { Activity, ChevronDown, ChevronUp, ExternalLink, Languages, RotateCcw, Route, Sparkles } from 'lucide-react'
import { BarChart, DataGrid, DecisionNote, MetricCard, TrendChart } from './components'
import { CalculationNotes } from './CalculationNotes'
import { ui } from './i18n'
import { loadPlanningOpening } from './planningOpening'
import { MartVerifier } from './MartVerifier'
import { queryMart, type DrillItem, type MartResult } from './queryMart'
import { PageInsight, type ForecastEvaluation } from './innovation'
import type { DashboardData, Lang } from './types'

export default function App() {
  const [data, setData] = useState<DashboardData | null>(null)
  const [lang, setLang] = useState<Lang>(() => (localStorage.getItem('aisleflow-lang') as Lang) || 'en')
  const [pageId, setPageId] = useState('command')
  const [filters, setFilters] = useState({ channel: '', device: '', country: '', period:'30' as '7'|'30'|'90'|'all' })
  const [mart, setMart] = useState<MartResult | null>(null)
  const [forecast,setForecast]=useState<ForecastEvaluation>()
  const [queryState,setQueryState]=useState<'loading'|'ready'|'error'>('loading')
  const [drillPath,setDrillPath]=useState<DrillItem[]>([])
  const [manifestFailed, setManifestFailed] = useState(false)
  const [manifestAttempt, setManifestAttempt] = useState(0)
  const [queryAttempt, setQueryAttempt] = useState(0)
  const interactiveStarted = useRef(false)
  const [resultSource, setResultSource] = useState<'prepared' | 'live'>('live')
  const drillHeading = useRef<HTMLSpanElement>(null)
  const returnToDrill = useRef(false)
  const t = ui[lang]
  useEffect(() => {
    const controller = new AbortController()
    setManifestFailed(false)
    fetch('./data/dashboard.json', { signal: controller.signal })
      .then(response => { if (!response.ok) throw Error('Dashboard unavailable'); return response.json() })
      .then(payload => {
        if (!payload?.pages?.length || !payload.meta || !payload.filters) throw Error('Invalid dashboard')
        if (!controller.signal.aborted) setData(payload)
      })
      .catch(() => { if (!controller.signal.aborted) setManifestFailed(true) })
    return () => controller.abort()
  }, [manifestAttempt])
  useEffect(()=>{fetch('./data/forecast_evaluation.json').then(r=>{if(!r.ok)throw Error('Forecast unavailable');return r.json()}).then(f=>{if(typeof f?.selected_model==='string'&&Number.isFinite(f.holdout_observations))setForecast(f)}).catch(()=>setForecast(undefined))},[])
  useEffect(() => { localStorage.setItem('aisleflow-lang', lang); document.documentElement.lang = lang === 'pt' ? 'pt-BR' : 'en' }, [lang])
  useEffect(() => { window.scrollTo({ top: 0, left: 0, behavior: 'auto' }) }, [pageId])
  useEffect(() => {
    if (!data) return
    let active = true
    const controller = new AbortController()
    const isDefault = pageId === 'command' && filters.period === '30' &&
      !filters.channel && !filters.device && !filters.country && !drillPath.length && queryAttempt === 0
    if (!isDefault) interactiveStarted.current = true
    setMart(null)
    setQueryState('loading')
    async function load() {
      if (!interactiveStarted.current) {
        try {
          const opening = await loadPlanningOpening(controller.signal)
          if (active) { setMart(opening); setResultSource('prepared'); setQueryState('ready') }
          return
        } catch {
          if (!active) return
          // Missing/stale prepared evidence never becomes a placeholder KPI.
          // Recompute the actual result instead, or display an explicit error.
          interactiveStarted.current = true
        }
      }
      const live = await queryMart(filters, pageId, drillPath)
      if (active) { setMart(live); setResultSource('live'); setQueryState('ready') }
    }
    load().catch(error => { if (active) { console.error(error); setQueryState('error') } })
    return () => { active = false; controller.abort() }
  }, [filters.channel, filters.device, filters.country, filters.period, pageId, drillPath, data, queryAttempt])
  useEffect(() => {
    if (queryState === 'ready' && returnToDrill.current && drillHeading.current) {
      returnToDrill.current = false
      drillHeading.current.focus()
    }
  }, [queryState, mart])
  if (!data) return <main className="loading">{manifestFailed
    ? <div className="query-error" role="alert">{t.manifestError}<button onClick={() => setManifestAttempt(n => n + 1)}>{t.retry}</button></div>
    : <span role="status"><Activity className="spin" aria-hidden="true" /> {t.loading}</span>}</main>
  const page = data.pages.find(p => p.id === pageId) ?? data.pages[0]
  const metrics = mart ? page.metrics.map(metric => ({ ...metric, value: mart.current[metric.id] ?? 0, previous: mart.context.comparisonAvailable ? (mart.previous[metric.id] ?? 0) : 0 })) : []
  const trend = mart?.trend ?? []
  const breakdown=mart?.breakdown ?? [],detail=mart?.detail ?? []
  const riskVisible=detail.filter(row=>String(row.risk_status).match(/Critical|Out of stock|Low stock/)).length
  const reviewChecks=detail.filter(row=>'status'in row&&String(row.status)!=='Passed').length
  const findingByPage:Record<string,{en:string;pt:string}> = mart ? {
    command:{en:`${mart.context.topDriver} contributes ${(mart.context.topShare*100).toFixed(1)}% of scoped sales; ${riskVisible} visible items require inventory review.`,pt:`${mart.context.topDriver} contribui com ${(mart.context.topShare*100).toFixed(1)}% das vendas; ${riskVisible} itens visíveis exigem revisão.`},
    forecast:forecast ? {en:`${String(forecast.selected_model).replaceAll('_',' ')} is selected after ${forecast.holdout_observations} holdout observations for the next observed sales date.`,pt:`${String(forecast.selected_model).replaceAll('_',' ')} foi selecionado após ${forecast.holdout_observations} observações de teste para a próxima data com vendas observadas.`} : {en:'Forecast evaluation unavailable; no model choice can be verified.',pt:'Avaliação da previsão indisponível; não é possível confirmar o modelo escolhido.'},
    risk:{en:`${riskVisible} visible positions are at risk; ${mart.context.topDriver} carries the largest demand exposure.`,pt:`${riskVisible} posições visíveis estão em risco; ${mart.context.topDriver} concentra a maior exposição de demanda.`},
    explorer:{en:`${mart.context.topDriver} contributes ${(mart.context.topShare*100).toFixed(1)}% of scoped network sales.`,pt:`${mart.context.topDriver} contribui com ${(mart.context.topShare*100).toFixed(1)}% das vendas da rede no recorte.`},
    replenishment:{en:`The current snapshot suggests ${Math.round(mart.current.reorder??0).toLocaleString()} units before lead-time and safety-stock assumptions.`,pt:`O snapshot atual sugere ${Math.round(mart.current.reorder??0).toLocaleString('pt-BR')} unidades antes das premissas de prazo e segurança.`},
    trust:{en:`${Math.round(mart.current.rows??0).toLocaleString()} mart rows cover ${Math.round(mart.current.coverage??0)} days; ${reviewChecks} checks need review.`,pt:`${Math.round(mart.current.rows??0).toLocaleString('pt-BR')} linhas cobrem ${Math.round(mart.current.coverage??0)} dias; ${reviewChecks} testes exigem revisão.`}
  } : {}
  const actionByPage:Record<string,{en:string;pt:string}>={
    command:{en:'Assign the risk queue, then test replenishment assumptions before purchase approval.',pt:'Atribua a fila de risco e teste as premissas antes de aprovar compras.'},
    forecast:{en:'Use the selected baseline for planning; do not promote the trend model without measurable backtest gain.',pt:'Use o baseline selecionado; não promova o modelo de tendência sem ganho mensurável.'},
    risk:{en:'Resolve stockouts and critical gaps first, then review demand exposure by division and store.',pt:'Resolva rupturas e gaps críticos primeiro; depois revise a exposição por divisão e loja.'},
    explorer:{en:'Compare leader growth with margin and tail performance before reallocating volume.',pt:'Compare crescimento do líder, margem e cauda antes de redistribuir volume.'},
    replenishment:{en:'Set lead time, safety stock and demand scenario, then submit the simulated recommendation for human review.',pt:'Defina prazo, segurança e demanda; depois envie a recomendação simulada para revisão humana.'},
    trust:{en:'Block operational use when a required check fails or source coverage is insufficient.',pt:'Bloqueie uso operacional quando um teste necessário falhar ou a cobertura for insuficiente.'}
  }
  const finding=mart?(findingByPage[page.id]?.[lang]??page.finding[lang]):page.finding[lang]
  const action=actionByPage[page.id]?.[lang]??page.action[lang]
  const comparisonAvailable=mart?.context.comparisonAvailable??false
  const comparisonLabel=comparisonAvailable?(lang==='pt'?`vs. ${filters.period} dias anteriores`:`vs. previous ${filters.period} days`):(lang==='pt'?'sem janela anterior':'no prior window')
  const periodOptions = [
    ['7', lang === 'pt' ? '7 dias' : '7 days'],
    ['30', lang === 'pt' ? '30 dias' : '30 days'],
    ['90', lang === 'pt' ? '90 dias' : '90 days'],
    ['all', lang === 'pt' ? 'Histórico' : 'History']
  ] as const
  const snapshotMetrics=new Set(['risk','stock','reorder'])
  const select = (label: string, key: keyof typeof filters, values: string[]) => <label className="filter"><span>{label}</span><div><select disabled={queryState==='loading'} value={filters[key]} onChange={e => {setDrillPath([]);setFilters(v => ({ ...v, [key]: e.target.value }))}}><option value="">{t.all}</option>{values.map(v => <option key={v}>{v}</option>)}</select><ChevronDown size={15} /></div></label>
  const changePage=(id:string)=>{returnToDrill.current=false;setPageId(id);setDrillPath([])}
  const changeDrill=(path:DrillItem[])=>{returnToDrill.current=true;setDrillPath(path)}
  const drill=(name:string)=>{if(mart?.context.canDrill)changeDrill([...drillPath,{dimension:mart.context.dimension as DrillItem['dimension'],value:name}])}
  const names = lang==='pt' ? {division:'Divisão',store:'Loja',product_id:'Produto',channel:'Canal'} : {division:'Division',store:'Store',product_id:'Product',channel:'Channel'}

  return <div className="app-shell">
    <header className="topbar"><a className="brand" href="#top"><span className="brand-mark"><Route /></span><span><b>AisleFlow</b><small>Retail Planning</small></span></a><nav>{data.pages.map(p => <button aria-current={p.id === page.id ? 'page' : undefined} className={p.id === page.id ? 'active' : ''} onClick={() => changePage(p.id)} key={p.id}>{p.title[lang]}</button>)}</nav><button className="language" onClick={() => setLang(lang === 'en' ? 'pt' : 'en')}><Languages size={17} />{lang === 'en' ? 'PT' : 'EN'}</button></header>
    <main id="top">
      <section className="page-head"><div><span className="eyebrow"><Sparkles size={15} />{page.eyebrow[lang]}</span><h1>{page.title[lang]}</h1><p>{page.question[lang]}</p></div><div className="source-stamp"><span>{t.source}</span><b>{data.meta.source}</b><small>{data.meta.period}</small></div></section>
      <section className="filterbar"><div className="filter-heading"><span>{t.filters}</span><small>{data.meta.rows.toLocaleString(lang==='pt'?'pt-BR':'en-US')} {t.rows}</small></div><div className="period-control"><span>{lang==='pt'?'Período':'Period'}</span><div className="period-options">{periodOptions.map(([value,label])=><button key={value} aria-pressed={filters.period===value} className={filters.period===value?'active':''} disabled={queryState==='loading'} onClick={()=>{setDrillPath([]);setFilters(v=>({...v,period:value}))}}>{label}</button>)}</div></div><div className="comparison-contract"><span>{lang==='pt'?'Comparar vendas com':'Compare sales with'}</span><b>{filters.period==='all'?(lang==='pt'?'Sem baseline':'No baseline'):(lang==='pt'?'Período anterior equivalente':'Previous equivalent period')}</b></div>{select(t.channel, 'channel', data.filters.channels)}{select(t.device, 'device', data.filters.devices)}{select(t.country, 'country', data.filters.countries)}<button className="reset" onClick={() => {setDrillPath([]);setFilters({ channel: '', device: '', country: '',period:'30' })}}><RotateCcw size={15} />{t.reset}</button></section>
      {queryState==='loading'&&<div className="loading" role="status">{lang==='pt'?'Calculando o recorte selecionado...':'Calculating selected scope...'}</div>}
      {queryState==='error'&&<div className="query-error" role="alert">{lang==='pt'?'Não foi possível recalcular o recorte.':'The selected scope could not be recalculated.'}<button onClick={()=>setQueryAttempt(n=>n+1)}>{t.retry}</button></div>}
      {queryState==='ready'&&mart&&<><p className="scope-caption" data-result-source={resultSource}>{resultSource==='prepared' && <span>{lang==='pt'?'Abertura calculada dos dados publicados · ':'Prepared from published data · '}</span>}<b>{mart.context.currentStart} — {mart.context.currentEnd}</b> · {comparisonAvailable ? `${lang==='pt'?'vendas comparadas com':'sales compared with'} ${filters.period} ${lang==='pt'?'dias anteriores':'prior days'}` : (lang==='pt'?'histórico completo, sem baseline':'complete history, no baseline')} · {t.inventoryScope}{Number.isFinite(mart.current.inventory_review)&&mart.current.inventory_review>0&&<span className="snapshot-exclusions"> {lang==='pt'
        ? `Sugestão parcial: ${mart.current.inventory_review.toLocaleString('pt-BR')} posições de estoque foram excluídas e precisam de revisão.`
        : `Partial recommendation: ${mart.current.inventory_review.toLocaleString('en-US')} inventory positions are excluded and need review.`}</span>}</p><section className="metrics">{metrics.map(metric => {const isSnapshot=snapshotMetrics.has(metric.id);return <MetricCard key={metric.id} metric={metric} lang={lang} prior={isSnapshot?(lang==='pt'?'snapshot atual':'current snapshot'):comparisonLabel} valueAvailable={metric.id!=='margin'||mart.current.sales!==0} comparisonAvailable={comparisonAvailable&&!isSnapshot&&metric.previous!==0&&(metric.id!=='margin'||(mart.current.sales!==0&&mart.previous.sales!==0))} />})}</section>
      <CalculationNotes lang={lang} mart={mart} />
      <section className="decision-strip"><DecisionNote title={t.finding}>{finding}</DecisionNote><DecisionNote title={t.action} action>{action}</DecisionNote></section>
      <section className="analysis-grid"><article className="panel wide"><div className="panel-title"><h2>{page.trendTitle[lang]}</h2><span>{lang==='pt'?'Comparação temporal':'Time comparison'}</span></div><TrendChart data={trend} lang={lang} /></article><article className="panel"><div className="panel-title"><h2>{page.breakdownTitle[lang]}</h2><span>{mart.context.canDrill?t.drillHint:t.lastLevel}</span></div><div className="drillbar"><span ref={drillHeading} tabIndex={-1}>{lang==='pt'?'Caminho':'Path'}: {drillPath.map(item=><span key={`${item.dimension}-${item.value}`}>{item.value} / </span>)}<b>{names[mart.context.dimension as keyof typeof names]}</b></span><div><button disabled={!drillPath.length} onClick={()=>changeDrill(drillPath.slice(0,-1))}><ChevronUp/>{lang==='pt'?'Voltar nível':'Drill up'}</button><button disabled={!drillPath.length} onClick={()=>changeDrill([])}><RotateCcw/>{lang==='pt'?'Início':'Reset'}</button></div></div><BarChart data={breakdown} lang={lang} onSelect={mart.context.canDrill?drill:undefined}/></article></section>
      <PageInsight pageId={page.id} values={mart.current} trend={trend} breakdown={breakdown} detail={detail} forecast={forecast} lang={lang}/>
      <section className="panel detail"><div className="panel-title"><h2>{page.detailTitle[lang]}</h2><span>{t.details}</span></div><DataGrid rows={detail} /></section>
      <section className="trust"><div><h2>{t.trust}</h2><p>{data.meta.limitations[lang]}</p>{page.id === 'trust' && <MartVerifier file="mart_inventory_risk.parquet" lang={lang}/>}</div><div><span>Built</span><b>{data.meta.builtAt}</b></div><div><span>Rows</span><b>{data.meta.rows.toLocaleString()}</b></div></section>
      </>}
    </main>
    <footer><span>AisleFlow · Portfolio case by Victor N.</span><a href="mailto:victorn198@outlook.com">{t.contact}<ExternalLink size={14} /></a></footer>
  </div>
}
