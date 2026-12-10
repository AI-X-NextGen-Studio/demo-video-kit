"""What the viewer sees on top of the app: a caption band, a cursor, a "Wait shortened" badge, outlines.

The overlay is injected into every page the browser opens (Playwright `add_init_script`), attached to
<html> rather than <body>, so the page's own zoom does not change its size. Sizes are in final-video
pixels (1080 x 1920). Change the colours in the `:root` block.
"""

OVERLAY_JS = r"""
(() => {
  const css = `
    :root{--demo-band:rgba(14,28,38,.95);--demo-ink:#fff;--demo-accent:#3fb6a8;--demo-soft:#a6e3da;
          --demo-mark:#f2a516}
    body{padding-bottom:190px !important}
    #__cap{position:fixed;left:0;right:0;bottom:0;z-index:2147483647;background:var(--demo-band);
      color:var(--demo-ink);font:600 42px/1.24 -apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
      padding:22px 46px 34px;border-top:5px solid var(--demo-accent)}
    #__cap_t{font:700 19px/1 -apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;letter-spacing:.06em;
      color:var(--demo-soft);margin-bottom:12px}
    #__cur{position:fixed;z-index:2147483646;width:44px;height:44px;margin:-22px 0 0 -22px;border-radius:50%;
      background:rgba(63,182,168,.30);border:3px solid var(--demo-accent);pointer-events:none;
      transition:left .38s ease,top .38s ease,transform .12s}
    #__cur.press{transform:scale(.6);background:rgba(63,182,168,.75)}
    #__badge{position:fixed;z-index:2147483647;right:28px;bottom:236px;background:var(--demo-band);
      color:var(--demo-soft);font:700 22px/1 -apple-system,"Segoe UI",Roboto,Helvetica,Arial,sans-serif;
      padding:12px 16px;border-radius:10px;opacity:0;transition:opacity .2s}
    #__badge.on{opacity:.95}
    .__hl{outline:4px solid var(--demo-mark) !important;outline-offset:4px;border-radius:8px}`;
  const mk = () => {
    if (document.getElementById('__cap')) return;
    const st = document.createElement('style'); st.textContent = css; document.documentElement.appendChild(st);
    const cap = document.createElement('div'); cap.id = '__cap';
    cap.innerHTML = '<div id="__cap_t"></div><div id="__cap_s"></div>';
    document.documentElement.appendChild(cap);
    const cur = document.createElement('div'); cur.id = '__cur'; document.documentElement.appendChild(cur);
    const badge = document.createElement('div'); badge.id = '__badge'; document.documentElement.appendChild(badge);
    try {   // a new page keeps the caption and the cursor where the last page left them
      const c = JSON.parse(sessionStorage.getItem('__cap') || '{}');
      document.getElementById('__cap_t').textContent = c.t || '';
      document.getElementById('__cap_s').textContent = c.s || '';
      const p = JSON.parse(sessionStorage.getItem('__pos') || '{"x":980,"y":1500}');
      cur.style.left = p.x + 'px'; cur.style.top = p.y + 'px';
    } catch (e) {}
  };
  window.__demo = {
    caption(t, s) { mk(); document.getElementById('__cap_t').textContent = t;
      document.getElementById('__cap_s').textContent = s; sessionStorage.setItem('__cap', JSON.stringify({t, s})); },
    cursor(x, y) { mk(); const c = document.getElementById('__cur'); c.style.left = x + 'px'; c.style.top = y + 'px';
      sessionStorage.setItem('__pos', JSON.stringify({x, y})); },
    press(on) { mk(); document.getElementById('__cur').classList.toggle('press', on); },
    badge(text, on) { mk(); const b = document.getElementById('__badge'); b.textContent = text;
      b.classList.toggle('on', on); },
  };
  if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', mk); else mk();
})();
"""

# Adds the page-level CSS (zoom and any extra rules) as soon as <head> exists, on every page.
STYLE_JS = """(() => { const add = () => { if (document.getElementById('__demo_css')) return;
  const st = document.createElement('style'); st.id = '__demo_css'; st.textContent = %s;
  document.head.appendChild(st); };
  if (document.head) add(); else document.addEventListener('DOMContentLoaded', add); })();"""


def media_rules(css_text: str, max_width: int) -> str:
    """The body of one `@media (max-width: Npx) { ... }` block, so a phone layout can be applied at any width.

    With the page zoomed, the browser still reports a 1080 px wide window, so an app's own phone layout
    does not switch on by itself. Pass the app's stylesheet and the breakpoints it uses, and add the
    result to `extra_css`.
    """
    i = css_text.index("@media (max-width: %dpx) {" % max_width)
    j = k = css_text.index("{", i) + 1
    depth = 1
    while depth:
        depth += {"{": 1, "}": -1}.get(css_text[k], 0)
        k += 1
    return css_text[j:k - 1]
