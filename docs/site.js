// Dark mode, shared with jimclifford.ca: the same stored choice ("tube-mode") and the same "d" key.
// The stored choice is applied before the page paints by a one-line script in each page's head.
(function () {
  var root = document.documentElement, btn = document.getElementById('mode');
  function sync() {
    if (!btn) return;
    var d = root.classList.contains('dark');
    btn.textContent = d ? 'Light mode' : 'Dark mode';
    btn.setAttribute('aria-pressed', d ? 'true' : 'false');
  }
  function set(d) {
    root.classList.toggle('dark', d);
    try { localStorage.setItem('tube-mode', d ? 'dark' : 'light'); } catch (e) {}
    sync();
    document.dispatchEvent(new CustomEvent('modechange'));
  }
  sync();
  if (btn) btn.onclick = function () { set(!root.classList.contains('dark')); };
  addEventListener('keydown', function (e) {
    if (e.key === 'd' && !e.metaKey && !e.ctrlKey && !e.altKey && !/INPUT|TEXTAREA|SELECT/.test(e.target.tagName))
      set(!root.classList.contains('dark'));
  });
})();

/* Visitor counter: GoatCounter, no cookies. */
(function(){if(document.querySelector('script[data-goatcounter]'))return;const s=document.createElement('script');s.async=true;s.dataset.goatcounter='https://jimclifford.goatcounter.com/count';s.src='https://gc.zgo.at/count.js';document.head.append(s);})();
