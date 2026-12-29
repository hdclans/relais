// Sign-in page. The password goes out with fetch: under the page's no-referrer policy a plain form
// would send "Origin: null", which the server refuses. The provider mode is a link and needs no script.
(() => {
  const root = document.getElementById("login");
  const error = document.getElementById("error");
  const form = root.querySelector("form");
  const field = form.elements.password;
  const button = form.querySelector("[type=submit]");
  const show = document.getElementById("show");

  // Back from the provider: its code leaves the address bar and the history.
  if (location.pathname !== "/") history.replaceState(null, "", "/");

  // Screen readers announce an alert that changes, not one the page came with.
  const refused = error.textContent;
  if (refused) {
    error.textContent = "";
    setTimeout(() => { error.textContent = refused; }, 100);
  }

  // The reason of the refusal, or "" once signed in.
  async function signIn() {
    try {
      const res = await fetch("/auth/password", { method: "POST", body: field.value });
      const text = (await res.text()).trim();
      return res.ok ? "" : text || root.dataset.unreachable;
    } catch {
      return root.dataset.unreachable;
    }
  }

  const reveal = on => {
    field.type = on ? "text" : "password";
    show.setAttribute("aria-pressed", String(on));
  };
  show.addEventListener("click", () => {
    reveal(field.type === "password");
    field.focus();
  });

  form.addEventListener("submit", async e => {
    e.preventDefault();
    if (button.disabled) return;
    button.disabled = true;
    reveal(false);
    error.textContent = "";
    const reason = await signIn();
    if (!reason) {
      location.replace("/");
      return;
    }
    error.textContent = reason;
    field.value = "";
    field.setAttribute("aria-invalid", "true");
    button.disabled = false;
    field.focus();
  });
  button.disabled = show.disabled = false;

  document.getElementById("language").addEventListener("click", window.teampasteSwitchLanguage);

  // The lights of the picture move where that is cheap (see login.svg).
  if (!window.teampasteSoftwareRendering()) document.getElementById("scene").src = "/static/login.svg#live";

  // A shooting star, 5 to 20 s apart, from a random place of the upper sky and at a random slope.
  const meteor = document.getElementById("meteor");
  const sky = meteor.parentElement;
  const between = (min, max) => min + Math.random() * (max - min);
  const calm = matchMedia("(prefers-reduced-motion: reduce)");
  function shoot() {
    if (!calm.matches && !document.hidden) {
      meteor.style.left = `${between(-5, 60)}%`;
      meteor.style.top = `${between(4, 24)}%`;
      const path = `rotate(${between(12, 28)}deg) translateX`;
      meteor.animate([
        { opacity: 0, transform: `${path}(0)` },
        { opacity: 0.8, offset: 0.25 },
        { opacity: 0, transform: `${path}(${sky.clientHeight * between(0.2, 0.4)}px)` },
      ], { duration: between(700, 1100), easing: "ease-out" });
    }
    setTimeout(shoot, between(5000, 20000));
  }
  setTimeout(shoot, between(1500, 6000));
})();
