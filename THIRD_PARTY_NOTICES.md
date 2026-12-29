# Third-party software

TeamPaste ships or bundles the following open-source components.

| Component | Version | License | Where |
|---|---|---|---|
| [three.js](https://github.com/mrdoob/three.js) — Ricardo Cabello (mrdoob) and three.js authors | r134 | MIT | `web/static/vendor/three.min.js` |
| [Vanta.js](https://github.com/tengbao/vanta) — Teng Bao | 0.5.24 | MIT | `web/static/vendor/vanta.rings.min.js` (RINGS effect, palette modified) |
| [liquid-glass-react](https://github.com/rdev/liquid-glass-react) — Max Rovensky | 1.1.1 | MIT | bundled in `web/static/app.js` |
| [React / React DOM / scheduler](https://github.com/facebook/react) — Meta Platforms, Inc. | 19.3.1 | MIT | bundled in `web/static/app.js` |
| [Inter](https://github.com/rsms/inter) — Rasmus Andersson and the Inter Project Authors | 4.x | SIL OFL 1.1 | `web/static/fonts/inter.woff2` |
| [JetBrains Mono](https://github.com/JetBrains/JetBrainsMono) — The JetBrains Mono Project Authors | 2.x | SIL OFL 1.1 | `web/static/fonts/jetbrains-mono.woff2` |
| [esbuild](https://github.com/evanw/esbuild) — Evan Wallace | 0.28.2 | MIT | build tool only |

The sign-in button shows the logo of the provider, unmodified, from `web/static/providers/`: Microsoft
([branding guidelines](https://learn.microsoft.com/en-us/entra/identity-platform/howto-add-branding-in-apps)) and Google
([branding guidelines](https://developers.google.com/identity/branding-guidelines)). They are trademarks of their
owners, used only to name the account to sign in with; the MIT license of TeamPaste does not cover them.

`teampaste.exe` also carries [Python](https://www.python.org) (PSF License) with the libraries it ships, such as OpenSSL, and the
loader of [PyInstaller](https://pyinstaller.org) (GPL 2.0 or later, with an exception that lets any program use it). Their full
texts are in `teampaste.exe.LICENSES.txt`, published next to it. The container image is built on the official Python image.

License texts: `web/static/licenses/` for three.js, Vanta.js, React and liquid-glass-react, `web/static/fonts/` for the fonts.
All of them travel with every form of TeamPaste.
