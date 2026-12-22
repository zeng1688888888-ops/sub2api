import type { DrawRabbit } from './rabbitRenderer'
import { isDark } from '@/composables/appearance'
const get = (p: HTMLElement, s: string) => p.querySelector<HTMLElement>(s)!
const bound = (x: number, a = -1, b = 1) => Math.max(a, Math.min(b, x))
function reduced() {
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches
}
function effect(el: HTMLElement, frames: Keyframe[], ms: number, easing = 'cubic-bezier(.23,.7,.21,1)') {
  if (!el || reduced() || !el.animate) return
  return el.animate(frames, { duration: ms, easing })
}
function particles(host: HTMLElement, px: number, py: number, pixel = false) {
  if (reduced()) return
  const pal = pixel
    ? ['#fff8ae', '#87ffff', '#ff947d', '#ffcaef']
    : ['#d4ff21', '#ad80ff', '#ffdd00', '#fff']
  for (let i = 0; i < 16; i++) {
    const f = document.createElement('i'),
      theta = ((i + 0.14) * Math.PI) / 8,
      l = (pixel ? 75 : 145) * (i % 2 ? 0.68 : 1)
    f.className = 'sparkBit' + (pixel ? ' boxBit' : '')
    f.style.cssText = `top:${py}%;left:${px}%;background:${pal[i % 4]}`
    host.appendChild(f)
    const anim = effect(
      f,
      [
        { translate: '0px 0px', scale: 0.6, opacity: 0 },
        { scale: 1.25, opacity: 1, offset: 0.18 },
        { opacity: 1, offset: 0.57 },
        {
          translate: `${Math.cos(theta) * l}px ${Math.sin(theta) * l - 28}px`,
          rotate: pixel ? '0deg' : '105deg',
          opacity: 0,
          scale: 0.4,
        },
      ],
      540 + (i % 5) * 75,
      'cubic-bezier(.14,.58,.19,1)',
    )
    if (!anim) {
      f.remove()
      continue
    }
    anim.onfinish = () => f.remove()
  }
}
export function rabbitMotion(site: HTMLElement, signal: AbortSignal) {
  const holder = get(site, '.poster'),
    hit = get(holder, '.bunny'),
    canvas = hit.querySelector('canvas')!,
    still = get(hit, 'img')
  let draw: DrawRabbit | null = null
  if (window.WebGL2RenderingContext && !reduced()) {
    import('./rabbitRenderer')
      .then(async ({ createRenderer }) => {
        if (signal.aborted) return
        const renderer = await createRenderer(canvas, signal)
        if (signal.aborted || !renderer) return
        renderer(0, 0, 0, 0, 0, 0, 0)
        draw = renderer
        hit.classList.add('rendered')
      })
      .catch(() => hit.classList.remove('rendered'))
  }
  canvas.addEventListener(
    'webglcontextlost',
    () => {
      draw = null
      hit.classList.remove('rendered')
    },
    { signal },
  )
  const observer = new ResizeObserver((entries) => {
    holder.style.transform = 'scale(' + entries[0].contentRect.width / 735 + ')'
  })
  observer.observe(holder.parentElement!)
  signal.addEventListener(
    'abort',
    () => {
      cancelAnimationFrame(frame)
      clearTimeout(timer)
      observer.disconnect()
    },
    { once: true },
  )
  let x = 0,
    y = 0,
    u = 0,
    v = 0,
    dx = 0,
    dy = 0,
    rot = 0,
    tilt = 0,
    frame = 0,
    start = -2000,
    press: { x: number; y: number } | null = null,
    dragged = false,
    last = 0,
    impulse = 0,
    timer = 0,
    turn = 0
  function tick(now: number) {
    frame = 0
    if (!site.getClientRects().length || document.hidden) {
      x = y = u = v = rot = tilt = dx = dy = 0
      start = -2000
      if (draw) draw(0, 0, 0, 0, 0, 0, 0)
      return
    }
    const dt = bound(now - last, 6, 70)
    last = now
    const k = 1 - Math.pow(press ? 0.67 : 0.79, dt / 16.7)
    x += (u - x) * k
    y += (v - y) * k
    rot += (dx - rot) * k
    tilt += (dy - tilt) * k
    const a = bound((now - start) / 1120, 0, 1),
      t = a * Math.PI,
      hop = Math.max(0, Math.sin(t)) ** 1.5,
      wind = Math.sin(5 * t) * hop,
      spring = Math.sin(6 * t) * Math.sin(t) + impulse
    impulse *= 0.83
    if (draw) draw(x, y, rot, tilt, hop, wind, spring)
    else
      still.style.transform = `perspective(780px) rotateY(${rot * 51 + x * 13}deg) rotateX(${-tilt * 53 - y * 9}deg) rotate(${x * 3 + wind * 7}deg) translateY(${-hop * 26}px)`
    holder.style.setProperty('--lean', String(x))
    holder.style.setProperty('--look', String(y))
    if (
      a < 1 ||
      Math.max(
        Math.abs(u - x),
        Math.abs(v - y),
        Math.abs(rot - dx),
        Math.abs(dy - tilt),
        Math.abs(impulse),
      ) > 0.002
    )
      wake()
  }
  function wake() {
    if (!frame) frame = requestAnimationFrame(tick)
  }
  listen(signal, site, 'pointermove', (e) => {
    if (reduced()) return
    const r = hit.getBoundingClientRect()
    if (press !== null) {
      const h = e.clientX - press.x,
        j = e.clientY - press.y
      if (Math.abs(h) + Math.abs(j) > 4) dragged = true
      dx = bound((h / r.width) * 2.1, -0.92, 0.92)
      dy = bound((j / r.height) * 0.93, -0.32, 0.32)
      u = v = 0
    } else if (e.pointerType !== 'touch') {
      u = bound(((e.clientX - r.left - r.width * 0.43) / r.width) * 1.48)
      v = bound(((e.clientY - r.top - r.height * 0.37) / r.height) * 1.63)
    }
    wake()
  })
  listen(signal, site, 'pointerleave', () => {
    if (!press) {
      u = v = 0
      wake()
    }
  })
  listen(signal, hit, 'pointerdown', (e) => {
    if (e.button !== 0) return
    press = { x: e.clientX, y: e.clientY }
    dragged = false
    hit.setPointerCapture(e.pointerId)
    hit.classList.add('held')
  })
  function release() {
    if (!press) return
    press = null
    impulse = rot * 0.38
    dx = dy = 0
    hit.classList.remove('held')
    wake()
  }
  listen(signal, hit, 'pointerup', release)
  listen(signal, hit, 'lostpointercapture', release)
  listen(signal, hit, 'pointercancel', release)
  listen(signal, hit, 'click', (e) => {
    if (dragged && e.detail) {
      dragged = false
      return
    }
    if (!reduced()) {
      start = performance.now()
      wake()
    }
    const pop = get(holder, '.kapow')
    pop.textContent = ['ZAP!', 'HEY!', 'BOLT!'][turn++ % 3]
    pop.hidden = false
    clearTimeout(timer)
    timer = window.setTimeout(() => {
      pop.hidden = true
    }, 1390)
    effect(
      pop,
      [
        { scale: 0.45, opacity: 0 },
        { scale: 1.19, opacity: 1, offset: 0.22 },
        { scale: 1, offset: 0.4 },
        { opacity: 1, offset: 0.88 },
        { opacity: 0, scale: 1.16 },
      ],
      1375,
    )
    particles(holder, 23, 40)
    effect(
      get(holder, '.smiley'),
      [{ rotate: '0deg' }, { rotate: '-25deg', offset: 0.22 }, { rotate: '360deg' }],
      950,
    )
    effect(
      get(holder, '.quake'),
      [{ backgroundPosition: '0px 0px' }, { backgroundPosition: '96px 0px' }],
      890,
    )
    effect(get(holder, '.toyfuzz'), [{ scale: 1 }, { scale: 0.78, opacity: 0.3 }, { scale: 1 }], 1040)
  })
}

