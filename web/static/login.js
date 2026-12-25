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
})();
