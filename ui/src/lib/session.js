// Sign-in state, written by the server into <html data-auth data-user> (docs/specs/authentication.md).
import { logout } from "./api.js";
import { t } from "./i18n.js";

const { auth = "none", user } = document.documentElement.dataset;

// False in the open mode, where there is no session to end.
export const hasSession = auth !== "none";

// Names the account where there is one: a shared password has none.
export const logoutTitle = user ? t("logoutUser", { user }) : t("logoutTitle");

// Signed out, the page reloads on the sign-in page.
export async function signOut() {
  await logout();
  location.reload();
}
