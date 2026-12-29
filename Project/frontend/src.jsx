import React,{useState,useEffect} from 'react'
import {createRoot} from 'react-dom/client'
import './style.css'
const pages=['Dashboard','Network topology','Fault tolerance','Traffic optimization','Network automation','Security','Programming lab','Network analytics','Course outcomes','System logs']
const labels={baseline:'Check connectivity',fail:'Disable primary',recover:'Restore primary',disconnect:'Disconnect WAN',connect:'Reconnect WAN',wrong_vlan:'Misassign HR',fix_vlan:'Restore HR',dns_down:'Disable server link',dns_up:'Restore server link',loss:'Inject loss',clear_loss:'Clear loss',diagnose:'Diagnose & repair',traffic:'Start 12s load',stop:'Stop load',multicast:'Test multicast',backup:'Save backup',restore:'Restore backup',ansible:'Run Ansible',security:'Test isolation',sockets:'Test UDP, HTTP, TLS & DNS',transfer:'TCP file round trip',transport:'Run TCP model',capture:'Capture at 3 points'}
const courses=[
['Measurement','MTU, RTT distribution, loss, utilization, capture and delay analysis','capture'],
['Transport','C sockets, framing, TLS, file transfer and TCP model. Partial • kernel TCP, no 10k benchmark','sockets transfer transport'],
['Routing','VLSM, DHCP relay, DNS, NAT, IPv6, OSPF and path recovery. Single first hop','baseline fail recover'],
['Data link','VLANs, trunks, MAC tables, RSTP, LACP and link calculations. RF is theoretical','security theory'],
['Operations','ACLs, troubleshooting, configuration history and reconciliation','ansible backup restore diagnose'],
['Predictability','HTB, DSCP, congestion, jitter and IGMP. Clock and voice models are illustrative','traffic multicast']]
const pos={remote:[403,37],edge:[403,114],primary:[257,193],backup:[549,193],gw:[403,270],core:[403,347],access1:[172,424],access2:[562,424],hr:[80,510],it:[234,510],finance:[390,510],servers:[548,510],mgmt:[709,510],guard:[684,347]}
const links='remote-edge edge-primary edge-backup primary-gw backup-gw gw-core core-access1 core-access2 access1-hr access1-it access2-finance access2-servers access2-mgmt access2-guard'.split(' ')
const names={gw:'Gateway',hr:'HR · 10',it:'IT · 20',finance:'Finance · 30',servers:'Services · 40',mgmt:'Mgmt · 99',guard:'RSTP peer'}
function parse(x){try{return JSON.parse(x)}catch{return x}}
function Raw({v}){return <pre>{typeof v==='string'?v:JSON.stringify(v,null,2)}</pre>}
function Panel({title,children}){return <section><h3>{title}</h3>{children}</section>}
function MapView({s}){
 const [selected,pick]=useState('gw')
 return <Panel title={'Forwarding path  /  '+s.path}><svg className="map" viewBox="0 0 800 555">
 {links.map(l=>{let [a,b]=l.split('-');if(!s.devices[b])return null
 let active=[a,b].includes(s.path),bad=!s.devices[a].up||!s.devices[b].up
 return <line key={l} x1={pos[a][0]} x2={pos[b][0]} y1={pos[a][1]} y2={pos[b][1]} stroke={bad?'#ff747d':'#3fdaba'} strokeWidth={active?5:2} strokeDasharray={!active&&/primary|backup/.test(l)?'6 6':''}/>})}
 {Object.entries(s.devices).map(([n,d])=><g key={n} transform={'translate('+pos[n]+')'} onClick={()=>pick(n)} tabIndex={0} onKeyDown={e=>e.key==='Enter'&&pick(n)}><rect x="-69" y="-21" width="138" height="42" rx="9" fill={n===selected?'#21496b':'#13253a'} stroke={n===selected?'#65c7ff':'#3d566e'}/><circle cx="-55" r="4" fill={d.up?'#43dfba':'#ff747d'}/><text x="6" y="5" textAnchor="middle">{names[n]||n}</text></g>)}</svg>
 <small>Thick · selected route　 Dashed · standby　 Red · degraded endpoint</small><details><summary>{selected} / device details</summary><Raw v={s.devices[selected]}/></details></Panel>
}
function Chart({rows,i,title,unit}){
 let a=rows.map(r=>r[i]),max=Math.max(.001,...a)
 return <section className="chart"><small>{title}</small><h2>{a.at(-1)??'—'} <small>{unit}</small></h2><svg viewBox="0 0 280 57" preserveAspectRatio="none"><path d={a.map((v,k)=>v==null?'':(k&&a[k-1]!=null?'L':'M')+k*280/Math.max(1,a.length-1)+' '+(54-v/max*50)).join(' ')} stroke="#4ddcc2" strokeWidth="2" fill="none"/></svg><small>Peak {a.some(v=>v!=null)?Math.max(...a):'—'} {unit} · {a.length} samples</small></section>
}
function Logs({s,filter}){
 return <Panel title="Execution history">{s.logs.filter(l=>!filter||filter.split(' ').includes(l.action)).map(l=><details key={l.id}><summary><small>{new Date(l.ts*1000).toLocaleTimeString()} · {l.actor}</small>　{l.action} <b className={l.status==='ok'?'ok':'warn'}>{l.status}</b></summary><Raw v={parse(l.detail)}/></details>)}</Panel>
}
function Comparison({s}){
 let {before:b,after:a}=s.comparisons
 return <Panel title="Congestion trials · latest per mode"><p>Blue • FIFO　 Green • QoS</p>
 {[['p95','EF RTT p95 · ms'],['voice.jitter_ms','Voice jitter · ms'],['voice.loss_pct','Voice loss · %'],['video.Mbps','Video · Mbps'],['video.jitter_ms','Video jitter · ms'],['video.loss_pct','Video loss · %'],['bulk.Mbps','TCP bulk · Mbps'],['voice.Mbps','Voice · Mbps']].map(([k,t])=>{
 let values=[b,a].map(obj=>k.split('.').reduce((x,y)=>x?.[y],obj))
 return <div key={k} className="bars">{t}{values.map((v,i)=><div key={i}><i style={{background:i?'#44d8b6':'#659eff',width:70*(v||0)/Math.max(.001,...values.map(x=>x||0))+'%'}}/>{v==null?'—':+v.toFixed(4)}</div>)}</div>})}
 <details><summary>Trial settings and class counters</summary><Raw v={s.comparisons}/></details></Panel>
}
const post=(url,p={})=>fetch('/api/'+url,{method:'POST',body:JSON.stringify(p),headers:{'Content-Type':'application/json','X-NetGuard':'1'}})
function App(){
 const [s,set]=useState(null),[role,auth]=useState(''),[page,go]=useState(0),[err,msg]=useState(''),[live,online]=useState(false)
 async function load(){try{let r=await fetch('/api/state');if(r.status===401){auth('');set(null);go(0);return}if(r.ok){let d=await r.json();auth(d.role);set(d);msg('')}}catch{msg('Console unavailable')}}
 useEffect(()=>{load()},[])
 useEffect(()=>{if(!role)return;let e=new EventSource('/api/events');e.onmessage=x=>{set(JSON.parse(x.data));online(true)};e.onerror=()=>{online(false);if(e.readyState===EventSource.CLOSED)load()};return ()=>e.close()},[role])
 const logo=<div className="brand"><span>⬡</span> NetGuard <small>ENTERPRISE</small></div>
 if(!role||!s)return <div className="login"><form onSubmit={async e=>{e.preventDefault();let r=await post('login',Object.fromEntries(new FormData(e.target)));if(r.ok)load();else msg('Check the role and password in .env')}}>{logo}<h2>Network operations</h2><p>Local lab · 25CS2208E</p><select name="role"><option value="admin">Administrator</option><option value="viewer">Viewer</option></select><input name="password" type="password" placeholder="Lab password" required/><button>Sign in →</button><p className="warn">{err}</p></form></div>
 async function act(a,p={}){msg('');let r=await post('action/'+a,p);if(r.status===401){await load();msg('Session expired. Please sign in again.')}else if(!r.ok)msg('Request rejected ('+r.status+'). Check the inputs, session or running job.');else load()}
 const btn=(a,name=labels[a],p={})=><button key={name} disabled={role!=='admin'||(a==='restore'&&!s.hasBackup)||(a==='stop'?s.job!=='traffic':!!s.job)} onClick={()=>act(a,p)}>{name}</button>
 const controls=str=><div className="controls">{str.split(' ').map(a=>btn(a))}</div>
 const cfg=(title,p)=>btn('configure',title,p)
 const raw=(...keys)=>keys.map(k=><details key={k}><summary>{k}</summary><Raw v={s[k]}/></details>)
 const logs=filter=><Logs s={s} filter={filter}/>
 const charts=<div className="grid">{[['Mean RTT','ms'],['RTT variation','ms'],['Probe loss','%'],['IT egress','Mbps'],['Utilization','%']].map(([t,u],i)=><Chart key={t} title={t} unit={u} rows={s.metrics} i={i+1}/>)}</div>
 let devices=Object.values(s.devices||{}),up=devices.filter(v=>v.up).length,c=s.config
 const limits={rate:{min:3,max:30,step:1},vlan:{min:10,max:30,step:20},cost:{min:2,max:45,step:1},snr:{min:-200,max:200},levels:{min:2},delay:{min:0},jitter:{min:0},bw:{min:0.000001}}
 const fields=(name,values)=> <form key={JSON.stringify(values)} onSubmit={e=>{e.preventDefault();act(name,Object.fromEntries([...new FormData(e.target)].map(([k,v])=>[k,Number(v)])))}}>{Object.entries(values).map(([k,v])=><label key={k}>{k}<input type="number" name={k} defaultValue={v} required step="any" disabled={role!=='admin'||!!s.job} {...limits[k]}/></label>)}<button disabled={role!=='admin'||!!s.job}>{name==='theory'?'Calculate':'Deploy'}</button></form>
 return <div className="shell"><aside>{logo}{pages.map((x,i)=><button key={x} className={i===page?'selected':''} onClick={()=>{go(i);window.scrollTo(0,0);msg('')}}><small>{String(i+1).padStart(2,'0')}</small> {x}</button>)}<button onClick={async()=>{await post('logout');auth('');set(null);go(0);msg('');online(false)}}>Sign out · {role}</button></aside>
 <main><header><div><small>CAMPUS LAB　 /　 25CS2208E</small><h1>{pages[page]}</h1></div><b className={live?'ok':'warn'}>● {live?'Live feed':'Connecting'}</b></header>
 {s.job&&<p className="notice" role="status">Running {s.job}…</p>}{!s.job&&s.logs[0]?.status==='error'&&<p className="notice" role="alert">{s.logs[0].action} failed. See System logs for details.</p>} {err&&<p className="warn">{err}</p>}
 {s.error?<><Raw v={s.error}/>{logs()}</>:<>
 {s.alerts.length>0&&<p className="notice">{s.alerts.join('　·　')}</p>}
 {page===0&&<><div className="grid">{[['Devices',devices.length],['Devices up',up],['Degraded',devices.length-up],['Probe availability',s.availability+'%'],['Alerts',s.alerts.length]].map(([x,y])=><section key={x}><small>{x}</small><h2>{y}</h2></section>)}</div>{charts}<div className="split"><MapView s={s}/><div><Panel title="Path health">{controls('baseline')}<p>Container · {s.container}</p><Raw v={s.probe}/>{raw('neighbors','lease','dns')}</Panel>{logs('health baseline')}</div></div></>}
 {page===1&&<><MapView s={s}/>{raw('routes','neighbors','switch','learning','spanning','arp','devices')}</>}
 {page===2&&<><Panel title="Primary transit router">{controls('fail recover disconnect connect')}<h2>Via {s.path}</h2><Raw v={s.routes}/></Panel><Panel title="Fault bank">{controls('wrong_vlan fix_vlan dns_down dns_up loss clear_loss diagnose')}</Panel>{logs('fail recover disconnect connect wrong_vlan fix_vlan dns_down dns_up loss clear_loss diagnose')}</>}
 {page===3&&<div className="split"><div><Panel title="IT egress · HTB"><p>Rate in Mbps (3–30) · priority {c.priority} · QoS {c.qos?'on':'off'}</p>{fields('configure',{rate:c.rate})}<div className="controls">{cfg('Enable QoS',{qos:true})}{cfg('Disable QoS',{qos:false})}{cfg('Voice first',{priority:'voice'})}{cfg('Video first',{priority:'video'})}</div>{controls('traffic stop multicast')}{raw('tc')}</Panel>{logs('traffic multicast configure')}</div><Comparison s={s}/></div>}
 {page===4&&<><Panel title="Configuration management"><p>Primary OSPF cost 2–45 · HR VLAN 10 or 30 (isolation fault)</p>{fields('configure',{cost:c.cost,vlan:c.vlan})}{controls('ansible backup restore')}{!s.hasBackup&&<p>Save a backup to enable restore.</p>}<Raw v={c}/></Panel>{logs('configure ansible backup restore')}</>}
 {page===5&&<><Panel title="Gateway ACL · strict adds HR → IT deny">{cfg('Standard policy',{policy:'standard'})} {cfg('Strict policy',{policy:'strict'})}{controls('security')}<Raw v={s.firewall}/>{raw('nat')}</Panel>{logs('security configure login')}</>}
 {page===6&&<><Panel title="Linux TCP / C applications">{controls('transfer sockets transport')}<p>1 MiB echoed under netem. The TCP model uses educational events.</p><Raw v={s.listeners}/></Panel>{logs('transfer sockets transport')}</>}
 {page===7&&<>{charts}<Panel title="Rolling mean RTT distribution"><p>BDP {s.bdp_bytes??'—'} bytes</p><Raw v={s.percentiles}/>{controls('capture')}<a href="/api/export/metrics">Metrics CSV</a>{s.captures.map(f=><a key={f} href={'/api/export/'+f}>{f}</a>)}</Panel><Panel title="Teaching models · Hz, dB, levels, dBm, dB, dB, ms, ms">{fields('theory',{bw:20000000,snr:20,levels:4,power:16,gain:4,loss:85,delay:40,jitter:7})}</Panel>{logs('capture theory')}</>}
 {page===8&&courses.map(([title,desc,tests],i)=><Panel key={title} title={'CO-'+(i+1)+'　'+title}><p>{desc}</p>{tests.split(' ').map(a=><p key={a}>{a} · {s.latest[a]||'Not run'}</p>)}</Panel>)}
 {page===9&&<><a href="/api/export/logs">Download audit CSV</a>{logs()}</>}
 </>}</main></div>
}
createRoot(document.getElementById('root')).render(<App/>)
