#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
[[ "$VM" =~ ^v[12]-(cp|worker)$ && "$CPU" =~ ^[24]$ && "$RAM" =~ ^[24]$ ]]
[[ "$LIMA_HOME" == "$PWD/.l" ]] || { echo "Use make local-up" >&2; exit 2; }
if [[ -f "$LIMA_HOME/$VM/lima.yaml" ]]; then
  limactl start -y --timeout 8m "$VM"
else
  limactl start -y --timeout 8m --name="$VM" --cpus="$CPU" --memory="$RAM" --mount-none .run/lima.yaml
fi
