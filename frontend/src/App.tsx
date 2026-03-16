import React, { useEffect, useRef, useState } from 'react'

type Latest = { ts: string; patient_id: string; hr?: number; spo2?: number; steps?: number; motion?: number }
type Alert = { id: string; patient_id: string; type: string; severity: string; status: string; opened_at: string; resolved_at?: string }
type Config = { mode: 'local'|'aws'; apiBase: string; wsUrl?: string; pollMs: number }

const loadConfig = async (): Promise<Config> => {
  const res = await fetch('/config.json'); return res.json()
}

export default function App(){
  const [cfg, setCfg] = useState<Config | null>(null)
  const [latest, setLatest] = useState<Latest | null>(null)
  const [alerts, setAlerts] = useState<Alert[]>([])
  const [series, setSeries] = useState<{ts:number, hr:number|null, spo2:number|null}[]>([])
  const wsRef = useRef<WebSocket | null>(null)
  const patientId = 'p1'

  useEffect(()=>{ loadConfig().then(setCfg) },[])

  useEffect(()=>{
    if(!cfg) return
    // initial fetches
    fetch(`${cfg.apiBase}/api/alerts?patient_id=${patientId}`).then(r=>r.json()).then(setAlerts).catch(()=>{})
    fetch(`${cfg.apiBase}/api/vitals/${patientId}?hours=24`).then(r=>r.json()).then((rows:any[])=>{
      const mapped = rows.map(r => ({ ts: new Date(r.ts).getTime(), hr: r.hr ?? null, spo2: r.spo2 ?? null }))
      setSeries(mapped)
    }).catch(()=>{})
    if(cfg.mode === 'local' && cfg.wsUrl){
      const ws = new WebSocket(cfg.wsUrl); wsRef.current = ws
      ws.onmessage = (e)=>{
        const msg = JSON.parse(e.data)
        if(msg.type==='latest'){
          setLatest(msg.data as Latest)
          setSeries(s => [...s, { ts: new Date(msg.data.ts).getTime(), hr: msg.data.hr ?? null, spo2: msg.data.spo2 ?? null }])
        }
        if(msg.type==='alert') setAlerts(prev => [msg.data as Alert, ...prev])
      }
      ws.onopen = ()=> ws.send('hi')
      return ()=> ws.close()
    }else if(cfg.mode === 'aws' && cfg.pollMs>0){
      const iv = setInterval(async ()=>{
        try {
          const lv = await fetch(`${cfg.apiBase}/latest/${patientId}`).then(r=>r.json())
          setLatest(lv)
          setSeries(s => [...s, { ts: new Date(lv.ts).getTime(), hr: lv.hr ?? null, spo2: lv.spo2 ?? null }])
          const als = await fetch(`${cfg.apiBase}/alerts?patientId=${patientId}`).then(r=>r.json())
          setAlerts(als)
        } catch {}
      }, cfg.pollMs)
      return ()=> clearInterval(iv)
    }
  },[cfg])

  const ack = async (id:string)=>{
    if(!cfg) return
    await fetch(`${cfg.apiBase}/api/alerts/${id}/ack`, {method:'POST'}).catch(()=>{})
    // For AWS mode: Lambda routes are without '/api' prefix, handle both:
    await fetch(`${cfg.apiBase}/alerts/${id}/ack`, {method:'POST'}).catch(()=>{})
    setAlerts(a => a.map(x => x.id===id? {...x, status:'acked'}: x))
  }
  const resolve = async (id:string)=>{
    if(!cfg) return
    await fetch(`${cfg.apiBase}/api/alerts/${id}/resolve`, {method:'POST'}).catch(()=>{})
    await fetch(`${cfg.apiBase}/alerts/${id}/resolve`, {method:'POST'}).catch(()=>{})
    setAlerts(a => a.map(x => x.id===id? {...x, status:'resolved'}: x))
  }

  return (
    <div style={{fontFamily:'system-ui, sans-serif', padding:16, maxWidth:1100, margin:'0 auto'}}>
      <h1>MedTrack — {cfg?.mode?.toUpperCase() || '...'} Mode</h1>
      <section style={{display:'grid', gridTemplateColumns:'repeat(4, 1fr)', gap:12, marginTop:16}}>
        <Card title="Heart Rate" value={latest?.hr ?? '--'} unit="bpm" />
        <Card title="SpO₂" value={latest?.spo2 ?? '--'} unit="%" />
        <Card title="Steps" value={latest?.steps ?? '--'} />
        <Card title="Motion" value={latest?.motion?.toFixed(2) ?? '--'} />
      </section>
      <section style={{marginTop:24}}>
        <h2>24h Trend</h2>
        <MiniChart data={series} />
      </section>
      <h2 style={{marginTop:24}}>Alerts</h2>
      <div style={{display:'flex', flexDirection:'column', gap:8}}>
        {alerts.length === 0 && <div>No alerts yet.</div>}
        {alerts.map(a => (
          <div key={a.id} style={{border:'1px solid #ddd', borderRadius:8, padding:12, background:a.status==='open'?'#fff6f6':a.status==='acked'?'#fffdf0':'#f7fff7'}}>
            <div style={{display:'flex', justifyContent:'space-between'}}>
              <strong>{a.severity.toUpperCase()} • {a.type}</strong>
              <span>Status: {a.status}</span>
            </div>
            <div>Patient: {a.patient_id} • Opened: {new Date(a.opened_at).toLocaleString()}</div>
            <div style={{marginTop:8, display:'flex', gap:8}}>
              {a.status === 'open' && <button onClick={()=>ack(a.id)}>Acknowledge</button>}
              {a.status !== 'resolved' && <button onClick={()=>resolve(a.id)}>Resolve</button>}
            </div>
          </div>
        ))}
      </div>
    </div>
  )
}

