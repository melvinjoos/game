// Draws what ui_preview.py made: the screens as HTML, the hall with three.js. For pictures and measuring only.
const fs = require('fs'), path = require('path'), http = require('http')
const { execSync } = require('child_process')
const [, , dataFile, resultFile, out, tools, pictures] = process.argv
const { chromium } = require(path.join(execSync('npm root -g').toString().trim(), 'playwright'))

function page3d() {
  // runs in the browser
  window.draw = async (job, withScene) => {
    const T = window.THREE, [W, H] = job.size
    document.body.innerHTML = ''
    const css = c => c ? `${Math.round(c[0] * 255)},${Math.round(c[1] * 255)},${Math.round(c[2] * 255)}` : '0,0,0'
    const list = x => Array.isArray(x) ? x : []
    if (withScene) {
      const r = window.renderer || (window.renderer = new T.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true }))
      r.setSize(W, H); r.toneMapping = T.ACESFilmicToneMapping; r.toneMappingExposure = 1.15
      r.shadowMap.enabled = true; r.shadowMap.type = T.PCFSoftShadowMap
      const scene = new T.Scene(); scene.background = new T.Color(0x0a1420)
      scene.add(new T.HemisphereLight(0x9ab8d8, 0x1a2430, 0.9))
      const moon = new T.DirectionalLight(0x8dbceb, 0.8); moon.position.set(12, 20, -40); scene.add(moon)
      const matrix = a => new T.Matrix4().set(a[3], a[4], a[5], a[0], a[6], a[7], a[8], a[1], a[9], a[10], a[11], a[2], 0, 0, 0, 1)
      const wedge = new T.BufferGeometry()
      const v = [[-.5, -.5, -.5], [.5, -.5, -.5], [-.5, -.5, .5], [.5, -.5, .5], [-.5, .5, .5], [.5, .5, .5]]
      const f = [[0, 1, 3], [0, 3, 2], [2, 3, 5], [2, 5, 4], [0, 4, 5], [0, 5, 1], [0, 2, 4], [1, 5, 3]]
      wedge.setAttribute('position', new T.Float32BufferAttribute(f.flat().flatMap(i => v[i]), 3)); wedge.computeVertexNormals()
      const shapes = { Block: new T.BoxGeometry(1, 1, 1), Wedge: wedge, Ball: new T.SphereGeometry(.5, 24, 16), Cylinder: new T.CylinderGeometry(.5, .5, 1, 28).rotateZ(Math.PI / 2) }
      for (const p of list(job.scene.parts)) {
        const c = new T.Color(...p.color).convertSRGBToLinear()
        const neon = p.material === 'Neon', metal = p.material === 'Metal'
        const m = neon ? new T.MeshBasicMaterial({ color: c }) : new T.MeshStandardMaterial({ color: c, side: 2,
          metalness: metal ? .35 : 0, roughness: { Metal: .42, SmoothPlastic: .3, Marble: .35, Glass: .1, Wood: .7 }[p.material] || .9 })
        if (p.clear > 0) { m.transparent = true; m.opacity = 1 - p.clear }
        const o = new T.Mesh(shapes[p.shape], m)
        o.matrixAutoUpdate = false
        o.matrix = matrix(p.at).multiply(new T.Matrix4().makeScale(...p.size))
        o.castShadow = o.receiveShadow = !neon && !p.clear
        scene.add(o)
      }
      for (const l of list(job.scene.lights)) {
        const c = new T.Color(...l.color).convertSRGBToLinear(), a = l.at
        let o
        if (l.kind === 'SpotLight') {
          o = new T.SpotLight(c, l.brightness * 45, l.range, l.angle * Math.PI / 360, .5, 1.6)
          o.target.position.set(a[0] - a[5] * 5, a[1] - a[8] * 5, a[2] - a[11] * 5); scene.add(o.target)
          o.castShadow = true; o.shadow.mapSize.set(512, 512); o.shadow.bias = -.002; o.shadow.camera.near = 1
        } else o = new T.PointLight(c, l.brightness * 22, l.range, 1.6)
        o.position.set(a[0], a[1], a[2]); scene.add(o)
      }
      const k = job.scene.camera, cam = new T.PerspectiveCamera(k.fov, W / H, .1, 400)
      cam.position.set(...k.eye); cam.lookAt(k.eye[0] + k.look[0], k.eye[1] + k.look[1], k.eye[2] + k.look[2]); cam.updateMatrixWorld()
      r.render(scene, cam)
      r.domElement.style.cssText = 'position:absolute;left:0;top:0'
      document.body.appendChild(r.domElement)
      window.cam = cam
    }
    const u = d => !d ? 'auto' : d[0] ? `calc(${d[0] * 100}% + ${d[1]}px)` : `${d[1]}px`
    const make = (n, parent, inList) => {
      if (!/^(Frame|TextLabel|TextButton|TextBox)$/.test(n.ClassName)) return
      const e = document.createElement('div'), s = e.style, kids = list(n.children)
      const find = c => kids.find(k => k.ClassName === c)
      e.dataset.name = n.Name; e.dataset.class = n.ClassName; e.dataset.off = n.Active === false ? 1 : 0
      const auto = n.AutomaticSize || 'None', Z = n.Size, P = n.Position
      s.boxSizing = 'border-box'
      s.width = /X/.test(auto) && !/^None/.test(auto) ? 'max-content' : u([Z[0], Z[1]])
      s.height = auto === 'Y' || auto === 'XY' ? 'max-content' : u([Z[2], Z[3]])
      if (inList) { s.position = 'relative'; s.flex = 'none'; s.order = n.LayoutOrder }
      else { s.position = 'absolute'; s.left = u([P[0], P[1]]); s.top = u([P[2], P[3]]) }
      const turn = [`translate(${-n.AnchorPoint[0] * 100}%,${-n.AnchorPoint[1] * 100}%)`, `rotate(${n.Rotation}deg)`]
      s.transform = inList ? turn[1] : turn.join(' ')
      if (n.Visible === false) s.display = 'none'
      if (n.BackgroundTransparency < 1) s.background = `rgba(${css(n.BackgroundColor3)},${1 - n.BackgroundTransparency})`
      const corner = find('UICorner'), stroke = find('UIStroke'), pad = find('UIPadding'), flow = find('UIListLayout')
      if (corner) s.borderRadius = corner.CornerRadius[1] + 'px'
      if (stroke) s.boxShadow = `0 0 0 ${stroke.Thickness}px rgba(${css(stroke.Color)},${1 - stroke.Transparency})`
      if (pad) s.padding = `${pad.PaddingTop[1]}px ${pad.PaddingRight[1]}px ${pad.PaddingBottom[1]}px ${pad.PaddingLeft[1]}px`
      if (flow && n.Visible !== false) {
        const row = flow.FillDirection === 'Horizontal', at = { Left: 'flex-start', Top: 'flex-start', Center: 'center' }
        s.display = 'flex'; s.flexDirection = row ? 'row' : 'column'; s.gap = flow.Padding[1] + 'px'
        s.justifyContent = at[row ? flow.HorizontalAlignment : flow.VerticalAlignment]
        s.alignItems = at[row ? flow.VerticalAlignment : flow.HorizontalAlignment]
      }
      if (n.Text !== undefined) {
        const serif = n.FontFace && n.FontFace.family === 'Merriweather', weight = n.FontFace ? n.FontFace.weight : 'Bold'
        const empty = n.ClassName === 'TextBox' && n.Text === ''
        s.fontFamily = serif ? 'Merriweather' : 'Montserrat'; s.fontWeight = weight === 'Bold' ? 700 : 500
        // A Roblox text size is the height of a line; these are the line heights of the two fonts.
        s.fontSize = n.TextSize / (serif ? 1.257 : 1.219) + 'px'; s.lineHeight = n.TextSize + 'px'
        s.color = `rgba(${css(empty ? n.PlaceholderColor3 : n.TextColor3)},${1 - (n.TextTransparency || 0)})`
        if (n.Visible !== false) s.display = 'flex'
        s.alignItems = 'center'
        const side = n.TextXAlignment === 'Left' ? 'left' : n.TextXAlignment === 'Right' ? 'right' : 'center'
        s.justifyContent = { left: 'flex-start', right: 'flex-end', center: 'center' }[side]
        const t = document.createElement('span'); t.textContent = empty ? n.PlaceholderText : n.Text
        t.style.textAlign = side; t.style.whiteSpace = n.TextWrapped ? 'normal' : 'nowrap'
        if (n.TextTruncate === 'AtEnd') { t.style.overflow = 'hidden'; t.style.textOverflow = 'ellipsis' }
        e.dataset.text = n.Text; e.appendChild(t)
      }
      parent.appendChild(e)
      for (const c of kids) make(c, e, !!flow)
    }
    const [, , left, right, bar] = job.size
    const layer = (x, y, w, h) => { const d = document.createElement('div'); d.style.cssText = `position:absolute;left:${x}px;top:${y}px;width:${w}px;height:${h}px`; document.body.appendChild(d); return d }
    if (withScene) {
      for (const b of list(job.scene.boards)) {
        const p = new window.THREE.Vector3(...b.at).project(window.cam)
        if (p.z > 1) continue
        const w = b.gui.Size[1], h = b.gui.Size[3]
        const d = layer((p.x + 1) / 2 * W - w / 2, (1 - p.y) / 2 * H - h / 2, w, h)
        for (const c of list(b.gui.children)) make(c, d, false)
      }
      for (const x of [14, 66]) { const d = layer(x, 7, 44, 44); d.style.background = 'rgba(18,18,21,.75)'; d.style.borderRadius = '22px' } // buttons of Roblox itself
    }
    document.body.style.cssText = `margin:0;width:${W}px;height:${H}px;overflow:hidden;position:relative`
    const rects = []
    for (const g of list(job.guis)) {
      const root = g.ScreenInsets === 'TopbarSafeInsets' ? layer(left, 0, W - left - right, bar) : layer(0, bar, W, H - bar)
      root.dataset.gui = g.Name
      for (const c of list(g.children)) make(c, root, false)
      for (const e of root.querySelectorAll('[data-name]')) {
        const b = e.getBoundingClientRect()
        if (!b.width || !e.offsetParent && getComputedStyle(e).display === 'none') continue
        const span = e.querySelector(':scope > span')
        const inner = span ? span.getBoundingClientRect() : null
        rects.push({ gui: g.Name, name: e.dataset.name, class: e.dataset.class, off: e.dataset.off === '1', text: e.dataset.text, size: parseFloat(getComputedStyle(e).fontSize),
          x: b.left, y: b.top, w: b.width, h: b.height, tw: span ? Math.max(inner.width, span.scrollWidth) : 0, th: inner ? inner.height : 0 })
      }
    }
    if (job.chat) { // The chat window of Roblox: top left, open at the start. Its size is from memory, about 475 x 275.
      const w = Math.min(475, W * .45), h = Math.min(275, H * .5), d = layer(8, bar + 4, w, h)
      d.style.background = 'rgba(25,27,29,.7)'; d.style.borderRadius = '8px'; d.style.color = '#ccc'; d.style.font = '16px Montserrat'; d.style.padding = '10px'; d.style.boxSizing = 'border-box'
      d.textContent = 'Chat window of Roblox'
      rects.push({ gui: 'Roblox', name: 'Chat window', class: 'Frame', off: false, size: 0, x: 8, y: bar + 4, w, h, tw: 0, th: 0 })
    }
    await document.fonts.ready
    return rects
  }
}

