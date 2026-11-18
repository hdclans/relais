// Animated background (Vanta.js RINGS on three.js) and the global "effects" switch.
//
// Effects = animated rings + glass distortion. They start off on machines without
// hardware graphics (software WebGL renderer) or when the OS asks for reduced motion.
// The user's choice is remembered per browser and exposed to the UI as window.relaisEffects.
(function () {
  const STORAGE_KEY = "relais-effects";
  let effect = null;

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

  function apply(on) {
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
          backgroundColor: 0x202428,
          backgroundAlpha: 1,
        });
      } catch {
        effect = null;
      }
    }
    document.documentElement.classList.toggle("lite", !effect);
    return !!effect;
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
  apply(saved ? saved === "on" : !reducedMotion && !softwareRendering());

  window.relaisEffects = {
    isOn: () => !!effect,
    toggle() {
      const on = apply(!effect);
      try {
        localStorage.setItem(STORAGE_KEY, on ? "on" : "off");
      } catch {}
      return on;
    },
  };
})();
