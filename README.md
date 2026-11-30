# Tapo IR Lite

Send-only Home Assistant integration for the IR remotes stored on a Tapo H1xx
IR hub (for example the H110). Every stored IR key becomes a Home Assistant
button, every stored remote becomes a `remote` entity, and AC profiles get a
conservative `climate` entity.

This is a reduced fork of [Loadst0ne/tapo-ir-hub](https://github.com/Loadst0ne/tapo-ir-hub)
v2.1.0 (MIT). All credit for the protocol work goes to the original author.

## What is different from the original

| | Tapo IR Hub 2.1.0 | Tapo IR Lite |
|---|---|---|
| Connection | Shared TP-Link session or direct credentials | **Shared TP-Link session only** |
| Stored credentials | Direct mode stores the Tapo password | **None** |
| Third-party Python packages | `plugp100` | **None** |
| Hub methods it can call | Send, create, edit, rename, learn, delete | **Only `sendIrCmdById` and `sendIrCmdByStatus`** (allow-listed in code) |
| Admin websocket API and control card | Yes | **Removed** |
| Polling | Forces the core TP-Link coordinator to refresh | **Reads the core coordinator's cached data only** |
| `remote.send_command` limits | Unbounded repeats/delay | **1-20 repeats, 0-5 s delay** |
| Config flow without a shared hub | Falls through to a password form | **Aborts** |

Manage remotes and learn keys in the Tapo app. Tapo IR Lite picks up new keys
automatically on its next scan.

## Requirements

- Home Assistant 2026.8 or newer.
- The H1xx hub already added through the core **TP-Link Smart Home**
  integration, with at least one IR remote stored on the hub.

## Installation

1. In Home Assistant open **Settings > Marketplace** (HACS on older versions)
   and add this repository as a custom **Integration** repository:
   `https://github.com/casebass3-max/tapo-ir-lite`
2. Install **Tapo IR Lite** and restart Home Assistant.
3. **Settings > Devices & services > Add integration > Tapo IR Lite** and pick
   your hub from the list. If the list is empty the flow stops; it never asks
   for a password.

Manual install: copy `custom_components/tapo_ir_lite` into your Home Assistant
`config/custom_components/` folder and restart.

## Entities

- `button.<remote>_<key>` for every stored key, for example TV *Home*,
  *Mute*, *Volume up*, *Volume down*.
- `remote.<remote>` with `remote.send_command` (`command` accepts the key
  name, label or slug).
- `climate.<remote>` for AC profiles (mode and temperature).
- Hub sensors: discovered devices and last scan; a *Rescan* button.

## Limitations

- IR is one-way. Home Assistant cannot know the real state of the appliance.
- The adapter relies on internals of the core TP-Link integration
  (`runtime_data.parent_coordinator`, child `_info`). A Home Assistant update
  can break it; the core TP-Link integration itself is never affected, and a
  repair issue is raised.
- Tapo does not publish a local API. Hub firmware updates may change behavior.

## Development

```sh
python -m unittest discover -s tests -v
```

## License

MIT. See [LICENSE](LICENSE); the original copyright notice is preserved.
