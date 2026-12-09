// Animated background (Vanta.js RINGS on three.js) and the global "effects" switch.
//
// Effects = animated rings + glass distortion. They start off on machines without
// hardware graphics (software WebGL renderer) or when the OS asks for reduced motion.
// The user's choice is remembered per browser and exposed to the UI as window.relaisEffects.
// three.js and Vanta (about 680 KB) are only downloaded once effects are on.
(function () {
  const STORAGE_KEY = "relais-effects";
  const LIBRARIES = ["/static/vendor/three.min.js", "/static/vendor/vanta.rings.min.js"];
  let effect = null;
  let wanted = false;
  let loading = null;

  function loadScript(src) {
    return new Promise((resolve, reject) => {
      const script = document.createElement("script");
      script.src = src;
      script.onload = resolve;
      script.onerror = reject;
      document.head.appendChild(script);
    });
  }

  // In order: Vanta needs three.js. A failed download leaves the page without effects.
  function loadLibraries() {
    if (!loading) loading = LIBRARIES.reduce((chain, src) => chain.then(() => loadScript(src)), Promise.resolve());
    return loading;
  }

  function softwareRendering() {
    try {
      const gl = document.createElement("canvas").getContext("webgl");
      if (!gl) return true;
      const info = gl.getExtension("WEBGL_debug_renderer_info");
      const renderer = info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : "";
      return /swiftshader|llvmpipe|softpipe|basic render|microsoft basic|warp|software/i.test(renderer);
    } catch {
      return true;
    }
  }

  // The rings are drawn on the page's own background, light or dark (--bg-grouped in style.css).
  function pageColor() {
    const value = getComputedStyle(document.documentElement).getPropertyValue("--bg-grouped").trim();
    return /^#[0-9a-f]{6}$/i.test(value) ? parseInt(value.slice(1), 16) : 0x000000;
  }

  function render(on) {
    if (effect) {
      effect.destroy();
      effect = null;
    }
    if (on && window.VANTA) {
      try {
        // Cap the render resolution at 1.5x to stay light on high-DPI screens.
        const scale = Math.max(1, window.devicePixelRatio / 1.5);
        effect = VANTA.RINGS({
          el: "#bg",
          mouseControls: true,
          touchControls: true,
          gyroControls: false,
          minHeight: 200,
          minWidth: 200,
          scale,
          scaleMobile: scale,
          backgroundColor: pageColor(),
          backgroundAlpha: 1,
        });
      } catch {
        effect = null;
      }
    }
    document.documentElement.classList.toggle("lite", !effect);
  }

  // Effects show once the libraries are in; the page stays in its light look until then.
  function apply(on) {
    wanted = on;
    if (!on) return render(false);
    loadLibraries().then(() => { if (wanted) render(true); }, () => render(false));
  }

  function readPreference() {
    try {
      return localStorage.getItem(STORAGE_KEY);
    } catch {
      return null;
    }
  }

  const saved = readPreference();
  const reducedMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
  document.documentElement.classList.add("lite");
  apply(saved ? saved === "on" : !reducedMotion && !softwareRendering());

  // Follow a light / dark switch of the system while the page is open.
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => { if (effect) render(true); });

  window.relaisEffects = {
    isOn: () => wanted,
    toggle() {
      apply(!wanted);
      try {
        localStorage.setItem(STORAGE_KEY, wanted ? "on" : "off");
      } catch {}
      return wanted;
    },
  };
})();
