// True on machines without hardware graphics (software WebGL renderer), where moving pictures cost too much.
// Shared by the app (background.js) and the sign-in page (login.js).
window.relaisSoftwareRendering = function () {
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
