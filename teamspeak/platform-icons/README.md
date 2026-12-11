# TeamSpeak platform icons

A Compose/Portainer stack with a ServerQuery bot that gives every client an icon for its platform: Windows, Linux, macOS, Android or iOS. The icon is the client's own icon (`i_icon_id`), so no extra server groups are needed. The whole bot (a Python script) is embedded in `docker-compose.yml`, so the stack can be pasted into Portainer as it is.

## How it works

1. The bot logs in via the SSH query port, sets its nickname and registers for server events.
2. It uploads the PNG files from `ICON_DIR` to the server, unless they are already there. The icon ID is the CRC32 of the file, as in the TeamSpeak client.
3. It checks every client that is online, and from then on every client that joins.
4. It reads the platform with `clientinfo` (`client_platform`) and sets `i_icon_id` on the client with `clientaddperm`.

When a client joins later from another device, the icon is switched. When the platform has no icon, a platform icon set earlier is removed again.

The icon belongs to the identity, not to the connection. When someone is connected with the same identity from two devices at once, for example PC and phone, both show the icon of the device that joined last. When one of them disconnects, the bot checks the connection that is still online and switches the icon back to its platform. Query clients are ignored. Clients can be ignored by unique ID or by server group.

Clients that already have another icon, for example one you gave them by hand, are left alone. Set `KEEP_CUSTOM=0` to replace those too.

## Requirements

- TeamSpeak 6 server with the SSH query port and the file transfer port reachable from the Docker network of this stack
- the Docker network of the TeamSpeak container. The stack expects an external network called `teamspeak-server_default`, set `TS_NETWORK` if yours differs.
- a query login with enough rights (see below)
- the icons as PNG files, see below

## Icons

Put one PNG per platform into a folder on the host, `/opt/ts-platform-icons` by default or any path set with `ICON_DIR`. The folder is mounted read-only to `/icons`.

```
/opt/ts-platform-icons/
├── windows.png
├── linux.png
├── macos.png
├── android.png
└── ios.png
```

Use small square icons, 16×16 like the other icons in the tree, or larger if your server allows it (`i_max_icon_filesize`). A missing file means that platform gets no icon.

If an icon is already on the server, you can set its ID with `ICON_WINDOWS`, `ICON_LINUX`, `ICON_MACOS`, `ICON_ANDROID` or `ICON_IOS` instead of providing the file.

After changing a file, restart the stack. The changed file gets a new ID and is uploaded, and clients get the new icon on their next join. The old file stays on the server.

## Query login

Create a dedicated global login in the query console (`ssh -p 10022 serveradmin@127.0.0.1`):

```
use 0
queryloginadd client_login_name=iconbot
```

The answer contains the generated password. It is shown only once, so copy it right away. `queryloginlist` shows all logins.

New logins are implicitly members of the default group Guest Server Query, which cannot be assigned manually. If the log shows `insufficient client permissions`, the bot needs more rights. Either add the login to another query group:

```
use 1
servergroupaddclient sgid=2 cldbid=<cldbid of iconbot>
```

or grant the missing permissions to a group:

| Permission | Why |
|---|---|
| `b_virtualserver_notify_register` | get notified about joins |
| `b_virtualserver_client_list`, `b_client_info_view` | list clients and read their platform |
| `b_virtualserver_client_permission_list` | read the current icon of a client |
| `i_permission_modify_power` | set `i_icon_id`, at least its needed modify power |
| `b_icon_manage`, `i_ft_file_upload_power`, `i_ft_file_browse_power` | upload the icons, only needed when the bot uploads them |
| `b_channel_join_permanent`, `i_channel_join_power` | move into `TS_CID` |

## Variables

| Variable | Default | Description |
|---|---|---|
| `TS_PASSWORD` | required | password of the query login |
| `TS_USER` | `serveradmin` | query login name |
| `TS_HOST` | `teamspeak6-server` | host of the query port (container name) |
| `TS_NETWORK` | `teamspeak-server_default` | Docker network of the TeamSpeak container |
| `TS_PORT` | `10022` | SSH query port |
| `TS_SID` | `1` | virtual server ID |
| `TS_NICK` | `Platform-Icons` | nickname of the bot |
| `TS_CID` | empty | channel ID to park the bot in |
| `KEEPALIVE` | `60` | seconds between keep-alives |
| `FT_HOST` | `TS_HOST` | host of the file transfer port, the port itself comes from the server |
| `ICON_DIR` | `/opt/ts-platform-icons` | host folder with the PNG files, mounted read-only to `/icons` |
| `ICON_WINDOWS` | empty | ID of an icon already on the server, used instead of `windows.png` |
| `ICON_LINUX` | empty | same for Linux |
| `ICON_MACOS` | empty | same for macOS |
| `ICON_ANDROID` | empty | same for Android |
| `ICON_IOS` | empty | same for iOS |
| `KEEP_CUSTOM` | `1` | leave clients alone that already have another icon, `0` replaces it |
| `IGNORE_UIDS` | empty | comma separated unique IDs that are never changed |
| `IGNORE_SGIDS` | empty | comma separated server group IDs that are never changed |

## Platforms

The platform text a client reports is matched by parts of it, case insensitive:

| Icon | Matches |
|---|---|
| windows | `win` |
| macos | `os x`, `osx`, `mac` |
| android | `android` |
| ios | `ios`, `iphone`, `ipad` |
| linux | `linux` |

A platform that matches none of them is logged once as `unknown platform: <text>`.

## Deploy

In Portainer: Stacks, Add stack, paste `docker-compose.yml`, set the variables under Environment variables (at least `TS_PASSWORD`), then Deploy the stack. Check the result with:

```bash
docker logs --tail 20 ts-platform-icons
```

`icons: ...` lists the icon IDs in use, `connected, ...` means the bot is running. A change is logged as `<nickname>: <platform> -> <icon>`.
