(() => {
  const tg = window.Telegram?.WebApp;
  tg?.ready(); tg?.expand();
  try { tg?.setHeaderColor('#09080d'); tg?.setBackgroundColor('#09080d'); } catch (_) {}
  const initData = tg?.initData || '';
  const $ = (id) => document.getElementById(id);
  const state = { page: 'home', query: '', offset: 0, total: 0, loading: false, botUsername: '', me: null };
  const fmt = (n) => new Intl.NumberFormat('uz-UZ').format(Number(n || 0));
  const esc = (s) => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  function toast(message) { const el=$('toast'); el.textContent=message; el.classList.add('show'); clearTimeout(toast.timer); toast.timer=setTimeout(()=>el.classList.remove('show'),2600); }
  async function api(path) {
    const response = await fetch(path, {headers: {'Authorization': `tma ${initData}`}});
    const data = await response.json().catch(()=>({detail:'Server javobini o‘qib bo‘lmadi.'}));
    if (!response.ok) { const err = new Error(typeof data.detail === 'string' ? data.detail : data.detail?.message || 'Xatolik yuz berdi.'); err.data=data.detail; throw err; }
    return data;
  }
  function openBot(start='') {
    const username = state.botUsername || state.me?.bot_username;
    if (!username) return toast('Bot havolasi hozircha mavjud emas.');
    const url = `https://t.me/${username}${start ? `?start=${encodeURIComponent(start)}` : ''}`;
    if (tg?.openTelegramLink) tg.openTelegramLink(url); else window.location.href=url;
  }
  function showSubscription(err) {
    const detail=err.data || {}; const channels=detail.channels || [];
    $('video-list').innerHTML=`<div class="subscription-box"><h3>Avval kanalga a’zo bo‘ling</h3><p>${esc(detail.message || err.message)}</p>${channels.map(c=>c.url?`<a class="subscription-link" href="${esc(c.url)}" target="_blank" rel="noopener">${esc(c.title)} ↗</a>`:`<div class="subscription-link">${esc(c.title)}</div>`).join('')}<button class="primary-btn" id="check-subscription">A’zolikni tekshirish</button></div>`;
    $('check-subscription')?.addEventListener('click', async()=>{ try { await loadMe(); await loadVideos(true); } catch(e) { showError(e); } });
  }
  function showError(err) { if (err.data?.code==='SUBSCRIPTION_REQUIRED') return showSubscription(err); $('video-list').innerHTML=`<div class="empty">${esc(err.message || 'Xatolik yuz berdi.')}</div>`; }
  async function loadMe() {
    const me=await api('/api/me'); state.me=me; state.botUsername=me.bot_username || state.botUsername;
    $('profile-name').textContent=me.name || 'Foydalanuvchi'; $('profile-username').textContent=me.username ? '@'+me.username : 'Telegram foydalanuvchisi';
    $('avatar').textContent=(me.name || 'B').trim().charAt(0).toUpperCase();
    $('profile-balance').textContent=fmt(me.balance); $('profile-ref-balance').textContent=fmt(me.referral_balance);
    $('profile-vip').textContent=me.vip_active?'Faol':'Faol emas'; $('profile-vip').style.color=me.vip_active?'#a7e45b':'#b7afc1';
    $('profile-expiry').textContent=me.vip_active?`Tugash vaqti: ${me.vip_until}`:'VIP obuna mavjud emas';
    $('profile-referrals').textContent=fmt(me.referrals);
    return me;
  }
  function card(v) {
    const cover=v.has_cover?`<img loading="lazy" src="/api/videos/${v.id}/cover" alt="Video muqovasi" onerror="this.remove()">`:'';
    const date=v.created_at ? new Date(v.created_at.replace(' ','T')+'Z').toLocaleDateString('uz-UZ') : 'Yangi';
    return `<article class="video-card" data-video="${v.id}"><div class="cover-wrap"><div class="cover-placeholder"></div>${cover}<span class="vip-tag">${v.quality_count>0?'VIP VIDEO':'VIDEO'}</span><span class="play-chip"><svg viewBox="0 0 24 24"><path d="M7 4.5v15L19 12z"/></svg></span></div><div class="video-info"><h3 class="video-title">${esc(v.title)}</h3><div class="video-meta"><span class="meta-item">◉ ${fmt(v.views)} ko‘rish</span><span class="meta-dot"></span><span class="meta-item">♥ ${fmt(v.likes)}</span><span class="meta-dot"></span><span class="meta-item">${esc(date)}</span></div></div></article>`;
  }
  async function loadVideos(reset=false) {
    if(state.loading) return; state.loading=true;
    if(reset){state.offset=0;$('video-list').innerHTML='<div class="loading"><span class="spinner"></span>Yuklanmoqda...</div>';}
    try {
      const data=await api(`/api/videos?q=${encodeURIComponent(state.query)}&limit=20&offset=${state.offset}`);
      state.total=data.total; $('video-count').textContent=fmt(data.total)+' ta';
      if(reset) $('video-list').innerHTML='';
      if(!data.items.length && state.offset===0) $('video-list').innerHTML='<div class="empty">Hozircha videolar mavjud emas.</div>';
      else $('video-list').insertAdjacentHTML('beforeend',data.items.map(card).join(''));
      state.offset+=data.items.length; $('load-more').classList.toggle('hidden',state.offset>=state.total || !data.items.length);
    } catch(err) { showError(err); }
    finally {state.loading=false;}
  }
  function setPage(page) {
    state.page=page;
    document.querySelectorAll('.nav-item').forEach(b=>b.classList.toggle('active',b.dataset.page===page));
    $('home-hero').classList.toggle('hidden',page!=='home');
    $('search-panel').classList.toggle('hidden',page!=='search');
    $('section-title').parentElement.parentElement.classList.toggle('hidden',page==='vip'||page==='profile');
    $('video-list').classList.toggle('hidden',page==='vip'||page==='profile'); $('load-more').classList.toggle('hidden',page!=='home'&&page!=='search');
    $('vip-page').classList.toggle('hidden',page!=='vip'); $('profile-page').classList.toggle('hidden',page!=='profile');
    if(page==='search'){ $('search-input').focus(); $('section-title').textContent='Qidiruv natijalari'; }
    if(page==='home'){ $('section-title').textContent='Yangi qo‘shilganlar'; state.query=''; $('search-input').value=''; loadVideos(true); }
    if(page==='profile') loadMe().catch(showError);
  }
  document.querySelectorAll('.nav-item').forEach(b=>b.addEventListener('click',()=>setPage(b.dataset.page)));
  $('header-search').addEventListener('click',()=>setPage('search'));
  $('search-input').addEventListener('input',()=>{clearTimeout(window.searchTimer);window.searchTimer=setTimeout(()=>{state.query=$('search-input').value.trim();loadVideos(true);},280);});
  $('clear-search').addEventListener('click',()=>{$('search-input').value='';state.query='';loadVideos(true);});
  $('load-more').addEventListener('click',()=>loadVideos(false));
  $('video-list').addEventListener('click',(event)=>{const cardEl=event.target.closest('[data-video]');if(cardEl)openBot(`video_${cardEl.dataset.video}`);});
  $('open-vip-bot').addEventListener('click',()=>openBot()); $('open-cabinet-bot').addEventListener('click',()=>openBot());
  async function boot(){
    if(!initData){$('video-list').innerHTML='<div class="empty">Mini App Telegram ichidan ochilishi kerak.</div>';return;}
    try {await loadMe(); await loadVideos(true);} catch(err){showError(err);}
  }
  boot();
})();
JS
