#!/usr/bin/env node
'use strict'
const {firefox}=require('playwright-core')
const fs=require('node:fs'), os=require('node:os')
const run=require('node:util').promisify(require('node:child_process').execFile)
const {stdin:input,stdout:out,env}=process
const arg=process.argv.slice(2).join(' ')
if (['--help','-h'].includes(arg)) {
 console.log('web [URL atau pencarian]\nCtrl+L alamat · Ctrl+B/F mundur/maju · Ctrl+R muat ulang · Ctrl+N tab berikut · Ctrl+W tutup tab · Ctrl+Q keluar')
 process.exit()
}
const tmux=Boolean(env.TMUX_PANE && env.TMUX)
if(!input.isTTY || !out.isTTY || !(env.PINFETCH_GHOSTTY==='1'||env.TERM_PROGRAM==='ghostty'||/xterm-(ghostty|kitty)/.test(env.TERM))){
 console.error('Jalankan web di panel Ghostty Pinfetch atau langsung di Ghostty/Kitty.')
 process.exit(1)
}
const esc='\x1b', end=esc+'\\', id=30000000+Math.floor(Math.random()*9000000)
const wrap=s=>tmux?esc+'Ptmux;'+s.replaceAll(esc,esc+esc)+end:s
const clear=()=>out.write(wrap(esc+'_Ga=d,d=I,i='+id+',q=2;'+end))
const dir=fs.mkdtempSync('/dev/shm/jelajah-')
let browser,ctx,page,geo,submitted=Boolean(arg),ready=false,edit=!arg,query=arg,message='Memulai Firefox…',busy=false,closed=false,lastBar='',timer
const pages=[]
async function geometry(){
 if(!tmux)return [0,0,out.columns,out.rows,10,20,0,1]
 const keys='pane_left pane_top pane_width pane_height window_cell_width window_cell_height pane_in_mode window_active'
 return (await run('tmux',['display-message','-p','-t',env.TMUX_PANE,keys.split(' ').map(k=>'#{'+k+'}').join(' ')],{encoding:'utf8'})).stdout.trim().split(' ').map(Number)
}
function bar(){
 if(closed||!geo)return
 const w=geo[2],h=geo[3]
 const safe=s=>String(s).replace(/[^ -~]/g,'?').slice(0,w-1)
 const url=page?.url()||''
 const address=edit?('> '+query.slice(-Math.max(1,w-17))+'_'):(url==='about:blank'?'Ctrl+L untuk mencari':url)
 const label=' WEB '+(pages.indexOf(page)+1)+'/'+pages.length+'  '
 const hint=message||(edit?' Enter Cari di Bing atau buka URL   ^U Hapus   Esc Batal   ^Q Keluar':' ^L Cari / URL   ^B Mundur   ^F Maju   ^R Muat ulang   ^N Tab lain   ^W Tutup tab   ^Q Keluar')
 const str=esc+'[H'+esc+'[48;5;24;97m'+esc+'[2K'+safe(label+address)+esc+'[0m'+esc+'['+h+';1H'+esc+'[38;5;117m'+esc+'[2K'+safe(hint)+esc+'[0m'
 if(str!==lastBar){out.write(str);lastBar=str}
}
function refresh(){bar();if(ready&&page!==stream?.p)tick()}
function notice(s){message=s;bar();clearTimeout(timer);timer=setTimeout(()=>{message='';bar()},3500)}
async function quit(code=0){
 if(closed)return
 closed=true
 clear()
 out.write(esc+'[?1002l'+esc+'[?1006l'+esc+'[?2004l'+esc+'[?25h'+esc+'[?1049l')
 input.setRawMode(false);input.pause()
 decoder?.kill()
 fs.rmSync(dir,{recursive:true,force:true})
 setTimeout(()=>process.exit(code),2000).unref()
 await browser?.close().catch(()=>{})
 process.exit(code)
}
let decoder,stream,decoding,pending,lastImage
function initDecoder(){
 decoder=require('node:child_process').spawn('/usr/bin/python3',[__dirname+'/decode.py',dir],{stdio:['pipe','pipe','inherit']})
 decoder.stdin.on('error',()=>{})
 decoder.on('exit',()=>{if(!closed)quit(1)})
 require('node:readline').createInterface({input:decoder.stdout}).on('line',line=>{
  const current=decoding
  decoding=null
  if(!closed&&current===stream&&current?.p===page&&line!=='error'){
   const [idx,width,height]=line.split(' ')
   const [x,y,c,h]=current.g
   const data=Buffer.from(dir+'/'+idx+'.rgb').toString('base64')
   const command=esc+'_Ga=T,t=f,f=24,s='+width+',v='+height+',i='+id+',p=1,c='+c+',r='+(h-2)+',C=1,q=2;'+data+end
   out.write(wrap(esc+'7'+esc+'['+(y+2)+';'+(x+1)+'H'+command+esc+'8'))
  }
  pump()
 })
}
// Keep only the newest frame while the previous one is being decoded.
function pump(){
 if(closed||decoding||!pending||!stream)return
 decoding=stream
 const size=Buffer.alloc(4)
 size.writeUInt32BE(pending.length)
 decoder.stdin.write(size)
 decoder.stdin.write(pending)
 pending=null
}
async function tick(){
 if(closed||busy)return
 busy=true
 try{
  const g=await geometry()
  if(closed)return
  geo=g
  if(stream?.p===page&&String(stream.g)===String(g))return
  const prev=stream
  stream=pending=lastImage=null
  clear();lastBar='';bar()
  if(prev&&!prev.p.isClosed())await prev.p.screencast.stop().catch(()=>{})
  if(!page||g[6]||!g[7]||g[3]<4||g[2]<12)return
  const p=page
  const size={width:g[2]*(g[4]||10)&~1,height:(g[3]-2)*(g[5]||20)&~1}
  await p.setViewportSize(size)
  const current=stream={p,g}
  await p.screencast.start({size,quality:91,fps:60,onFrame:({data})=>{
   if(closed||current!==stream||p!==page||(lastImage&&data.equals(lastImage)))return
   pending=lastImage=data
   pump()
  }})
 }catch(e){stream=null;if(!closed)notice('Tampilan belum siap. Ctrl+R untuk mencoba lagi.')}
 finally{busy=false}
}
function target(s){
 s=s.trim()
 if(/^https?:\/\//i.test(s))return new URL(s).href
 if(/^(localhost|127\.0\.0\.1|\[::1\])([:/?#]|$)/i.test(s))return new URL('http://'+s).href
 if(/^[\w-]+(\.[\w-]+)+(:\d+)?([/?#]\S*)?$/.test(s))return new URL('https://'+s).href
 return 'https://www.bing.com/search?q='+encodeURIComponent(s)
}
function navigate(){
 if(!query.trim())return
 if(!ready){submitted=true;return}
 let dest
 try{dest=target(query)}catch{notice('Alamat tidak valid');return}
 const p=page
 edit=false;notice('Memuat…')
 p.goto(dest,{waitUntil:'commit',timeout:25000}).then(()=>{if(p===page){message='';refresh()}}).catch(()=>{if(p===page)notice('Gagal membuka halaman. Cek alamat atau koneksi.')})
}
function attach(p){
 pages.push(p);page=p
 p.on('close',()=>{
  pages.splice(pages.indexOf(p),1)
  if(page===p)page=pages.at(-1)
  if(!page)quit();else refresh()
 })
 p.on('load',refresh)
 p.on('framenavigated',refresh)
 p.on('download',d=>{d.cancel().catch(()=>{});notice('Unduhan dinonaktifkan di sesi ini.')})
 refresh()
}
const keys={'\r':'Enter','\n':'Enter','\t':'Tab','\x7f':'Backspace','\x1b':'Escape','\x1b[A':'ArrowUp','\x1b[B':'ArrowDown','\x1b[C':'ArrowRight','\x1b[D':'ArrowLeft','\x1b[5~':'PageUp','\x1b[6~':'PageDown','\x1b[H':'Home','\x1b[F':'End','\x1b[3~':'Delete','\x01':'Control+a','\x1a':'Control+z','\x1b[Z':'Shift+Tab'}
let lastMouse, wheelTail
async function action(k,paste=false,count=1){
 if(closed)return
 const p=page
 if(!paste&&k==='\x0c'){submitted=false;edit=true;query='';message='';bar();return}
 const m=!paste&&k.match(/^\x1b\[<(\d+);(\d+);(\d+)([mM])$/)
 if(m){
  const b=+m[1],col=+m[2],row=+m[3]
  if(row===1&&b===0&&m[4]==='M'){submitted=false;edit=true;query='';bar();return}
  if(!p||row<2||row>=geo[3])return
  edit=false
  const v=p.viewportSize()
  const x=(col-.5)*v.width/geo[2],y=(row-1.5)*v.height/(geo[3]-2)
  if(lastMouse?.p!==p||lastMouse.x!==x||lastMouse.y!==y){
   await p.mouse.move(x,y)
   lastMouse={p,x,y}
  }
  if(b===64||b===65)await p.mouse.wheel(0,count*(b===64?-180:180))
  else if(b===0)await p.mouse[m[4]==='M'?'down':'up']()
 }else if(edit){
  if(!paste&&k==='\r')navigate()
  else if(!paste&&k===esc)edit=false
  else if(!paste&&k==='\x7f')query=Array.from(query).slice(0,-1).join('')
  else if(!paste&&k==='\x15')query=''
  else if(paste||k[0]>=' ')query+=k.replace(/[\x00-\x1f\x7f]/g,'')
 }else if(p){
  if(paste)await p.keyboard.insertText(k)
  else if(k==='\x0e'){page=pages[(pages.indexOf(p)+1)%pages.length];await page.bringToFront();tick()}
  else if(k==='\x17')await p.close()
  else if(['\x02','\x06','\x12'].includes(k))p[{'\x02':'goBack','\x06':'goForward','\x12':'reload'}[k]]({waitUntil:'commit'}).catch(()=>notice('Navigasi gagal'))
  else if(keys[k])await p.keyboard.press(keys[k])
  else if(k[0]>=' ')k.length>1?await p.keyboard.insertText(k):await p.keyboard.type(k)
 }
 refresh()
}
let queue=Promise.resolve(),buffer='',escapeTimer
function parse(chunk){
 clearTimeout(escapeTimer)
 buffer+=chunk
 while(buffer){
  let k,paste=false
  if(buffer.startsWith(esc+'[200~')){
   const i=buffer.indexOf(esc+'[201~')
   if(i<0)return
   k=buffer.slice(6,i);buffer=buffer.slice(i+6);paste=true
  }else{
   if(buffer===esc&&chunk){escapeTimer=setTimeout(()=>parse(''),45);return}
   if(buffer.startsWith(esc+'[')&&!/^\x1b\[[0-?]*[ -/]*[@-~]/.test(buffer))return
   k=buffer.match(/^\x1b\[[0-?]*[ -/]*[@-~]|^[^\x00-\x1f\x7f]+|^[\s\S]/)[0]
   buffer=buffer.slice(k.length)
   if(k==='\x11'||k==='\x03'){quit();return}
  }
  // Firefox waits for a repaint per wheel event. Combine only adjacent
  // events at the same position, never across clicks or direction changes.
  const wheel=!paste&&/^\x1b\[<6[45];\d+;\d+M$/.test(k)
  if(wheel&&wheelTail?.key===k){
   wheelTail.count++
   continue
  }
  const item={key:k,count:1}
  wheelTail=wheel?item:null
  queue=queue.then(()=>{
   if(wheelTail===item)wheelTail=null
   return action(k,paste,item.count)
  }).catch(()=>notice('Aksi belum bisa dijalankan.'))
 }
}
async function start(){
 geo=await geometry()
 input.setRawMode(true);input.setEncoding('utf8');input.on('data',parse)
 out.write(esc+'[?1049h'+esc+'[?25l'+esc+'[?1002h'+esc+'[?1006h'+esc+'[?2004h')
 bar()
 for(const sig of ['SIGINT','SIGHUP','SIGTERM'])process.once(sig,()=>quit())
 browser=await firefox.launch({headless:true,firefoxUserPrefs:{
  'general.smoothScroll':true,
  'general.smoothScroll.mouseWheel.durationMinMS':65,
  'general.smoothScroll.mouseWheel.durationMaxMS':130
 }})
 browser.on('disconnected',()=>quit())
 ctx=await browser.newContext({acceptDownloads:false})
 ctx.on('page',attach)
 await ctx.newPage()
 message=''
 initDecoder()
 ready=true
 if(submitted)navigate()
 else if(edit)await page.setContent('<body style="background:#101820;color:#c2e6ed;font:22px sans-serif;display:grid;place-content:center;text-align:center"><div style="font-size:48px">Jelajah</div><p>Cari di Bing atau ketik alamat di atas, lalu tekan Enter.</p></body>')
 setInterval(tick,500);tick()
}
start().catch(e=>{process.stderr.write(e.message+'\n');quit(1)})