(async () => {
  const jobs = JSON.parse(fs.readFileSync(dataFile))
  const nm = path.join(tools, 'node_modules')
  const face = (name, dir, w) => `@font-face{font-family:${name};font-weight:${w};src:url(data:font/woff2;base64,${fs.readFileSync(path.join(nm, '@fontsource', dir, 'files', `${dir}-latin-${w}-normal.woff2`)).toString('base64')})}`
  const fonts = face('Merriweather', 'merriweather', 700) + face('Montserrat', 'montserrat', 500) + face('Montserrat', 'montserrat', 700)
  const browser = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'] })
  const page = await browser.newPage()
  page.on('pageerror', e => console.error('page', e.message))
  await page.setContent(`<style>${fonts}</style><body><p style="font-family:Merriweather;font-weight:700">a</p><p style="font-family:Montserrat;font-weight:500">a</p><p style="font-family:Montserrat;font-weight:700">a</p></body>`)
  await page.evaluate(() => document.fonts.ready)
  if (pictures === '1') await page.addScriptTag({ path: path.join(nm, 'three/build/three.min.js') })
  await page.evaluate(`(${page3d.toString()})()`)
  const result = {}
  for (const job of jobs) {
    await page.setViewportSize({ width: job.size[0], height: job.size[1] })
    result[job.key] = await page.evaluate(([j, s]) => window.draw(j, s), [job, pictures === '1'])
    if (pictures === '1') await page.screenshot({ path: path.join(out, job.key.replace('@', '_') + '.png') })
  }
  fs.writeFileSync(resultFile, JSON.stringify(result))
  await browser.close()
})().catch(e => { console.error(e); process.exit(1) })
