#!/bin/sh
# Inkscape's bundled macOS library paths can make system libraries load its
# libiconv instead of the system copy. Clear those overrides before Python starts.
unset DYLD_LIBRARY_PATH DYLD_FALLBACK_LIBRARY_PATH DYLD_VERSIONED_LIBRARY_PATH

# Prefer a standalone Python on macOS. The bundled interpreter can require
# library overrides that conflict with the system libraries.
python=python3
if [ "$(uname -s)" = Darwin ]; then
    for candidate in /opt/homebrew/bin/python3 /usr/local/bin/python3 /usr/bin/python3; do
        if [ -x "$candidate" ]; then
            python=$candidate
            break
        fi
    done
fi

# Inkscape can launch the wrapper by basename from the extensions directory.
script_dir=$(dirname "$0")
exec "$python" "$script_dir/export-square-pngs.py" "$@"