export function robotMotion(
  bot: HTMLElement,
  signal: AbortSignal,
  t: (key: string) => string,
  banner = false,
) {
  const site = bot.parentElement ?? bot
  const art = site.querySelector<HTMLElement>('.horizon')
  const sprite = get(bot, '.sprite')
  const bubble = get(bot, '.bubble')
  let count = 0,
    timer = 0
  signal.addEventListener('abort', () => clearTimeout(timer), { once: true })
  function move(x: number, y: number) {
    art?.style.setProperty('--mx', String(x))
    art?.style.setProperty('--my', String(y))
    bot.style.setProperty('--ex', String(x))
    bot.style.setProperty('--ey', String(y))
  }
  listen(signal, site, 'pointermove', (e) => {
    if (reduced() || e.pointerType === 'touch') return
    const b = bot.getBoundingClientRect()
    move(
      bound((e.clientX - b.left - b.width * 0.34) / (b.width * 1.63)),
      bound((e.clientY - b.top - b.height * 0.34) / (b.height * 1.27)),
    )
  })
  listen(signal, site, 'pointerleave', () => move(0, 0))
  listen(signal, bot, 'click', () => {
    const night = isDark.value
    bubble.textContent = (
      night
        ? [t('velora.night'), '★ +1', t('velora.stars')]
        : [t('velora.hello'), '♥ +1', t('velora.go')]
    )[count++ % 3]
    clearTimeout(timer)
    bot.classList.add('happy')
    timer = window.setTimeout(() => bot.classList.remove('happy'), 1820)
    particles(bot, 36, 19, true)
    effect(
      sprite,
      [
        { translate: '0 0', rotate: '0deg' },
        { translate: '0 5%', rotate: '-2deg', offset: 0.1 },
        { translate: banner ? '0 -11%' : '0 -19%', rotate: '-9deg', offset: 0.36 },
        { translate: banner ? '0 -8%' : '0 -15%', rotate: '5deg', offset: 0.57 },
        { translate: '0 1%', rotate: '-2deg', offset: 0.81 },
        { translate: '0 0', rotate: '0deg' },
      ],
      900,
      'ease-in-out',
    )
    effect(bubble, [{ scale: 0.4, opacity: 0.2 }, { scale: 1.08, opacity: 1 }, { scale: 1 }], 300)
  })
}

function listen<K extends keyof HTMLElementEventMap>(
  signal: AbortSignal,
  target: HTMLElement,
  type: K,
  handler: (e: HTMLElementEventMap[K]) => void,
) {
  target.addEventListener(type, handler, { signal })
}
