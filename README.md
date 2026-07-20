# secrets-copier

Local encrypted secrets manager. Stores passwords, URLs, and notes in a single Fernet-encrypted file at `~/.secrets-copier/vault.enc`.

## Install

```bash
make install
# or: uv sync
```

> On Linux, install `xclip` or `xsel` for clipboard support:
> ```bash
> sudo apt install xclip
> ```

## Usage

### Add entries
```bash
secrets add password root-local         # prompts for value
secrets add url azure-build https://dev.azure.com/...
secrets add note aws-account-id 123456789
```

### Retrieve entries
```bash
secrets get password root-local         # copies to clipboard
secrets get url azure-build             # prints to stdout
secrets get note aws-account-id
```

### Update entries
```bash
secrets update password root-local       # prompts for a new password (replace)
secrets update url azure-build           # opens current value in an editor
secrets update note aws-account-id       # opens current value in an editor
secrets update url azure-build https://new-url  # replace value inline
secrets update url azure-build --notes "updated" # replace notes
```
Passwords are always **replaced** via a hidden prompt. URLs and notes open in your `$EDITOR`, pre-filled with the current value.
### Interactive search
```bash
secrets search                          # fuzzy search all types
secrets search --type password          # filter to passwords only
secrets search root                     # pre-seed the query
```

**In search:** type to filter, `↑`/`↓` to navigate, `Enter` to select, `Esc` to cancel.  
Type prefix filtering also works inline: type `password:root` or `url:az`.

### Other commands
```bash
secrets list                            # list all entries
secrets list --type url                 # filter by type
secrets delete root-local               # delete entry (prompts confirmation)
secrets delete root-local --yes         # skip confirmation
secrets lock                            # clear session cache
```

## Session caching

After the first unlock, the vault key is cached for **60 minutes** (configurable).  
Edit `~/.secrets-copier/config.toml`:

```toml
[session]
timeout_minutes = 60
```

Run `secrets lock` to clear the cache immediately.

## Makefile shortcuts

```bash
make install
make search
make get TYPE=password NAME=root-local
make add TYPE=url NAME=azure-build
make list TYPE=password
make lock
```