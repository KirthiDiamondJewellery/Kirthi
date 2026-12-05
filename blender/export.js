const { chromium } = require('playwright'); const fs = require('fs');
(async () => {
  const b = await chromium.launch({ args: ['--use-gl=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] });
  const p = await b.newPage(); await p.goto('file:///home/user/Kirthi/showroom-3d.html'); await p.waitForFunction('window.__ready===true', null, { timeout: 60000 });
  const n = await p.evaluate(() => { const L = window.__view.levels[1]; window.__M = []; L.group.traverse(o => { if (o.isMesh && o.visible) window.__M.push(o); }); return window.__M.length; });
  const meta = { meshes: [] };
  for (let i = 0; i < n; i++) {
    const m = await p.evaluate((i) => { const o = window.__M[i], g = o.geometry, mt = o.material, b64 = a => { if (!a) return null; const u = new Uint8Array(a.array.buffer, a.array.byteOffset, a.array.byteLength); let s = ''; for (let k = 0; k < u.length; k += 32768) s += String.fromCharCode.apply(null, u.subarray(k, k + 32768)); return btoa(s); };
      o.updateWorldMatrix(true, false);
      return { idx: g.index ? Array.from(g.index.array) : null, pos: b64(g.attributes.position), uv: b64(g.attributes.uv), col: b64(g.attributes.color), colSize: g.attributes.color ? g.attributes.color.itemSize : 0, n: g.attributes.position.count,
        type: mt.type, vcol: !!mt.vertexColors, metal: mt.metalness ?? 0, rough: mt.roughness ?? 1, transparent: !!mt.transparent, opacity: mt.opacity, color: mt.color ? mt.color.getHexString() : null, emissive: mt.emissive ? mt.emissive.getHexString() : null, emissiveI: mt.emissiveIntensity || 0,
        map: mt.map ? mt.map.image.toDataURL('image/png') : null, repeat: mt.map ? [mt.map.wrapS, mt.map.wrapT] : null, transmission: mt.transmission || 0 }; }, i);
    for (const k of ['pos', 'uv', 'col']) if (m[k]) { fs.writeFileSync(`bl/m${i}_${k}.bin`, Buffer.from(m[k], 'base64')); m[k] = `m${i}_${k}.bin`; }
    if (m.map) { fs.writeFileSync(`bl/m${i}.png`, Buffer.from(m.map.split(',')[1], 'base64')); m.map = `m${i}.png`; }
    meta.meshes.push(m);
  }
  Object.assign(meta, await p.evaluate(() => { const L = window.__view.levels[1]; return { lamps: L.lamps, bulbs: Array.from(L.bulbs || []), views: window.__view.VIEWS.filter(v => v[1] === L).map(v => [v[0], v[2], v[3]]) }; }));
  fs.writeFileSync('bl/meta.json', JSON.stringify(meta)); console.log(n, meta.meshes.map(m => [m.n, m.type[4], m.vcol, m.metal, m.transparent, m.opacity, m.color, !!m.map, m.transmission, !!m.idx].join(',')).join(' | '), meta.lamps.length, meta.bulbs.length / 3, JSON.stringify(meta.views));
  await b.close();
})();
