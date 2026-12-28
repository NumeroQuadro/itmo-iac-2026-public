#!/usr/bin/env bash
set -euo pipefail
umask 077
cd "$(dirname "$0")/.."
if [[ "${1:-}" != isolated ]]; then
  exec env -i PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin" \
    HOME="$PWD/.run/home" TMPDIR="$PWD/.run/tmp" XDG_CACHE_HOME="$PWD/.run/cache" \
    CHECKPOINT_DISABLE=1 /bin/bash scripts/setup.sh isolated
fi
mkdir -p .tools/{bin,lima,downloads} .run/{tmp,home,cache}
for tool in uv shasum curl unzip; do
  command -v "$tool" >/dev/null || { echo "Отсутствует $tool, см. README.md" >&2; exit 2; }
done

fetch_verified() {
  local url=$1 output=$2 digest=$3
  if [[ -f "$output" ]] && echo "$digest  $output" | shasum -a 256 -c - >/dev/null; then
    return
  fi
  curl -q --proto '=https' --retry 3 --fail --show-error --location --silent "$url" -o "$output.part"
  echo "$digest  $output.part" | shasum -a 256 -c -
  mv "$output.part" "$output"
}

case "$(uname -s)-$(uname -m)" in
  Darwin-arm64) arch=darwin_arm64; digest=1ec818694f4905a016f34daf131ea6e8a058d1c8fb031eca3b63a19d1f22d184 ;;
  Darwin-x86_64) arch=darwin_amd64; digest=f5dc415ff9368b0856f3c97c90191bf4715f9f9cfcbd6e9c9926515cd1f9f2c4 ;;
  Linux-x86_64) arch=linux_amd64; digest=c020da3e2b9e6ab1484119034bfe4233aa2b1669fc10e2455edded020ccd0510 ;;
  Linux-aarch64) arch=linux_arm64; digest=f776c79bfd8ab9c2ddef36a2a2c27b8b44f9cd0ab56f7e6ce1e39e5884a985db ;;
  *) echo 'Поддерживаются macOS и Linux (amd64, arm64)' >&2; exit 2 ;;
esac

if [[ ! -x .tools/bin/terraform ]]; then
  fetch_verified "https://releases.hashicorp.com/terraform/1.17.3/terraform_1.17.3_${arch}.zip" .tools/downloads/terraform.zip "$digest"
  unzip -p .tools/downloads/terraform.zip terraform > .tools/bin/terraform.next
  chmod 700 .tools/bin/terraform.next
  mv .tools/bin/terraform.next .tools/bin/terraform
fi
.tools/bin/terraform version

if [[ "$arch" == darwin_arm64 ]]; then
  if [[ ! -x .tools/lima/bin/limactl ]]; then
    fetch_verified https://github.com/lima-vm/lima/releases/download/v2.3.1/lima-2.3.1-Darwin-arm64.tar.gz \
      .tools/downloads/lima.tar.gz 79d2b6c357cfd1c4a93ead440d7f545c5b5e159d1c2090c4a2b418cfa4198bc1
    tar -xzf .tools/downloads/lima.tar.gz -C .tools/lima
  fi
  .tools/lima/bin/limactl --version
fi
if [[ ! -x .venv/bin/python ]]; then
  uv --no-config venv --python 3.13 .venv
fi
uv --no-config pip install --python .venv/bin/python --require-hashes -r requirements.lock
uv --no-config pip check --python .venv/bin/python
