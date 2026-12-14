#!/bin/sh
# Installs or upgrades hopper-documentation and adds it to every supported tool found on this machine.
#
#   curl -fsSL https://github.com/jonathanpah/hopper-documentation/releases/latest/download/install.sh | sh
#
# Without an argument it installs the latest release; `sh -s -- v3.6.2` installs that version. It clones the
# release into ~/.local/share/hopper-documentation/<version>, points the `current` link at it, and installs the
# plugin in Claude Code (which the Grok Build terminal and editor load), Codex and Antigravity, the same steps as
# the manual installation in the README (SPEC, R64). Running it again upgrades. Requires git and Python 3.9+.
#
# The whole script is one function, called on the last line, so that `curl | sh` never runs a partial download.

main() {
    set -eu

    repository="https://github.com/jonathanpah/hopper-documentation.git"
    plugin="hopper-documentation"
    base="$HOME/.local/share/$plugin"
    program_path="$plugin/skills/$plugin/scripts/hopper_documentation.py"

    version=""
    for argument in "$@"; do
        case "$argument" in
        -h | --help)
            usage
            return 0
            ;;
        v[0-9]*.[0-9]*.[0-9]*)
            [ -z "$version" ] || fail "give at most 1 version."
            version="$argument"
            ;;
        *) fail "unknown argument: $argument (expected a version such as v3.6.2)." ;;
        esac
    done

    command -v git >/dev/null 2>&1 || fail "git not found. Install git and run this again."
    command -v python3 >/dev/null 2>&1 || fail "python3 not found. Install Python 3.9 or newer and run this again."
    python3 -c 'import sys; sys.exit(sys.version_info < (3, 9))' ||
        fail "Python 3.9 or newer is required; python3 is $(python3 -c 'import platform; print(platform.python_version())')."

    tools=""
    for tool in claude codex agy; do
        if command -v "$tool" >/dev/null 2>&1; then tools="$tools $tool"; fi
    done
    [ -n "$tools" ] || fail "none of claude (Claude Code and Grok Build), codex (Codex) or agy (Antigravity) is on PATH. Install a supported tool and run this again."

    if [ -z "$version" ]; then
        version=$(latest_version)
        [ -n "$version" ] || fail "could not list the releases of $repository."
    fi
    destination="$base/$version"
    say "hopper-documentation $version"

    if [ -f "$destination/$program_path" ]; then
        say "  Already downloaded in $(tilde "$destination")"
    elif [ -e "$destination" ] || [ -L "$destination" ]; then
        fail "$destination exists but does not hold $plugin. Move it away and run this again."
    else
        mkdir -p "$base"
        download="$base/.download-$version-$$"
        trap 'rm -rf "$download" "$download.log"' EXIT
        trap 'exit 130' INT TERM
        # git's messages show only when the clone fails. From git 2.49, cloning an annotated tag with --branch warns
        # that the tag "is not a commit", although the clone is right, and every release tag is annotated.
        if ! git -c advice.detachedHead=false clone -q --depth 1 --branch "$version" "$repository" "$download" \
            </dev/null 2>"$download.log"; then
            cat "$download.log" >&2
            fail "could not download $version from $repository."
        fi
        [ -f "$download/$program_path" ] || fail "$version does not hold $program_path."
        mv "$download" "$destination"
        say "  Downloaded to $(tilde "$destination")"
    fi

    if [ -e "$base/current" ] && ! [ -L "$base/current" ]; then
        fail "$base/current is not a link. Move it away and run this again."
    fi
    wait_for_runs
    ln -sfn "$destination" "$base/current"
    # Installations from 3.3.7 or older have an `atual` link, and their approved Codex hook goes through it.
    if [ -L "$base/atual" ]; then ln -sfn "$destination" "$base/atual"; fi
    package="$base/current/$plugin"
    program="$base/current/$program_path"

    log=$(mktemp "${TMPDIR:-/tmp}/hopper-documentation-install.XXXXXX")
    notes=$(mktemp "${TMPDIR:-/tmp}/hopper-documentation-install.XXXXXX")
    failed=""
    for tool in $tools; do
        case "$tool" in
        claude)
            label="Claude Code"
            ;;
        codex)
            label="Codex"
            ;;
        agy)
            label="Antigravity"
            ;;
        esac
        : >"$notes"
        if "install_$tool"; then
            say "$label: installed"
        else
            say "$label: failed"
            failed="$failed, $label"
        fi
        sed 's/^/  /' "$notes"
    done
    rm -f "$log" "$notes"

    if grok_found; then
        case "$tools" in
        *claude*) say "Grok Build: uses the Claude Code plugin" ;;
        *) say "Grok Build: needs Claude Code, whose plugins it loads. Install Claude Code and run this again." ;;
        esac
    fi

    if [ -n "$failed" ]; then
        fail "the installation failed in ${failed#, }. The output above shows the command and its error."
    fi
    say ""
    say "Done. Open a new session in each tool. To check the setup:"
    say "  python3 $(tilde "$program") config"
}

