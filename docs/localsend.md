# TeamPaste or LocalSend?

**English**, [français](localsend.fr.md)

[LocalSend](https://github.com/localsend/localsend) is an excellent, more widely used tool for a different need.

| | TeamPaste | LocalSend |
|---|---|---|
| Made for | A space the whole team reads | A transfer from one device to another |
| On each device | A browser | The LocalSend app, or its web page for occasional use |
| Server | One, on Linux or Docker | None |
| Firewall | One port, on the server | Port 53317 open to incoming connections on the devices |
| Content | Stays available to everyone, 7 days by default | Goes to the device that receives it |
| Encryption | Once a [certificate](../SECURITY.md#https) is set up | Built in |

LocalSend suits personal devices, a transfer to one person or a place without a server. TeamPaste suits company PCs where nothing may be installed, or a text everyone needs.
