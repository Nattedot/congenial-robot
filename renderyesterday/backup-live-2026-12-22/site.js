(function () {
  // ================= CLIPS =================
  // Pas hier titels/omschrijvingen aan. Bestanden staan in assets/video en assets/posters.
  var CLIPS = [
    { id: 6, nl: ['Elfstedentocht 1933', 'Polygoon-journaal: gezichten scherper, 25 naar 50 beelden/s'],
             en: ['Elfstedentocht 1933 (Dutch ice race)', 'Polygoon newsreel: sharper faces, 25 to 50 frames/s'] },
    { id: 7, nl: ['Amsterdam Centraal, 1949', 'Polygoon-journaal: 576p naar 1080p, 50 beelden/s'],
             en: ['Amsterdam Central Station, 1949', 'Polygoon newsreel: 576p to 1080p at 50 frames/s'] },
    { id: 8, nl: ['Amsterdammers verven hun straat, 1959', '288p naar 1080p, 50 beelden/s - Polygoon-Profilti / Beeld en Geluid, CC BY-SA'],
             en: ['Amsterdam residents paint their street, 1959', '288p to 1080p at 50 frames/s - Polygoon-Profilti / Sound and Vision, CC BY-SA'] },
    { id: 2, nl: ['Mardi Gras, New Orleans 1941', 'kleurenfilm: scherper detail, vloeiend 60 beelden/s'],
             en: ['Mardi Gras, New Orleans 1941', 'colour film: sharper detail, smooth 60 frames/s'] },
    { id: 1, nl: ['Spaceshuttle-lancering', '360p NASA-video naar 1440p en 60 beelden/s'],
             en: ['Space Shuttle launch', '360p NASA video to 1440p at 60 frames/s'] },
    { id: 4, nl: ['Achtbaan, Coney Island, jaren 40', 'zwart-witfilm: 24 naar 60 beelden/s'],
             en: ['Roller coaster, Coney Island, 1940s', 'black-and-white film: 24 to 60 frames/s'] },
    { id: 3, nl: ['Carnaval op straat, 1941', 'gezichten en kostuums scherper, vloeiend 60 beelden/s'],
             en: ['Carnival crowd, 1941', 'sharper faces and costumes, smooth 60 frames/s'] },
    { id: 5, nl: ['Raceauto in tv-reclame', 'oude reclamefilm: 24 naar 60 beelden/s'],
             en: ['Race car in a TV commercial', 'vintage commercial: 24 to 60 frames/s'] }
  ];
  // V = versienummer: verhoog bij nieuwe clips, dan laadt elke browser/telefoon de nieuwe bestanden i.p.v. de oude uit de cache
  var V = '?v=202611250930';
  // telefoons/tablets krijgen lichte 960x720-versies (~3 MB i.p.v. ~25 MB) die soepel synchroon lopen
  var MOBILE = window.matchMedia('(max-width: 900px)').matches || (navigator.connection && navigator.connection.saveData);
  function src(kind, id) {
    var suffix = id === 1 ? '' : '-' + id;
    return 'assets/video/' + (kind === 'before' ? 'origineel' : 'upscaled') + suffix + '-sync' + (MOBILE ? '-m' : '') + '.mp4' + V;
  }
  function poster(kind, id) { return 'assets/posters/' + (kind === 'before' ? 'voor' : 'na') + '-' + id + '.jpg' + V; }

  var lang = 'nl';
  var current = CLIPS[0];
  var stage = document.getElementById('stage');
  var vB = document.getElementById('vBefore');
  var vA = document.getElementById('vAfter');
  var pB = document.getElementById('posterBefore');
  var pA = document.getElementById('posterAfter');
  var caption = document.getElementById('caption');
  var clipsEl = document.getElementById('clips');
  var playBtn = document.getElementById('playBtn');
  var playIcon = document.getElementById('playIcon');
  var paused = false, inView = false, started = false;

  function renderCaption() {
    var t = current[lang];
    caption.innerHTML = '<b>' + t[0] + '</b> · ' + t[1];
  }

  function renderClips() {
    clipsEl.innerHTML = '';
    CLIPS.forEach(function (c) {
      var b = document.createElement('button');
      b.type = 'button'; b.className = 'clip';
      b.setAttribute('aria-pressed', c === current ? 'true' : 'false');
      b.innerHTML = '<img src="assets/posters/thumb-' + c.id + '.jpg' + V + '" alt="" loading="lazy"><span>' + c[lang][0] + '<small>' + c[lang][1] + '</small></span>';
      b.addEventListener('click', function () { load(c, true); if (MOBILE) stage.scrollIntoView({ behavior: 'smooth', block: 'center' }); });
      clipsEl.appendChild(b);
    });
  }

  function load(c, autoplay) {
    current = c;
    stage.classList.remove('playing');
    pB.src = poster('before', c.id); pA.src = poster('after', c.id);
    vB.src = src('before', c.id); vA.src = src('after', c.id);
    vB.load(); vA.load();
    renderCaption(); renderClips();
    if (autoplay) play();
    if (zoomed && !MOBILE) swapHires(true);
  }

  function bothReady() { return vB.readyState >= 3 && vA.readyState >= 3; }
  function play() {
    if (paused || !inView) return;
    var go = function () {
      vA.currentTime = vB.currentTime = 0;
      Promise.all([vB.play(), vA.play()]).then(function () { stage.classList.add('playing'); }).catch(function () {});
    };
    if (bothReady()) go();
    else {
      var onReady = function () { if (bothReady()) { vB.removeEventListener('canplay', onReady); vA.removeEventListener('canplay', onReady); go(); } };
      vB.addEventListener('canplay', onReady); vA.addEventListener('canplay', onReady);
    }
  }
  function pauseAll() { vB.pause(); vA.pause(); }

  // houd beide video's frame-gelijk
  function sync() {
    if (!vB.paused && !vA.paused && !vA.seeking) {
      var d = vA.currentTime - vB.currentTime;
      if (Math.abs(d) > 0.4) { vA.currentTime = vB.currentTime; vA.playbackRate = 1; }   // grote afwijking: eenmalig terugzetten
      else if (Math.abs(d) > 0.04) vA.playbackRate = d > 0 ? 0.95 : 1.05;               // klein verschil: zacht bijsturen, geen haperingen
      else vA.playbackRate = 1;
    }
    requestAnimationFrame(sync);
  }
  requestAnimationFrame(sync);
  vB.addEventListener('seeked', function () { if (Math.abs(vA.currentTime - vB.currentTime) > 0.06) vA.currentTime = vB.currentTime; });

  playBtn.addEventListener('click', function () {
    paused = !paused;
    playIcon.innerHTML = '<use href="#i-' + (paused ? 'play' : 'pause') + '"/>';
    playBtn.setAttribute('aria-label', paused ? 'Afspelen' : 'Pauze');
    if (paused) pauseAll(); else { vB.play(); vA.play(); }
  });

  // ================= SLIDER =================
  var dragging = false;
  function setPos(clientX) {
    var r = stage.getBoundingClientRect();
    var p = Math.max(0, Math.min(100, (clientX - r.left) / r.width * 100));
    stage.style.setProperty('--pos', p + '%');
  }
  function setOrigin(e) {
    var r = stage.getBoundingClientRect();
    var ox = (e.clientX - r.left) / r.width * 100, oy = (e.clientY - r.top) / r.height * 100;
    stage.style.setProperty('--ox', Math.max(10, Math.min(90, ox)) + '%');
    stage.style.setProperty('--oy', Math.max(10, Math.min(90, oy)) + '%');
  }
  stage.addEventListener('pointerdown', function (e) {
    stage.classList.add('touched');
    if (stage.classList.contains('split')) { if (zoomed) setOrigin(e); return; }
    dragging = true; stage.classList.add('dragging');
    stage.setPointerCapture(e.pointerId); setPos(e.clientX);
  });
  stage.addEventListener('pointermove', function (e) {
    if (dragging) setPos(e.clientX);
    else if (zoomed && e.pointerType === 'mouse') setOrigin(e);
  });
  function endDrag() { dragging = false; stage.classList.remove('dragging'); }
  stage.addEventListener('pointerup', endDrag);
  stage.addEventListener('pointercancel', endDrag);
  stage.addEventListener('keydown', function (e) {
    var cur = parseFloat(getComputedStyle(stage).getPropertyValue('--pos')) || 50;
    if (e.key === 'ArrowLeft') stage.style.setProperty('--pos', Math.max(0, cur - 5) + '%');
    if (e.key === 'ArrowRight') stage.style.setProperty('--pos', Math.min(100, cur + 5) + '%');
  });
  stage.tabIndex = 0;

  // intro-sweep zodat bezoekers direct zien dat het beeld verandert
  function introSweep() {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;
    var keys = [50, 82, 18, 50], i = 0, from = 50, t0 = null, dur = 900;
    function step(ts) {
      if (stage.classList.contains('touched')) return;
      if (!t0) t0 = ts;
      var k = Math.min(1, (ts - t0) / dur), e = k < .5 ? 2 * k * k : 1 - Math.pow(-2 * k + 2, 2) / 2;
      var to = keys[i + 1];
      stage.style.setProperty('--pos', (from + (to - from) * e) + '%');
      if (k < 1) requestAnimationFrame(step);
      else if (++i < keys.length - 1) { from = to; t0 = null; requestAnimationFrame(step); }
    }
    setTimeout(function () { requestAnimationFrame(step); }, 700);
  }

  // ================= MODES =================
  var zoomed = false;
  var modeSlider = document.getElementById('modeSlider'), modeSplit = document.getElementById('modeSplit'), zoomBtn = document.getElementById('zoomBtn');
  modeSlider.addEventListener('click', function () { stage.classList.remove('split'); modeSlider.setAttribute('aria-pressed', 'true'); modeSplit.setAttribute('aria-pressed', 'false'); });
  modeSplit.addEventListener('click', function () { stage.classList.add('split'); modeSplit.setAttribute('aria-pressed', 'true'); modeSlider.setAttribute('aria-pressed', 'false'); });
  zoomBtn.addEventListener('click', function () {
    zoomed = !zoomed;
    stage.classList.toggle('zoomed', zoomed);
    zoomBtn.setAttribute('aria-pressed', zoomed ? 'true' : 'false');
    if (zoomed) { stage.style.setProperty('--ox', '50%'); stage.style.setProperty('--oy', '45%'); }
    if (!MOBILE) swapHires(zoomed);
  });

  // Inzoomen op desktop: laad de echte 4K-versie (upscaled-N-4k.mp4) als die op de server staat
  function hiresSrc(id) { return 'assets/video/upscaled' + (id === 1 ? '' : '-' + id) + '-4k.mp4' + V; }
  function swapHires(on) {
    var target = on ? hiresSrc(current.id) : src('after', current.id);
    var apply = function () {
      if (vA.getAttribute('src') === target) return;
      vA.src = target; vA.load();
      vA.addEventListener('loadeddata', function () { vA.currentTime = vB.currentTime; if (!paused && inView) vA.play().catch(function () {}); }, { once: true });
    };
    if (!on) return apply();
    fetch(target, { method: 'HEAD' }).then(function (r) { if (r.ok && zoomed) apply(); }).catch(function () {});
  }

  // alleen afspelen als het in beeld is (bespaart data en CPU)
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(function (entries) {
      entries.forEach(function (en) {
        inView = en.isIntersecting;
        if (inView) {
          if (!started) { started = true; load(current, true); introSweep(); }
          else if (!paused) play();
        } else pauseAll();
      });
    }, { threshold: 0.25 }).observe(stage);
  } else { inView = true; load(current, true); }

  // ================= HERO VIDEO (alleen desktop, niet bij databesparing) =================
  var heroV = document.getElementById('heroVideo');
  var saveData = navigator.connection && navigator.connection.saveData;
  window.addEventListener('load', function () {
    if (!heroV || saveData || window.matchMedia('(max-width: 900px)').matches) return;
    heroV.src = heroV.dataset.src;
    heroV.addEventListener('canplay', function () { heroV.classList.add('ready'); heroV.play().catch(function () {}); }, { once: true });
  });

  // ================= TAAL =================
  var nodes = document.querySelectorAll('[data-en]');
  var phNodes = document.querySelectorAll('[data-ph-en]');
  nodes.forEach(function (el) { el.dataset.nl = el.innerHTML; });
  phNodes.forEach(function (el) { el.dataset.phNl = el.placeholder; });
  var titles = { nl: document.title, en: 'RenderYesterday — Old footage. New life.' };
  function applyLang(l) {
    lang = l;
    nodes.forEach(function (el) { el.innerHTML = l === 'en' ? el.dataset.en : el.dataset.nl; });
    phNodes.forEach(function (el) { el.placeholder = l === 'en' ? el.dataset.phEn : el.dataset.phNl; });
    document.documentElement.lang = l; document.title = titles[l];
    document.querySelectorAll('.lang button').forEach(function (b) { b.setAttribute('aria-pressed', b.dataset.lang === l ? 'true' : 'false'); });
    renderCaption(); renderClips();
  }
  document.querySelectorAll('.lang button').forEach(function (b) {
    b.addEventListener('click', function () { applyLang(b.dataset.lang); try { localStorage.setItem('ry_lang', b.dataset.lang); } catch (e) {} });
  });
  var start = 'nl';
  var m = /[?&]lang=(nl|en)\b/.exec(location.search);
  if (m) start = m[1]; else { try { var s = localStorage.getItem('ry_lang'); if (s === 'en') start = 'en'; } catch (e) {} }
  renderCaption(); renderClips();
  if (start === 'en') applyLang('en');

  // ================= HEADER / MENU / REVEAL =================
  var header = document.querySelector('.site-header');
  function onScroll() { header.classList.toggle('scrolled', window.scrollY > 10); }
  window.addEventListener('scroll', onScroll, { passive: true }); onScroll();
  var nav = document.getElementById('nav');
  var menuBtn = document.getElementById('menuBtn');
  menuBtn.addEventListener('click', function () { var o = nav.classList.toggle('open'); menuBtn.setAttribute('aria-expanded', o ? 'true' : 'false'); });
  nav.querySelectorAll('a').forEach(function (a) { a.addEventListener('click', function () { nav.classList.remove('open'); }); });
  document.getElementById('year').textContent = new Date().getFullYear();
  if ('IntersectionObserver' in window) {
    var io = new IntersectionObserver(function (entries) {
      entries.forEach(function (en) { if (en.isIntersecting) { en.target.classList.add('in'); io.unobserve(en.target); } });
    }, { threshold: 0.1, rootMargin: '0px 0px -40px 0px' });
    document.querySelectorAll('.reveal').forEach(function (el) { io.observe(el); });
  } else document.querySelectorAll('.reveal').forEach(function (el) { el.classList.add('in'); });

  // ================= REKENHULP (zelfde bedragen als op de site: € 1 / € 2 per minuut, minimum € 29) =================
  var PRICE_HD = 1, PRICE_4K = 2, MINIMUM = 29;
  var range = document.getElementById('minutes');
  function euro(n) { return '€ ' + Math.round(n).toLocaleString('nl-NL'); }
  function calc() {
    var n = +range.value;
    document.getElementById('minOut').textContent = n;
    range.style.setProperty('--p', ((n - range.min) / (range.max - range.min) * 100) + '%');
    document.getElementById('priceHd').textContent = euro(Math.max(MINIMUM, n * PRICE_HD));
    document.getElementById('price4k').textContent = euro(Math.max(MINIMUM, n * PRICE_4K));
  }
  range.addEventListener('input', calc); calc();

  // ================= FORMULIER (Formspree, met mailto als noodroute) =================
  var form = document.getElementById('contactForm'), fstat = document.getElementById('formStatus');
  form.addEventListener('submit', function (e) {
    e.preventDefault();
    var en = lang === 'en', btn = form.querySelector('button[type=submit]');
    if (!form.checkValidity()) { form.reportValidity(); return; }
    btn.disabled = true;
    fetch(form.action, { method: 'POST', body: new FormData(form), headers: { 'Accept': 'application/json' } })
      .then(function (r) {
        btn.disabled = false;
        if (!r.ok) throw new Error('send');
        form.reset();
        fstat.className = 'form-status ok';
        fstat.textContent = en ? 'Thank you! We usually reply within one business day.' : 'Bedankt! We reageren meestal binnen één werkdag.';
      })
      .catch(function () {
        btn.disabled = false;
        fstat.className = 'form-status err';
        fstat.textContent = en ? 'Sending failed. Please email contact@renderyesterday.com.' : 'Versturen lukte niet. Mail ons gerust op contact@renderyesterday.com.';
      });
  });
})();