usage() {
    cat <<'EOF'
Usage: install.sh [vX.Y.Z]

Installs hopper-documentation, the latest release or the version given, and adds it to Claude Code (also used by
the Grok Build terminal and editor), Codex and Antigravity, when they are installed. Run it again to upgrade.
EOF
}

say() { printf '%s\n' "$*"; }

fail() {
    printf 'install.sh: %s\n' "$*" >&2
    exit 1
}

tilde() {
    case "$1" in
    "$HOME"/*) printf '~%s' "${1#"$HOME"}" ;;
    *) printf '%s' "$1" ;;
    esac
}

# The highest vX.Y.Z tag, compared by number, so v3.10.0 comes after v3.9.0.
latest_version() {
    git ls-remote --tags --refs "$repository" </dev/null 2>/dev/null |
        sed -n 's|.*refs/tags/v\([0-9][0-9]*\.[0-9][0-9]*\.[0-9][0-9]*\)$|\1|p' |
        sort -t . -k 1,1n -k 2,2n -k 3,3n | tail -n 1 | sed 's/^./v&/'
}

# Two versions must not run at the same time, so the `current` link changes only when no hook, check or run of
# the program is in progress. A run ends within the 30-minute writer timeout.
wait_for_runs() {
    command -v pgrep >/dev/null 2>&1 || return 0
    pgrep -f 'hopper_documentation[.]py' >/dev/null 2>&1 || return 0
    say "  Waiting for a documentation run in progress to end (press Ctrl+C to stop and run this again later)..."
    while pgrep -f 'hopper_documentation[.]py' >/dev/null 2>&1; do sleep 3; done
}

# Runs 1 command with its output in the log. When it fails, the notes shown under the tool get the command and
# its output.
step() {
    if "$@" </dev/null >"$log" 2>&1; then return 0; fi
    printf 'Command failed: %s\n' "$*" >>"$notes"
    sed 's/^/  /' "$log" >>"$notes"
    return 1
}

# Runs 1 command whose failure is expected, such as removing a plugin that is not installed.
quietly() { "$@" </dev/null >/dev/null 2>&1 || true; }

# Removing first and adding again works for a new installation and for an upgrade, in every version of the tools.
install_claude() {
    quietly claude plugin uninstall "$plugin@$plugin"
    quietly claude plugin marketplace remove "$plugin"
    step claude plugin marketplace add "$package" && step claude plugin install "$plugin@$plugin"
}

# The Codex hook lives in the account's hooks.json and goes through the `current` link, so only a first
# installation asks for its approval (SPEC, R63).
install_codex() {
    quietly codex plugin remove "$plugin@$plugin"
    quietly codex plugin marketplace remove "$plugin"
    step codex plugin marketplace add "$package" && step codex plugin add "$plugin@$plugin" &&
        step python3 "$program" codex-hook || return 1
    # The message of codex-hook says whether the hook needs its first approval.
    cat "$log" >>"$notes"
}

install_agy() {
    step agy plugin validate "$package" && step agy plugin install "$package"
}

grok_found() { command -v grok >/dev/null 2>&1 || [ -x "$HOME/.grok/bin/grok" ]; }

main "$@"
