# Run by the hook line when neither python3 nor python starts. Nothing can be checked, so only what is plainly
# ordinary goes on: an edit to a file that is no rule or key file, a few reading commands, and the commands that
# repair Python or take the plugin out. A read or search is let through unless the file it names has the name of a
# private key or a stored sign-in. Everything else is held, and so is anything not read with certainty.
I=$(cat)
field() { printf %s "$1" | LC_ALL=C sed -n "s/.*\"$2\"[[:space:]]*:[[:space:]]*\"\\([^\"\\\\]*\\)\".*/\\1/p"; }
has() { printf %s "$1" | LC_ALL=C grep -qiE -e "$2"; }
FIX='install or repair Python 3 (for example: brew install python), or take the checks out: claude plugin disable rulestop@rulestop'
# The hook line also runs this when a file the check starts from is cut short or empty, and names that file.
WHY='Python cannot start'
if [ -n "${1:-}" ]; then
  WHY="scripts/$1 is cut short or empty"
  FIX="run claude plugin update rulestop@rulestop, or with a cloned copy: git restore scripts/$1, then git pull. Or take the checks out: claude plugin disable rulestop@rulestop"
fi
keys='id_(rsa|dsa|ecdsa|ed25519)|\.(pem|key|p12|pfx|ppk)($|[^A-Za-z0-9_])|\.env($|[^A-Za-z0-9_])|\.netrc|\.git-credentials|credentials|hosts\.yml'
dirs='(^|[ /=:~])\.(ssh|gnupg|aws|kube|docker)(/| |$)'
top=${CLAUDE_PROJECT_DIR:-.}
# The person's checks and protected files cannot be read without Python: an edit of anything they name is held.
named() {
  [ -f "$top/.rulestop/enforcement.json" ] || return 0
  c="$top/.rulestop/checks.json"
  if [ -f "$c" ] && LC_ALL=C grep -qE '"tool"[[:space:]]*:[[:space:]]*"[^"]*(Write|Edit|\.\*|\.\+|\*)' "$c"; then
    # a check on writing whose pattern holds no plain word could be about any file
    LC_ALL=C grep -oE '"match"[[:space:]]*:[[:space:]]*"([^"\\]|\\.)*"' "$c" | LC_ALL=C sed 's/^"match"[[:space:]]*:[[:space:]]*//; s/\\\\[A-Za-z]//g' |
      LC_ALL=C grep -qvE '[A-Za-z0-9_]{3,}' && return 0
  fi
  rel=${1#"$top"/}
  case $rel in /*|[A-Za-z]:*) rel=${rel##*/} ;; esac
  base=${rel##*/}
  { printf '%s\n' "$rel" | tr / '\n'; s=${base%.*}; [ ${#s} -lt 3 ] || printf '%s\n' "$s"; } | LC_ALL=C grep -vxE '\.?' > "${TMPDIR:-/tmp}/rulestop-names.$$" || return 0
  # a wildcard such as *.csv in the settings names every file with that ending
  case $base in *.*) LC_ALL=C grep -qiF -e "*.${base##*.}" "$top"/.rulestop/*.json && { rm -f "${TMPDIR:-/tmp}/rulestop-names.$$"; return 0; } ;; esac
  set -- "$top"/.rulestop/*.json
  [ ! -e "$top/RULES.md" ] || set -- "$@" "$top/RULES.md"
  LC_ALL=C grep -qiF -f "${TMPDIR:-/tmp}/rulestop-names.$$" "$@" 2>/dev/null
  r=$?; rm -f "${TMPDIR:-/tmp}/rulestop-names.$$"
  [ $r -ne 1 ]
}
secret='(^|/)(id_(rsa|dsa|ecdsa|ed25519)(_sk)?|\.netrc|\.git-credentials|\.aws/credentials|(gh|GitHub CLI)/hosts\.yml|_netrc|application_default_credentials\.json)$|\.(pem|key|p12|pfx|ppk)$'
ok=
# the call's own name stands before what it was handed
tool=$(field "${I%%\"tool_input\"*}" tool_name)
case $tool in
Glob|LS|ToolSearch|TodoWrite|TodoRead|TaskList|TaskGet|TaskOutput|NotebookRead|BashOutput|AskUserQuestion|ListMcpResourcesTool|ReadMcpResourceTool|Skill)
  ok=1 ;;     # these show no file's content and change nothing
Read|Grep)
  J=$(printf %s "$I" | LC_ALL=C sed 's/\\\\/\//g')
  p=$(field "$J" file_path); [ -n "$p" ] || p=$(field "$J" path)
  g=$(field "$J" glob)
  if [ -n "$p" ]; then ok=1
  elif [ "$tool" = Grep ] && ! has "$J" '"(file_)?path"[[:space:]]*:'; then ok=1
  fi
  # the same file spelled with // or /./ or a step back, or with the endings Windows drops
  s=$(printf %s "$p" | LC_ALL=C sed -e 's#//*#/#g' -e ':a' -e 's#/\./#/#g' -e 'ta' -e ':b' -e 's#/[^/][^/]*/\.\./#/#' -e 'tb' -e 's#::\$[A-Za-z]*$##' -e 's#[. ]*$##')
  has "$s" "$secret" && ok=
  has "$p" "$secret" && ok=
  has "$p" '(^|/)\.(ssh|gnupg)/?$' && ok=
  # a link is judged by what it points at
  case $p in /*|[A-Za-z]:*) f=$p ;; *) f=$top/$p ;; esac
  [ -n "$p" ] && [ -L "$f" ] && has "$(readlink "$f")" "$secret" && ok=
  # a search through a folder of keys or sign-ins, or through the home folder or one above it, shows what they hold
  if [ "$tool" = Grep ] && [ -n "$p" ]; then
    has "$s" '(^|/)\.(ssh|gnupg|aws)/?$|(^|/)\.config(/(gh|gcloud))?/?$|(^|/)(gcloud|GitHub CLI)/?$|^~' && ok=
    h=$(printf %s "${HOME:-/nowhere}" | tr '\134' /)
    case $h/ in "${s%/}"/*) ok= ;; esac
  fi
  # a .pem that is only a public certificate: its first line says so and no private key follows
  case $p in
  *.[pP][eE][mM]) f=$p; case $f in /*|[A-Za-z]:*) ;; *) f=$top/$f ;; esac
    [ -f "$f" ] && head -n 1 "$f" | LC_ALL=C grep -q 'CERTIFICATE-----' && ! LC_ALL=C grep -q 'PRIVATE KEY' "$f" && ok=1 ;;
  esac
  [ -z "$g" ] || { has "$g" "$secret" && ok=; } ;;
Write|Edit|MultiEdit|NotebookEdit)
  J=$(printf %s "$I" | LC_ALL=C sed 's/\\\\/\//g')
  p=$(field "$J" file_path); [ -n "$p" ] || p=$(field "$J" notebook_path)
  [ -n "$p" ] && [ ! -L "$p" ] &&
    ! has "$p" "$dirs|(^|/)\\.\\.(/|\$)|(^|/)(\\.rulestop|\\.claude|\\.git)(/|\$)|(^|/)rules\\.md\$|/plugins/(cache|data)/|$keys" && ok=1
  case $p in "${CLAUDE_PLUGIN_ROOT:-/nowhere}"/*) ok= ;; esac
  [ -n "$ok" ] && named "$p" && ok= ;;
Bash)
  c=$(field "$I" command)
  if [ -n "$c" ] && has "$c" '^[A-Za-z0-9 _./=@:,+~-]*$' && ! has "$c" "$keys|$dirs|--output|--ext-diff|--textconv"; then
    has "$c" '^ *(ls|pwd|cat|head|tail|wc|grep|which|git (status|diff|log|show))( |$)' && ok=1
    has "$c" '^ *(python3?|py) (--version|-V) *$' && ok=1
    has "$c" '^ *((sudo )?(apt|apt-get|dnf)|brew|winget|uv python|pyenv) (install|reinstall|upgrade|link)( -y| --id)? [Pp]ython[A-Za-z0-9.@]* *$' && ok=1
    has "$c" '^ *(xcode-select --install|claude plugin (disable|update|uninstall) rulestop(@rulestop)?) *$' && ok=1
    # a search through every file under a folder outside the project could read keys
    if has "$c" '^ *grep( .*)?( -[A-Za-z]*[rR]| --(rec|der|di)[a-z-]*| -[A-Za-z]*d( |recurse))'; then
      has " $(printf %s "$c" | LC_ALL=C sed "s#$top/##g") " ' [~/]| [^ ]*\.\.|=[~/]|( |=)[A-Za-z]:' && ok=
    fi
    # git diff reads any two paths, in a repository or not
    if has "$c" '^ *git (diff|log|show)( |$)'; then
      has " $(printf %s "$c" | LC_ALL=C sed "s#$top/##g") " ' --no-index| ([~/]|\.\./|[A-Za-z]:[/ ])' && ok=
    fi
  fi ;;
esac
if [ -n "$ok" ]; then
  printf '{"systemMessage": "rulestop warning: %s, so nothing is checked. Risky actions are held until it works: %s."}\n' "$WHY" "$FIX"
  exit 0
fi
case $tool in Bash) what="this command" ;; *[!A-Za-z0-9_.-]*|"") what="this action" ;; *) what="this $tool call" ;; esac
echo "Action stopped: $WHY, so $what was not run: it could not be checked. Reading and plain editing still work. Merges, pushes, deploys, deletes, sends, rule files, key files and anything not plainly reading or editing are held. What to do: tell the person to $FIX." >&2
exit 2
# rulestop: whole
