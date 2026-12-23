// Observation harness, not the oracle: this is precisely the SQL module called by the UI.
import {spawnSync} from 'node:child_process'
import {pathToFileURL} from 'node:url'
const [modulePath, bridge, dir, python, periods] = process.argv.slice(2)
const {runMartQuery}=await import(pathToFileURL(modulePath))
const con={async query(sql){
  const p=spawnSync(python,[bridge],{input:sql,cwd:dir,encoding:'utf8',timeout:30000,maxBuffer:4096000})
  if(p.status!==0) throw new Error(p.stderr)
  const rows=JSON.parse(p.stdout);return {get:i=>rows[i],toArray:()=>rows}
}}
const all=[]
for(const [period,store,sku] of JSON.parse(periods)){
 const x=await runMartQuery(con,{period,device:store,channel:'',country:''},'command',sku?[{dimension:'product_id',value:sku}]:[])
 all.push({current:x.current,prior:x.previous,priorAvailable:x.context.comparisonAvailable})
}
console.log(JSON.stringify(all))
