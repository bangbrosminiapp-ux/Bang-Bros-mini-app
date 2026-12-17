/* Yangi yil mavzusi: dekabr 1 — yanvar 15 oralig‘ida o‘zi yoqiladi, keyin o‘zi o‘chadi.
   Sinash uchun havolaga ?ny=1 (majburan yoqish) yoki ?ny=0 (o‘chirish) qo‘shing. Ilova funksiyalariga tegmaydi. */
(function () {
  const q = new URLSearchParams(location.search).get('ny');
  const now = new Date(), m = now.getMonth(), d = now.getDate();
  const season = m === 11 || (m === 0 && d <= 15);
  if (q === '0' || (q !== '1' && !season)) return;
  const root = document.documentElement; root.classList.add('ny');
  const $ = id => document.getElementById(id);
  const reduce = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const targetYear = m === 11 ? now.getFullYear() + 1 : now.getFullYear();

  /* girlyanda + Santa qalpoqchasi */
  const bar = document.querySelector('.topbar'), logo = document.querySelector('.brand-logo');
  if (bar) {
    bar.insertAdjacentHTML('beforeend', '<div class="ny-garland" aria-hidden="true"><i></i><i></i></div>');
    const hat = document.createElement('div'); hat.className = 'ny-hat'; hat.setAttribute('aria-hidden', 'true'); bar.appendChild(hat);
    const place = () => {
      if (!logo) return; const b = bar.getBoundingClientRect(), l = logo.getBoundingClientRect();
      if (!l.width) return;
      hat.style.left = (l.right - b.left - 34) + 'px'; hat.style.top = (l.top - b.top - 22) + 'px';
    };
    logo?.addEventListener('load', place); addEventListener('resize', place); place(); setTimeout(place, 400);
  }

  /* qor yog‘ishi */
  if (!reduce) {
    const c = document.createElement('canvas'); c.id = 'ny-snow'; c.setAttribute('aria-hidden', 'true'); document.body.appendChild(c);
    const g = c.getContext('2d'); let W = 0, H = 0, flakes = [], raf = 0;
    const dpr = Math.min(devicePixelRatio || 1, 2);
    const make = (init) => ({ x: Math.random() * W, y: init ? Math.random() * H : -8, r: 0.8 + Math.random() * 2.6,
      v: 0.35 + Math.random() * 0.9, s: Math.random() * Math.PI * 2, a: 0.35 + Math.random() * 0.55 });
    const resize = () => {
      W = innerWidth; H = innerHeight; c.width = W * dpr; c.height = H * dpr; g.setTransform(dpr, 0, 0, dpr, 0, 0);
      const n = Math.max(26, Math.min(70, Math.round(W / 6))); flakes = Array.from({ length: n }, () => make(true));
    };
    const tick = () => {
      g.clearRect(0, 0, W, H);
      for (const f of flakes) {
        f.y += f.v * (0.6 + f.r / 3); f.s += 0.012; f.x += Math.sin(f.s) * 0.5;
        if (f.y > H + 6) Object.assign(f, make(false)); if (f.x > W + 6) f.x = -6; if (f.x < -6) f.x = W + 6;
        g.beginPath(); g.fillStyle = `rgba(255,255,255,${f.a})`; g.arc(f.x, f.y, f.r, 0, 6.2832); g.fill();
      }
      raf = requestAnimationFrame(tick);
    };
    addEventListener('resize', resize); resize(); tick();
    document.addEventListener('visibilitychange', () => { cancelAnimationFrame(raf); if (!document.hidden) tick(); });
  }

  /* hisoblagich (bosh sahifa tepasida) */
  const home = $('home-page');
  if (home) {
    const box = document.createElement('div'); box.className = 'ny-count'; home.prepend(box);
    const pad = n => String(n).padStart(2, '0');
    const draw = () => {
      const t = new Date(targetYear, 0, 1, 0, 0, 0) - new Date();
      if (t <= 0) { box.innerHTML = `<div class="ny-congrats">🎉 Yangi ${targetYear}-yil bilan!</div>`; return; }
      const s = Math.floor(t / 1000), D = Math.floor(s / 86400), h = Math.floor(s % 86400 / 3600), mi = Math.floor(s % 3600 / 60), se = s % 60;
      box.innerHTML = `<h3>🎄 Yangi <b>${targetYear}</b>-yilgacha qoldi</h3><div class="ny-tiles">`
        + `<div class="ny-tile"><b>${D}</b><span>kun</span></div><div class="ny-tile"><b>${pad(h)}</b><span>soat</span></div>`
        + `<div class="ny-tile"><b>${pad(mi)}</b><span>daqiqa</span></div><div class="ny-tile"><b>${pad(se)}</b><span>soniya</span></div></div>`;
    };
    draw(); setInterval(() => { if (!document.hidden) draw(); }, 1000);
  }

  /* kuniga bir marta tabrik oynasi */
  let seen = false; const key = 'ny_welcome_' + now.toISOString().slice(0, 10);
  try { seen = !!localStorage.getItem(key); localStorage.setItem(key, '1'); } catch (_) {}
  if (!seen || q === '1') {
    const w = document.createElement('div'); w.id = 'ny-welcome';
    const colors = ['#ff3b4e', '#ffc83d', '#35d07f', '#4aa8ff', '#fff'];
    const conf = reduce ? '' : Array.from({ length: 26 }, (_, i) => `<i class="ny-confetti" style="left:${Math.random() * 100}%;background:${colors[i % 5]};animation-duration:${2.6 + Math.random() * 2.4}s;animation-delay:${-Math.random() * 4}s"></i>`).join('');
    w.innerHTML = `<div class="ny-card">${conf}<div class="tree">🎄</div><h2>Yangi yil bilan!</h2>`
      + '<p>Barcha obunachilarimizga baxt, omad va quvonchga boy yangi yil tilaymiz!</p><button type="button">Rahmat!</button></div>';
    document.body.appendChild(w);
    const close = () => { w.classList.add('out'); setTimeout(() => w.remove(), 380); };
    w.addEventListener('click', e => { if (e.target === w || e.target.tagName === 'BUTTON') close(); });
    setTimeout(close, 9000);
  }
})();
