const { chromium } = require('playwright'); const fs=require('fs');
(async () => {
  const b = await chromium.launch({args:['--use-gl=swiftshader','--enable-unsafe-swiftshader','--ignore-gpu-blocklist']});
  const p = await b.newPage({viewport:{width:800,height:900}});
  const errs=[]; p.on('pageerror', e => errs.push(String(e)));
  await p.goto('http://127.0.0.1:8765/index.html'); await p.waitForSelector('#carga', {state:'detached', timeout:180000}).catch(()=>{}); await p.waitForTimeout(1500);
  const pick = (id,on=true) => p.evaluate(([id,on])=>{const t=document.getElementById(id); if(!t) return; t.checked=on; t.dispatchEvent(new Event('change',{bubbles:true}));},[id,on]);
  await p.keyboard.press('h'); await p.evaluate(()=>{ est.seguir = false; });
  const fr = fs.readFileSync('/tmp/uv/frames.txt','utf8').trim().split('\n').map(l=>l.split(' '));
  const only = process.argv[2] ? process.argv[2].split(',') : null;
  const yaws = (process.argv[3]||'35,215').split(',').map(Number);
  for (const [clip, f] of fr) { if (only && !only.includes(clip)) continue;
    await pick('clip-'+clip); await p.waitForTimeout(150);
    const k = await p.evaluate(async (f) => { est.pausa = true; est.t = +f; est.dtA = 0; sucio = true; await new Promise(r => requestAnimationFrame(r)); await new Promise(r => requestAnimationFrame(r));
      return hpos('dsk_hip', [0, 0.62, 0.03]); }, f);
    let i = 0; for (const yaw of yaws) { await p.evaluate(([yaw, k])=>{cam.yaw=yaw; cam.c=k; cam.alto=1.75; cam.pitch=6; sucio=true;},[yaw, k]); await p.waitForTimeout(450);
      await p.screenshot({path:`/tmp/uv/a_${clip}_${i++}.jpg`, type:'jpeg', quality:80, clip:{x:100,y:50,width:600,height:800}}); } }
  console.log('errores', JSON.stringify(errs)); await b.close(); })();
