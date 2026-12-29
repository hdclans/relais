# Command line

**English**, [français](command-line.fr.md)

For a script or a workstation without a browser (a freshly installed PC, a server), TeamPaste accepts a token in place of the browser check and of the sign-in. It is optional: without it, nothing changes. Generate it once, for example with `openssl rand -hex 16`, then add it with `sudo systemctl edit teampaste`:

```ini
[Service]
Environment=TEAMPASTE_TOKEN=<token>
```

PowerShell:

```powershell
$h = @{ Authorization = "Bearer <token>" }
irm http://teampaste:789/raw -Headers $h                                   # latest command
irm http://teampaste:789/clip -Method Post -Headers $h -Body "Get-Disk" -ContentType "text/plain; charset=utf-8"
irm "http://teampaste:789/up?name=report.txt" -Method Post -Headers $h -InFile .\report.txt
irm http://teampaste:789/f/report.txt -Headers $h -OutFile report.txt
```

curl:

```bash
curl -H "Authorization: Bearer <token>" http://teampaste:789/raw
curl -H "Authorization: Bearer <token>" --data-binary @script.sh http://teampaste:789/clip
curl -H "Authorization: Bearer <token>" --data-binary @report.txt "http://teampaste:789/up?name=report.txt"
curl -H "Authorization: Bearer <token>" -O http://teampaste:789/f/report.txt
```

The token gives the same access as the page, from allowed networks only and in every sign-in mode. Keep it out of shared scripts; to change it, edit the variable, then `sudo systemctl restart teampaste`. Without HTTPS it travels in clear.
