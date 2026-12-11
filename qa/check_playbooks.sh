#!/usr/bin/env bash
set -u
root="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)" || exit 1
cd "$root/ansible" || exit 1
if ! command -v ansible-playbook >/dev/null 2>&1; then
  echo 'ERROR: ansible-playbook is not installed' >&2
  exit 127
fi
shopt -s nullglob
files=(playbooks/*.yml playbooks/*.yaml)
if (( ${#files[@]} == 0 )); then
  echo 'ERROR: no playbooks found' >&2
  exit 2
fi
failed=0
for file in "${files[@]}"; do
  printf '\nChecking %s\n' "$file"
  if ansible-playbook "$file" --syntax-check; then
    echo "PASS: $file"
  else
    echo "FAIL: $file" >&2
    failed=1
  fi
done
exit "$failed"
