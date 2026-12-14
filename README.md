# Internet Archive Tools

Standalone `uv` project for managing selected Internet Archive workflows:

- Upload a local directory to an item.
- Download files matching a remote folder prefix and extensions.
- Delete files under a remote folder prefix with explicit confirmation.

## Setup

```bash
uv sync
```

Internet Archive credentials are read from the environment when needed:

```bash
export IA_ACCESS_KEY="your-access-key"
export IA_SECRET_KEY="your-secret-key"
```

Uploads can also use your local `ia configure` credentials if the environment
variables are not set. Deletes require the environment variables.

## Upload

```bash
uv run ia-archive upload Hayat-us-Sahabah-Malayalam-Audio "../Hayat al-Sahaba" \
  --metadata metadata.example.toml
```

Metadata precedence: CLI flags > `--metadata` file > built-in defaults
(`collection=opensource_audio`, `mediatype=audio`, `date=<current year>`).
`--subject` values are appended to the file's subjects.

By default, upload does not remove remote files and never touches local files.
To mirror the local file map and delete remote *original* files not present
locally (Archive.org system files and derivatives are never deleted), add
`--sync-delete --yes` (requires `IA_ACCESS_KEY`/`IA_SECRET_KEY`):

```bash
uv run ia-archive upload Hayat-us-Sahabah-Malayalam-Audio "../Hayat al-Sahaba" \
  --metadata metadata.example.toml \
  --sync-delete --yes
```

## Download

Download markdown and text files under `Malayalam_Chapters/`:

```bash
uv run ia-archive download Fazail-e-Sadqaat-Malayalam-Audio ./downloads
```

Customize the prefix or extensions:

```bash
uv run ia-archive download Fazail-e-Sadqaat-Malayalam-Audio ./downloads \
  --prefix Malayalam_Chapters \
  --extension .md \
  --extension .txt
```

`--extension` replaces the defaults (`.md`, `.txt`); matching is
case-insensitive and the leading dot is optional. Exits non-zero if the item
does not exist or any file fails to download.

## Delete

Preview what would be deleted (no credentials needed):

```bash
uv run ia-archive delete Fazail-e-Sadqaat-Malayalam-Audio --prefix Malayalam_Chapters --dry-run
```

Delete all files under a remote prefix (an empty prefix is refused, and
Archive.org system files are always skipped):

```bash
uv run ia-archive delete Fazail-e-Sadqaat-Malayalam-Audio \
  --prefix Malayalam_Chapters \
  --yes
```

## Development

```bash
uv run pytest
uv run ruff check .
```
