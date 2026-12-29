// Run from project root after installing playwright-core and starting Compose.
const {chromium}=require('playwright-core'), fs=require('fs'), assert=require('node:assert/strict')
const env=Object.fromEntries(fs.readFileSync('.env','utf8').trim().split(/\r?\n/).map(line=>line.split('=')))
const sleep=ms=>new Promise(r=>setTimeout(r,ms))
async function run(){
 const browser=await chromium.launch({channel:'msedge',headless:!process.env.VISIBLE})
 const page=await browser.newPage({viewport:process.env.KEEP?null:{width:1366,height:768},acceptDownloads:true})
 const errors=[],seen=new Set()
 page.setDefaultTimeout(9000)
 page.on('pageerror',e=>{errors.push(e.message);console.log('ERROR',e.message)})
 page.on('console',m=>{if(m.type()==='error'&&!m.text().includes('401'))console.log('console',m.text().slice(0,180))})
 const button=name=>page.getByRole('button',{name,exact:true})
 const click=async name=>{await button(name).click();seen.add(name)}
 const state=()=>page.evaluate(async()=>await (await fetch('/api/state')).json())
 const login=async role=>{
  await page.locator('select').selectOption(role)
  await page.locator('input[type=password]').fill(env[role==='admin'?'ADMIN_PASSWORD':'VIEW_PASSWORD'])
  await click('Sign in →')
  await page.locator('.chart').first().waitFor()
  await page.getByText('Live feed',{exact:false}).first().waitFor()
  console.log('login',role)
 }
 const nav=async i=>{
  const b=page.locator('aside button').nth(i)
  await b.click()
  console.log('PAGE',await page.locator('h1').innerText())
  for(const width of [390,1366]){
   await page.setViewportSize({width,height:width===390?844:768})
   const overflow=await page.evaluate(()=>document.documentElement.scrollWidth-innerWidth)
   if(overflow>2)errors.push('overflow '+i+' '+width+' '+overflow)
  }
 }
 const task=async (label,extras={},cancel=false)=>{
  for(const [k,v] of Object.entries(extras))await page.locator('input[name="'+k+'"]').fill(String(v))
  const resp=page.waitForResponse(r=>r.url().includes('/api/action/'))
  await click(label)
  const result=await resp
  assert.equal(result.status(),202,label+' HTTP '+result.status())
  const action=result.url().split('/').pop()
  console.log('started',action)
  if(cancel){await sleep(1200);await click('Stop load')}
  for(let j=0;j<160;j++){
   await sleep(400)
   const s=await state()
   if(s.job)continue
   const row=s.logs.find(l=>l.action===action)
   assert(row)
   console.log(row.status,label,action,row.detail.slice(0,125))
   if(row.status!=='ok')errors.push(label+' '+row.detail.slice(0,400))
   if(cancel)assert(JSON.parse(row.detail).cancelled)
   await page.locator('.notice').filter({hasText:'Running'}).waitFor({state:'hidden'})
   return
  }
  throw Error('Job timeout '+label)
 }
 const download=async label=>{
  const promise=page.waitForEvent('download')
  await page.getByRole('link',{name:label,exact:true}).click()
  const d=await promise
  const size=fs.statSync(await d.path()).size
  assert(size>24)
  console.log('download',label,size)
 }
 const shot=async name=>{if(process.env.SHOTS)await page.screenshot({path:process.env.SHOTS+'/'+name+'.png'})}
 try{
  await page.goto('http://127.0.0.1:8080/')
  await login('admin')
  await shot('dashboard')
  if(process.env.KEEP){const s=await state();console.log('Dashboard open',s.path,s.alerts,s.config,s.container);await page.waitForEvent('close',{timeout:0});return}
  await nav(0);await task('Check connectivity')
  assert.match((await state()).container,/health check passed|running/)
  for(const d of await page.locator('section details summary').all()){await d.click();await d.click()}
  await nav(1)
  const nodes=page.locator('.map g')
  for(let n=0;n<await nodes.count();n++){
   await nodes.nth(n).click()
   await page.locator('section summary').first().click()
   assert((await page.locator('section pre').first().innerText()).includes('up'))
   await page.locator('section summary').first().click()
  }
  console.log('nodes',await nodes.count())
  for(const d of await page.locator('main>details summary').all()){await d.click();await d.click()}
  await nav(4)
  await page.locator('[name=vlan]').fill('20')
  assert.equal(await page.locator('[name=vlan]').evaluate(i=>i.checkValidity()),false)
  await page.locator('[name=vlan]').fill('10')
  await task('Save backup')
  await nav(2)
  for(const l of ['Disable primary','Restore primary','Disconnect WAN','Reconnect WAN','Misassign HR','Restore HR','Disable server link','Restore server link','Inject loss','Clear loss','Misassign HR','Diagnose & repair'])await task(l)
  await nav(3)
  await page.locator('[name=rate]').fill('31')
  assert.equal(await page.locator('[name=rate]').evaluate(i=>i.checkValidity()),false)
  await task('Deploy',{rate:9})
  for(const l of ['Video first','Voice first','Disable QoS'])await task(l)
  await task('Start 12s load',{},true)
  await task('Start 12s load');await task('Enable QoS');await task('Start 12s load');await task('Test multicast')
  await shot('traffic')
  for(const d of await page.locator('main .split details summary').all()){await d.click();await d.click()}
  assert((await state()).comparisons.after.voice.Mbps>0)
  await nav(4);await task('Deploy',{vlan:30,cost:16});await task('Restore backup');await task('Run Ansible')
  await nav(5)
  for(const l of ['Strict policy','Test isolation','Standard policy','Test isolation'])await task(l)
  await nav(6)
  for(const l of ['TCP file round trip','Test UDP, HTTP, TLS & DNS','Run TCP model'])await task(l)
  await nav(7);await task('Capture at 3 points')
  for(const l of ['Metrics CSV','gw.pcap','it.pcap','remote.pcap'])await download(l)
  await task('Calculate',{snr:18})
  await nav(8);assert.equal(await page.locator('main section').count(),6)
  assert.equal(await page.getByText('Not run',{exact:false}).count(),0)
  await nav(9);await download('Download audit CSV')
  await page.locator('summary').first().click()
  await click('Sign out · admin')
  await login('viewer')
  for(let i=0;i<10;i++){await nav(i);assert.equal(await page.locator('main button:enabled').count(),0)}
  await click('Sign out · viewer')
  await page.locator('select').waitFor()
  const end=await page.evaluate(async()=>await (await fetch('/api/state')).status)
  assert.equal(end,401)
  console.log('unique buttons',seen.size,'errors',errors)
  assert.equal(errors.length,0)
 } catch(e){await shot('failure').catch(()=>{});throw e}
 finally{await browser.close()}
}
run().catch(e=>{console.error(e);process.exitCode=1})
