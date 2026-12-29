// What the app and the sign-in page share.

// True on machines without hardware graphics (software WebGL renderer), where moving pictures cost too much.
window.teampasteSoftwareRendering = function () {
  try {
    const gl = document.createElement("canvas").getContext("webgl");
    if (!gl) return true;
    const info = gl.getExtension("WEBGL_debug_renderer_info");
    const renderer = info ? gl.getParameter(info.UNMASKED_RENDERER_WEBGL) : "";
    return /swiftshader|llvmpipe|softpipe|basic render|microsoft basic|warp|software/i.test(renderer);
  } catch {
    return true;
  }
};

// Reload in the other language (<html data-other>, with TEAMPASTE_LANG=auto), remembered for a year.
window.teampasteSwitchLanguage = function () {
  const secure = location.protocol === "https:" ? "; Secure" : "";
  document.cookie = `teampaste_lang=${document.documentElement.dataset.other}; Path=/; Max-Age=31536000; SameSite=Lax${secure}`;
  location.reload();
};
