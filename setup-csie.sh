#!/bin/bash
set -e

# Bulk storage: ~/tmp2 points at the per-machine scratch disk. Normally /tmp2/$USER; when
# that is not writable (2026-11 CSIE incident: /tmp2 locked by root), /var/tmp/$USER.
# CSIE_BULK overrides both. An existing ~/tmp2 link to a writable dir is kept.
bulk_dir() {
    if [ -n "${CSIE_BULK:-}" ]; then echo "$CSIE_BULK"; return; fi
    if [ -L "$HOME/tmp2" ] && [ -w "$(readlink -f "$HOME/tmp2")" ]; then readlink -f "$HOME/tmp2"; return; fi
    local u; u=$(whoami)
    if mkdir -p "/tmp2/$u" 2>/dev/null && [ -w "/tmp2/$u" ]; then echo "/tmp2/$u"; return; fi
    mkdir -p "/var/tmp/$u" && chmod 700 "/var/tmp/$u" && echo "/var/tmp/$u"
}
BULK=$(bulk_dir)
ln -sfn "$BULK" "$HOME/tmp2"

SYMLINK_BASE="$HOME/tmp2/.symlinks"
CHEZMOI_CONFIG_DIR="$SYMLINK_BASE/.config/chezmoi"
CHEZMOI_SOURCE="$HOME/tmp2/.chezmoi-source"

# Symlink chezmoi config/state to the bulk disk (must be per-machine)
mkdir -p "$CHEZMOI_CONFIG_DIR"
mkdir -p "$HOME/.config"
ln -sfn "$CHEZMOI_CONFIG_DIR" "$HOME/.config/chezmoi"

# Pre-set machine_type so chezmoi doesn't prompt
if [ ! -f "$CHEZMOI_CONFIG_DIR/chezmoi.toml" ]; then
  cat > "$CHEZMOI_CONFIG_DIR/chezmoi.toml" << 'EOF'
[data]
    machine_type = "csie"
EOF
fi

# Reuse an existing clone (keeps local commits/edits); only re-clone if broken.
if git -C "$CHEZMOI_SOURCE" rev-parse --git-dir >/dev/null 2>&1; then
  git -C "$CHEZMOI_SOURCE" pull --ff-only
else
  rm -rf "$CHEZMOI_SOURCE"
fi

# Install chezmoi and init
sh -c "$(curl -fsLS get.chezmoi.io)" -- init --apply --source "$CHEZMOI_SOURCE" kc0506

# Clean up bootstrap chezmoi (mise installs its own)
rm -f "$HOME/bin/chezmoi"
