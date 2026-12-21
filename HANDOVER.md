# Handover

uv CLI to upload, download and delete files in Internet Archive items.

## Decisions (why)

- Deletes need explicit confirmation; `--sync-delete` was fixed after it could delete local data.
- TOML subjects are kept as a list; truncated name collisions are rejected instead of overwriting.

## Rejected options

- None recorded yet. Add them here as they come up.
