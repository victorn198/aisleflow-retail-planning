import { useState } from 'react'
import { CheckCircle2, DatabaseZap, LoaderCircle } from 'lucide-react'
import { connection } from './duckdbClient'
import type { Lang } from './types'

export function MartVerifier({ file, lang }: { file: 'mart_inventory_risk.parquet'; lang: Lang }) {
  const [state, setState] = useState<'idle'|'loading'|'ready'|'error'>('idle')
  const [rows, setRows] = useState(0)
  const verify = async () => {
    setState('loading')
    try {
      // Same allowlisted risk mart and same engine as the dashboard, not a second worker.
      if (file !== 'mart_inventory_risk.parquet') throw Error('Unrecognized mart')
      const con = await connection()
      const result = await con.query("SELECT count(*) AS rows FROM read_parquet('risk.parquet')")
      setRows(Number(result.get(0)?.rows ?? 0))
      setState('ready')
    } catch { setState('error') }
  }
  return <button className={`mart-verify ${state}`} onClick={verify} disabled={state === 'loading'} aria-live="polite">
    {state === 'loading' ? <LoaderCircle className="spin" size={17}/> : state === 'ready' ? <CheckCircle2 size={17}/> : <DatabaseZap size={17}/>}
    {state === 'ready' ? `${rows.toLocaleString()} ${lang === 'pt' ? 'linhas verificadas no navegador' : 'rows verified in-browser'}` : state === 'error' ? (lang === 'pt' ? 'Falha na verificação. Tentar novamente' : 'Verification failed. Retry') : (lang === 'pt' ? 'Verificar mart com DuckDB-WASM' : 'Verify mart with DuckDB-WASM')}
  </button>
}
