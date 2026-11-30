# Tapo IR Lite integration package

Send-only adapter over Home Assistant's loaded core TP-Link session for Tapo
H1xx IR hubs. It exposes one button per stored IR key, a remote entity per
stored remote, conservative AC climate control and two diagnostic sensors.

It can only send `sendIrCmdById` and `sendIrCmdByStatus`. It cannot create,
edit, learn or delete anything on the hub. See the repository
[README](../../README.md).