function Card({title, value, unit}:{title:string, value:any, unit?:string}){
  return (<div style={{border:'1px solid #ddd', borderRadius:12, padding:12}}>
    <div style={{color:'#666', fontSize:12}}>{title}</div>
    <div style={{fontSize:28, fontWeight:700}}>{value} {unit ?? ''}</div>
  </div>)
}

function MiniChart({data}:{data:{ts:number, hr:number|null, spo2:number|null}[]}){
  const ref = useRef<HTMLCanvasElement|null>(null)
  useEffect(()=>{
    const cvs = ref.current; if(!cvs) return
    const ctx = cvs.getContext('2d')!; const W=cvs.width, H=cvs.height
    ctx.clearRect(0,0,W,H); if(data.length===0) return
    const xs = data.map(d=>d.ts)
    const ys = data.flatMap(d=>[d.hr ?? undefined, d.spo2 ?? undefined]).filter((x):x is number=>typeof x==='number')
    const x0 = Math.min(...xs), x1 = Math.max(...xs)
    const y0 = Math.min(...ys, 60), y1 = Math.max(...ys, 100)
    const xscale = (x:number)=> (W-40)*(x-x0)/(x1-x0+1)+30
    const yscale = (y:number)=> H-20-(H-40)*(y-y0)/(y1-y0+1)
    ctx.strokeStyle='#eee'; ctx.beginPath()
    for(let i=0;i<5;i++){ const y=20+i*(H-40)/4; ctx.moveTo(30,y); ctx.lineTo(W-10,y) } ctx.stroke()
    // HR
    ctx.beginPath(); let s=false
    data.forEach(d=>{ if(d.hr==null) return; const x=xscale(d.ts), y=yscale(d.hr); if(!s){ctx.moveTo(x,y); s=true}else ctx.lineTo(x,y) })
    ctx.strokeStyle='#d33'; ctx.stroke()
    // SpO2
    ctx.beginPath(); s=false
    data.forEach(d=>{ if(d.spo2==null) return; const x=xscale(d.ts), y=yscale(d.spo2); if(!s){ctx.moveTo(x,y); s=true}else ctx.lineTo(x,y) })
    ctx.strokeStyle='#339'; ctx.stroke()
    // axes
    ctx.strokeStyle='#888'; ctx.beginPath(); ctx.moveTo(30,20); ctx.lineTo(30,H-20); ctx.lineTo(W-10,H-20); ctx.stroke()
    ctx.fillStyle='#444'; ctx.fillText('HR/SpO₂ (24h)', 10, 12)
  }, [data])
  return <canvas ref={ref} width={900} height={260} style={{maxWidth:'100%', border:'1px solid #eee', borderRadius:8}}/>
}
