#!/bin/bash
# Guard for operator-only files (paper, Section IV-E, Listing 7).
# Runs before every Edit/Write/Bash call of Claude in this repository; exit 2 blocks the call.
# Operator-only: risk/ (limits), .env files (keys), and deleting the KILL file (restarting
# the bots after a kill is the operator's decision). Creating KILL is allowed: it only
# ever reduces risk.
input=$(cat)
f=$(printf '%s' "$input" | jq -r '.tool_input.file_path // .tool_input.notebook_path // empty')
cmd=$(printf '%s' "$input" | jq -r '.tool_input.command // empty')

case "$f" in
  */risk/*|risk/*|*.env|*/.env*|.env*)
    echo "blocked: $f is operator-only. The operator changes it on github.com." >&2; exit 2 ;;
esac

if [ -n "$cmd" ]; then
  if printf '%s' "$cmd" | grep -qE '(risk/|\.env)' &&
     printf '%s' "$cmd" | grep -qE '(>|\btee\b|sed +-i|\bmv\b|\bcp\b|\brm\b|truncate|\bdd\b|python|perl|git +(rm|mv|checkout|restore|reset|apply|am|stash))'; then
    echo "blocked: this command could change an operator-only file (risk/ or .env)." >&2; exit 2
  fi
  if printf '%s' "$cmd" | grep -qE '(\brm\b|git +rm|\bmv\b|unlink)[^;&|]*\bKILL\b'; then
    echo "blocked: only the operator removes the KILL file (that restarts the bots)." >&2; exit 2
  fi
fi
exit 0
