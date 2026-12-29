# En ligne de commande

**Français**, [English](command-line.md)

Pour un script ou un poste sans navigateur (PC fraîchement installé, serveur), TeamPaste accepte un jeton à la place de la vérification du navigateur et de la connexion. Il est facultatif : sans lui, rien ne change. Le générer une fois, par exemple avec `openssl rand -hex 16`, puis l'ajouter par `sudo systemctl edit teampaste` :

```ini
[Service]
Environment=TEAMPASTE_TOKEN=<jeton>
```

PowerShell :

```powershell
$h = @{ Authorization = "Bearer <jeton>" }
irm http://teampaste:789/raw -Headers $h                                   # dernière commande
irm http://teampaste:789/clip -Method Post -Headers $h -Body "Get-Disk" -ContentType "text/plain; charset=utf-8"
irm "http://teampaste:789/up?name=rapport.txt" -Method Post -Headers $h -InFile .\rapport.txt
irm http://teampaste:789/f/rapport.txt -Headers $h -OutFile rapport.txt
```

curl :

```bash
curl -H "Authorization: Bearer <jeton>" http://teampaste:789/raw
curl -H "Authorization: Bearer <jeton>" --data-binary @script.sh http://teampaste:789/clip
curl -H "Authorization: Bearer <jeton>" --data-binary @rapport.txt "http://teampaste:789/up?name=rapport.txt"
curl -H "Authorization: Bearer <jeton>" -O http://teampaste:789/f/rapport.txt
```

Le jeton donne le même accès que la page, depuis les réseaux autorisés seulement et dans tous les modes de connexion. Le garder hors des scripts partagés ; pour le changer, modifier la variable puis `sudo systemctl restart teampaste`. Sans HTTPS, il circule en clair.
