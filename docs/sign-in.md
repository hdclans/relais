# Sign-in

**English**, [français](sign-in.fr.md)

No account is needed by default: any browser on an allowed network gets in. `TEAMPASTE_AUTH` asks for more, on every workstation at once:

| `TEAMPASTE_AUTH` | Who gets in | Identity in the log |
|---|---|---|
| `none` (default) | any browser on an allowed network | address |
| `password` | whoever knows the shared password | address |
| `oidc` | company accounts: Microsoft Entra ID, Google, Keycloak or any OpenID Connect provider | address and account |

In every mode, whoever gets in shares the same space, the network and browser checks stay in front, and `TEAMPASTE_TOKEN` keeps working for scripts. A session ends after `TEAMPASTE_SESSION` hours or with the sign-out icon, top right of the page. Changing the password, the provider or who is allowed signs everyone out. A setting that is missing or contradicts another stops the start, with the reason in the log (`journalctl -u teampaste`).

Both modes need HTTPS: TeamPaste refuses to start without a certificate, since passwords and sessions could be read on the network. [Turn it on](../SECURITY.md#https) first.

## Settings

| Variable | Default | Purpose |
|---|---|---|
| `TEAMPASTE_AUTH` | `none` | Mode: `none`, `password` or `oidc` |
| `TEAMPASTE_SESSION` | `720`, or `12` with `oidc` | Hours before signing in again |
| `TEAMPASTE_PASSWORD` | | Shared password, at least 10 characters, for `password` |
| `TEAMPASTE_URL` | | Address typed in browsers, such as `https://teampaste.example.lan:789`; for `oidc` only, which requires it like the next three |
| `TEAMPASTE_OIDC_ISSUER` | | Issuer address of the provider |
| `TEAMPASTE_OIDC_CLIENT_ID` | | Identifier of TeamPaste at the provider |
| `TEAMPASTE_OIDC_CLIENT_SECRET` | | Its secret |
| `TEAMPASTE_OIDC_ALLOW` | | Allowed addresses (`ana@example.com`) and domains (`@example.com`) |
| `TEAMPASTE_OIDC_GROUPS` | | Allowed groups or roles |

`TEAMPASTE_PASSWORD_FILE` and `TEAMPASTE_OIDC_CLIENT_SECRET_FILE` name a file that holds the value instead. An empty sign-in variable counts as unset.

## Shared password

At least 10 characters.

**With the service**, write it in a file that only root can read:

```bash
sudo install -D -m 600 /dev/null /etc/teampaste/password
sudoedit /etc/teampaste/password
```

Then `sudo systemctl edit teampaste`, followed by `sudo systemctl restart teampaste`:

```ini
[Service]
LoadCredential=password:/etc/teampaste/password
Environment=TEAMPASTE_AUTH=password TEAMPASTE_PASSWORD_FILE=%d/password
```

`TEAMPASTE_PASSWORD` works too, but `systemctl show teampaste` reveals what `Environment=` holds to every local user of the server.

**With Docker**, create the same file and give it, the certificate and its key to the user of the container (`sudo chown 10001 /etc/teampaste/password /etc/teampaste/teampaste.crt /etc/teampaste/teampaste.key`), then create `compose.override.yaml` next to `compose.yaml`. `docker compose up -d` reads both:

```yaml
services:
  teampaste:
    environment:
      TEAMPASTE_AUTH: password
      TEAMPASTE_PASSWORD_FILE: /run/secrets/teampaste_password
      TEAMPASTE_TLS_CERT: /run/secrets/teampaste_crt
      TEAMPASTE_TLS_KEY: /run/secrets/teampaste_key
    secrets: [teampaste_password, teampaste_crt, teampaste_key]
secrets:
  teampaste_password:
    file: /etc/teampaste/password
  teampaste_crt:
    file: /etc/teampaste/teampaste.crt
  teampaste_key:
    file: /etc/teampaste/teampaste.key
```

Shorter but less protected for the password: `TEAMPASTE_AUTH=password` and `TEAMPASTE_PASSWORD='<password>'` in `.env`, single quotes included, since Compose replaces `$` outside them. `docker inspect` then shows the password.

## Microsoft Entra ID

Two conditions: a [certificate](../SECURITY.md#https) for the name typed in browsers, and a server and workstations that reach `login.microsoftonline.com`. In the [Microsoft Entra admin center](https://entra.microsoft.com):

1. **Entra ID > App registrations > New registration**: a name, the account type **Single tenant only**, then **Register**. The overview page shows the application (client) ID and the directory (tenant) ID.
2. **Authentication > Add Redirect URI > Web**: `https://teampaste.example.lan:789/auth/callback`. It is `TEAMPASTE_URL` followed by `/auth/callback`, port included.
3. **Certificates & secrets > Client secrets > New client secret**: copy the value at once, it is shown only once. A secret lasts 24 months at most: note its end date, nobody signs in after it until a new one is in place.
4. Decide [who gets in](#who-gets-in).

Write the secret in `/etc/teampaste/oidc-secret`, like the password above, then `sudo systemctl edit teampaste`, followed by `sudo systemctl restart teampaste`:

```ini
[Service]
LoadCredential=oidc-secret:/etc/teampaste/oidc-secret
Environment=TEAMPASTE_AUTH=oidc TEAMPASTE_URL=https://teampaste.example.lan:789
Environment=TEAMPASTE_OIDC_ISSUER=https://login.microsoftonline.com/<tenant id>/v2.0
Environment=TEAMPASTE_OIDC_CLIENT_ID=<client id>
Environment=TEAMPASTE_OIDC_CLIENT_SECRET_FILE=%d/oidc-secret
```

With Docker, the client secret, the certificate and its key go through `secrets:` like the password, with `TEAMPASTE_OIDC_CLIENT_SECRET_FILE`, `TEAMPASTE_TLS_CERT` and `TEAMPASTE_TLS_KEY` set to their `/run/secrets/` paths.

### Who gets in

Without any of these, every account of the tenant gets in, guests included:

- **Assignment**, with nothing to set in TeamPaste: **Enterprise apps** > the application > **Properties** > **Assignment required?** on **Yes**, then choose people in **Users and groups**. They can no longer consent for themselves: do it once for all of them with **Permissions > Grant admin consent**. Assigning a group takes an Entra ID P1 or P2 licence and leaves out its nested groups.
- **An application role**: **App registrations** > the application > **App roles > Create app role**, for **Users/Groups**, with a value such as `TeamPaste.User`. Give it to people in **Enterprise apps** > the application > **Users and groups**, then set `TEAMPASTE_OIDC_GROUPS=TeamPaste.User`.
- **Groups**: **Token configuration > Add groups claim**, then `TEAMPASTE_OIDC_GROUPS` with their object IDs, comma-separated. Prefer **Groups assigned to the application**: beyond 200 groups Entra ID lists none of them, and TeamPaste refuses the account.
- **Addresses**: `TEAMPASTE_OIDC_ALLOW=ana@example.com,@partner.example` compares the sign-in name (`preferred_username`). Microsoft advises against granting access on it, because it can change: keep it for a small team.

With both `TEAMPASTE_OIDC_GROUPS` and `TEAMPASTE_OIDC_ALLOW`, matching either one is enough.

## Google, Keycloak and others

The variables are the same. At the provider, create a web client with a secret and the redirect address `<TEAMPASTE_URL>/auth/callback`. `TEAMPASTE_OIDC_ISSUER` is the `issuer` value of its `/.well-known/openid-configuration` page, to the letter.

Without `TEAMPASTE_OIDC_ALLOW` or `TEAMPASTE_OIDC_GROUPS`, every account of the provider gets in, and a line of the log says so at start. Google is the exception: TeamPaste does not start without `TEAMPASTE_OIDC_ALLOW`.

- **Google**: issuer `https://accounts.google.com`, client created on the [Clients](https://console.developers.google.com/auth/clients) page. `TEAMPASTE_OIDC_ALLOW` is required, because Google signs in any Google account. It accepts Google Workspace accounts and `gmail.com` addresses, not a personal account opened with a company address. Google only accepts a redirect address under a public domain: `teampaste.example.com`, not `teampaste.example.lan`.
- **Keycloak**: issuer `https://<server>/realms/<realm>`, client with **Client authentication** on. `TEAMPASTE_OIDC_GROUPS` needs a mapper that adds a `groups` claim to the ID token.
- **Others** (Authentik, Okta...): `TEAMPASTE_OIDC_ALLOW` only trusts an address the provider marks as verified (`email_verified`); `TEAMPASTE_OIDC_GROUPS` reads the `groups` and `roles` claims.

A site without Internet needs a provider on its own network. If an internal authority signed the provider's certificate, add `Environment=SSL_CERT_FILE=/etc/teampaste/ca.crt`.
