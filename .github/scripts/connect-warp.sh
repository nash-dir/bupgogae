#!/usr/bin/env bash
# Install and connect the official Cloudflare consumer WARP client on an
# ephemeral Ubuntu 24.04 GitHub-hosted runner.
#
# This script intentionally has no project credential. The package comes from
# Cloudflare's official apt repository and is accepted only when its InRelease
# index is signed by the pinned Cloudflare repository key and the package's
# SHA-256 matches that signed index. No fixed client version is pinned, so a
# release that Cloudflare removes from its pool cannot stop the run. The last
# verified package and its signed index are kept in an Actions cache directory
# and are used, after the same signature and SHA-256 checks, only when the
# repository cannot be reached. The crawl step injects only the law.go.kr API
# key after this script has verified the WARP route. The official Cloudflare
# daemon remains part of that job's trusted computing base until the workflow
# disconnects and stops it immediately after crawling.

set -Eeuo pipefail
# Verification helpers run inside command substitutions; keep errexit there.
shopt -s inherit_errexit

readonly WARP_APT_URL="https://pkg.cloudflareclient.com/"
readonly WARP_APT_SUITE="noble"
readonly WARP_APT_COMPONENT="main"
readonly WARP_APT_ARCH="amd64"
readonly WARP_KEY_URL="https://pkg.cloudflareclient.com/pubkey.gpg"
# Primary key fingerprint of Cloudflare's WARP package repository signing key.
# A key rotation fails closed here (the cached package still works) until the
# new fingerprint is reviewed and pinned.
readonly WARP_KEY_FINGERPRINT="C068A2B5771775193CBE1F2F6E2DD2174FA1C3BA"
readonly WARP_PACKAGE_NAME="cloudflare-warp"
readonly WARP_CACHE_DIR="${HOME}/.cache/cloudflare-warp-apt"
readonly WARP_TRACE_URL="https://www.cloudflare.com/cdn-cgi/trace"
readonly WARP_ROUTE_MODE="${WARP_ROUTE_MODE:-proxy}"

if [[ "${CLOUDFLARE_WARP_TOS_ACCEPTED:-}" != "true" ]]; then
  echo '::error title=WARP configuration missing::Repository owner must review Cloudflare Application Terms and set CLOUDFLARE_WARP_TOS_ACCEPTED=true. See docs/release-0.9.0.md.' >&2
  cat >&2 <<'EOF'
Cloudflare WARP terms have not been acknowledged for this repository.
An authorized repository owner must review:
  https://www.cloudflare.com/application/terms/
Then set the non-secret GitHub Actions repository variable:
  CLOUDFLARE_WARP_TOS_ACCEPTED=true
EOF
  exit 2
fi
if [[ "${WARP_ROUTE_MODE}" != "proxy" ]]; then
  echo "WARP_ROUTE_MODE must be 'proxy' to preserve runner connectivity" >&2
  exit 1
fi

# Keep the repository suite aligned with the supported, explicitly pinned
# runner. Refuse silent fallback to a different distro or architecture.
# shellcheck disable=SC1091
source /etc/os-release
if [[ "${ID:-}" != "ubuntu" || "${VERSION_CODENAME:-}" != "${WARP_APT_SUITE}" ]]; then
  echo "Official WARP setup requires Ubuntu 24.04 (noble)" >&2
  exit 1
fi
if [[ "$(dpkg --print-architecture)" != "${WARP_APT_ARCH}" ]]; then
  echo "Official WARP repository setup requires amd64" >&2
  exit 1
fi

temp_dir="$(mktemp -d)"
trap 'sudo rm -rf -- "${temp_dir}"' EXIT
# apt's unprivileged _apt sandbox must be able to read the keyring and write
# the isolated lists directory below.
chmod 0755 "${temp_dir}"

sudo apt-get update
sudo env DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a \
  apt-get install --yes --no-install-recommends ca-certificates curl gnupg

# Write a binary keyring holding only the pinned primary key (and its
# subkeys) from an armored or binary OpenPGP key file. Fails unless the
# pinned fingerprint is present.
export_pinned_keyring() {
  local key_file="$1" keyring="$2" gpg_home
  gpg_home="$(mktemp -d)"
  gpg --homedir "${gpg_home}" --batch --quiet --import "${key_file}" 2>/dev/null
  local fingerprints
  fingerprints="$(
    gpg --homedir "${gpg_home}" --batch --with-colons --fingerprint 2>/dev/null |
      awk -F: '$1 == "pub" { want = 1; next } want && $1 == "fpr" { print $10; want = 0 }'
  )"
  if ! grep -qx "${WARP_KEY_FINGERPRINT}" <<< "${fingerprints}"; then
    echo "Cloudflare repository key fingerprint mismatch; pinned ${WARP_KEY_FINGERPRINT}, found: ${fingerprints//$'\n'/ }" >&2
    rm -rf -- "${gpg_home}"
    return 1
  fi
  gpg --homedir "${gpg_home}" --batch --export "${WARP_KEY_FINGERPRINT}" > "${keyring}"
  rm -rf -- "${gpg_home}"
  [[ -s "${keyring}" ]]
}

# Verify a package bundle (keyring.gpg, InRelease, Packages, one .deb) using
# only the pinned key: signed InRelease -> Packages SHA-256 -> .deb SHA-256.
# Prints the verified package version.
verify_bundle() {
  local bundle="$1" work
  work="$(mktemp -d)"
  export_pinned_keyring "${bundle}/keyring.gpg" "${work}/keyring.gpg" || return 1
  if ! gpgv --keyring "${work}/keyring.gpg" --output "${work}/Release" \
    "${bundle}/InRelease" 2>/dev/null
  then
    echo "InRelease signature is not valid for the pinned Cloudflare key" >&2
    return 1
  fi
  local codename
  codename="$(awk -F': ' '$1 == "Codename" { print $2; exit }' "${work}/Release")"
  if [[ "${codename}" != "${WARP_APT_SUITE}" ]]; then
    echo "Signed index is for '${codename}', not ${WARP_APT_SUITE}" >&2
    return 1
  fi
  local index_path="${WARP_APT_COMPONENT}/binary-${WARP_APT_ARCH}/Packages"
  local index_sha256
  index_sha256="$(
    awk -v path="${index_path}" '
      /^[^ ]/ { in_sha256 = ($0 == "SHA256:") ; next }
      in_sha256 && $3 == path { print $1; exit }
    ' "${work}/Release"
  )"
  if [[ ! "${index_sha256}" =~ ^[0-9a-f]{64}$ ]]; then
    echo "Signed index has no SHA-256 for ${index_path}" >&2
    return 1
  fi
  if ! printf '%s  %s\n' "${index_sha256}" "${bundle}/Packages" |
    sha256sum --check --strict --quiet -
  then
    echo "Packages index does not match the signed InRelease" >&2
    return 1
  fi

  local debs=("${bundle}"/*.deb)
  if [[ "${#debs[@]}" -ne 1 || ! -f "${debs[0]}" ]]; then
    echo "Expected exactly one cached ${WARP_PACKAGE_NAME} package" >&2
    return 1
  fi
  local deb="${debs[0]}" deb_sha256
  deb_sha256="$(sha256sum "${deb}" | awk '{ print $1 }')"
  # Read the stanza whose SHA256 equals the package, from the verified index.
  local stanza
  stanza="$(
    awk -v RS='' -v sha="${deb_sha256}" '
      $0 ~ ("(^|\n)SHA256: " sha "(\n|$)") { print; exit }
    ' "${bundle}/Packages"
  )"
  local field_package field_version field_arch field_sha256
  field_package="$(awk -F': ' '$1 == "Package" { print $2; exit }' <<< "${stanza}")"
  field_sha256="$(awk -F': ' '$1 == "SHA256" { print $2; exit }' <<< "${stanza}")"
  field_version="$(awk -F': ' '$1 == "Version" { print $2; exit }' <<< "${stanza}")"
  field_arch="$(awk -F': ' '$1 == "Architecture" { print $2; exit }' <<< "${stanza}")"
  if [[ "${field_package}" != "${WARP_PACKAGE_NAME}" || "${field_arch}" != "${WARP_APT_ARCH}" || -z "${field_version}" ]]; then
    echo "Package SHA-256 is not listed for ${WARP_PACKAGE_NAME} ${WARP_APT_ARCH} in the signed index" >&2
    return 1
  fi
  if ! printf '%s  %s\n' "${field_sha256}" "${deb}" |
    sha256sum --check --strict --quiet -
  then
    echo "Package SHA-256 check failed" >&2
    return 1
  fi
  if [[ "$(dpkg-deb --field "${deb}" Package)" != "${WARP_PACKAGE_NAME}" ||
    "$(dpkg-deb --field "${deb}" Version)" != "${field_version}" ||
    "$(dpkg-deb --field "${deb}" Architecture)" != "${WARP_APT_ARCH}" ]]; then
    echo "Package control fields do not match the signed index" >&2
    return 1
  fi
  rm -rf -- "${work}"
  printf '%s\n' "${field_version}"
}

# Download the newest package from the official repository through an
# isolated apt configuration (signed-by the pinned keyring only) and stage it
# with its signed index as a bundle.
fetch_from_repository() {
  local bundle="$1" repo="${temp_dir}/repo"
  mkdir -p "${repo}/lists/partial" "${repo}/cache" "${repo}/sources.list.d" "${repo}/download"
  curl \
    --fail \
    --silent \
    --show-error \
    --location \
    --proto '=https' \
    --tlsv1.2 \
    --retry 3 \
    --retry-all-errors \
    --connect-timeout 15 \
    --max-time 60 \
    --output "${repo}/pubkey.gpg" \
    "${WARP_KEY_URL}"
  export_pinned_keyring "${repo}/pubkey.gpg" "${repo}/keyring.gpg"
  printf 'deb [arch=%s signed-by=%s] %s %s %s\n' \
    "${WARP_APT_ARCH}" "${repo}/keyring.gpg" "${WARP_APT_URL}" \
    "${WARP_APT_SUITE}" "${WARP_APT_COMPONENT}" > "${repo}/cloudflare-warp.list"
  chmod -R a+rX "${repo}"
  local apt_options=(
    -o "Dir::Etc::SourceList=${repo}/cloudflare-warp.list"
    -o "Dir::Etc::SourceParts=${repo}/sources.list.d"
    -o "Dir::State::Lists=${repo}/lists"
    -o "Dir::Cache=${repo}/cache"
    -o "Acquire::GzipIndexes=false"
    -o "Acquire::Languages=none"
    -o "Acquire::Retries=3"
    -o "APT::Get::List-Cleanup=false"
  )
  sudo apt-get "${apt_options[@]}" update
  (cd "${repo}/download" && sudo apt-get "${apt_options[@]}" download "${WARP_PACKAGE_NAME}")

  local in_release packages
  in_release="$(compgen -G "${repo}/lists/*_dists_${WARP_APT_SUITE}_InRelease" | head -n 1 || true)"
  packages="$(compgen -G "${repo}/lists/*_dists_${WARP_APT_SUITE}_${WARP_APT_COMPONENT}_binary-${WARP_APT_ARCH}_Packages" | head -n 1 || true)"
  if [[ -z "${in_release}" || -z "${packages}" ]]; then
    echo "Repository did not provide a signed InRelease index" >&2
    return 1
  fi
  mkdir -p "${bundle}"
  cp "${repo}/keyring.gpg" "${bundle}/keyring.gpg"
  cp "${in_release}" "${bundle}/InRelease"
  cp "${packages}" "${bundle}/Packages"
  cp "${repo}/download/"*.deb "${bundle}/"
  sudo chown -R "$(id -u):$(id -g)" "${bundle}"
}

package_source="repository"
fresh_bundle="${temp_dir}/fresh"
set +e
(
  set -Eeuo pipefail
  fetch_from_repository "${fresh_bundle}"
  verify_bundle "${fresh_bundle}" > "${fresh_bundle}/.version"
)
fetch_status=$?
set -e

if [[ "${fetch_status}" -eq 0 ]]; then
  bundle="${fresh_bundle}"
  package_version="$(cat "${bundle}/.version")"
  rm -f -- "${bundle}/.version"
  previous_sha256=""
  if compgen -G "${WARP_CACHE_DIR}/*.deb" >/dev/null; then
    previous_sha256="$(sha256sum "${WARP_CACHE_DIR}"/*.deb | awk 'NR == 1 { print $1 }')"
  fi
  rm -rf -- "${WARP_CACHE_DIR}"
  mkdir -p "${WARP_CACHE_DIR}"
  cp "${bundle}/keyring.gpg" "${bundle}/InRelease" "${bundle}/Packages" "${bundle}/"*.deb \
    "${WARP_CACHE_DIR}/"
  package_sha256="$(sha256sum "${WARP_CACHE_DIR}"/*.deb | awk 'NR == 1 { print $1 }')"
  if [[ -n "${GITHUB_OUTPUT:-}" && "${package_sha256}" != "${previous_sha256}" ]]; then
    echo "cache_key=cloudflare-warp-${WARP_APT_SUITE}-${WARP_APT_ARCH}-${package_sha256}" >> "${GITHUB_OUTPUT}"
  fi
else
  if [[ ! -d "${WARP_CACHE_DIR}" ]]; then
    echo "::error title=WARP package unavailable::Official WARP repository failed and no cached verified package exists." >&2
    exit 1
  fi
  echo "::warning title=WARP repository unavailable::Using the cached Cloudflare WARP package after signature verification." >&2
  package_source="cache"
  bundle="${temp_dir}/cached"
  cp -R "${WARP_CACHE_DIR}" "${bundle}"
  package_version="$(verify_bundle "${bundle}")"
fi

package_path="$(compgen -G "${bundle}/*.deb" | head -n 1)"
chmod a+r "${package_path}"
echo "Installing verified ${WARP_PACKAGE_NAME} ${package_version} from ${package_source}"

sudo env DEBIAN_FRONTEND=noninteractive NEEDRESTART_MODE=a \
  apt-get install --yes --no-install-recommends "${package_path}"
installed_version="$(dpkg-query -W -f='${Version}' "${WARP_PACKAGE_NAME}")"
if [[ "${installed_version}" != "${package_version}" ]]; then
  echo "Unexpected cloudflare-warp version: ${installed_version}" >&2
  exit 1
fi

# Check the actual verified binary before retrying any stateful operation. IPC
# waits are bounded by GNU timeout; this client has no --ipc-timeout option.
for command in 'registration new' 'tunnel protocol set' 'proxy port' 'mode'; do
  read -r -a command_args <<< "${command}"
  timeout --kill-after=2s 10s warp-cli --accept-tos --no-ansi \
    "${command_args[@]}" --help >/dev/null
done

# The GUI service is unnecessary on a headless runner.
systemctl --user disable --now warp-taskbar.service >/dev/null 2>&1 || true
sudo systemctl start warp-svc.service
service_ready=false
for _ in {1..30}; do
  if systemctl is-active --quiet warp-svc.service &&
    [[ -S /run/cloudflare-warp/warp_service ]]
  then
    service_ready=true
    break
  fi
  sleep 1
done
if [[ "${service_ready}" != "true" ]]; then
  echo "warp-svc did not become active" >&2
  exit 1
fi

# Registration is anonymous consumer registration. It creates an ephemeral
# device identity on the runner; no reusable WARP key or Cloudflare account
# credential is supplied by GitHub Actions.
registered=false
for _ in {1..3}; do
  if timeout --kill-after=5s 15s \
    warp-cli --accept-tos --no-ansi \
      registration show >/dev/null 2>&1
  then
    registered=true
    break
  fi
  if timeout --kill-after=5s 45s \
    warp-cli --accept-tos --no-ansi \
      registration new >/dev/null 2>&1
  then
    registered=true
    break
  fi
  sleep 2
done
if [[ "${registered}" != "true" ]]; then
  echo "WARP consumer registration failed" >&2
  exit 1
fi

timeout --kill-after=5s 15s \
  warp-cli --accept-tos --no-ansi \
    tunnel protocol set MASQUE >/dev/null
timeout --kill-after=5s 15s \
  warp-cli --accept-tos --no-ansi \
    proxy port 40000 >/dev/null
timeout --kill-after=5s 15s \
  warp-cli --accept-tos --no-ansi \
    mode proxy >/dev/null
timeout --kill-after=5s 30s \
  warp-cli --accept-tos --no-ansi connect >/dev/null

route_verified=false
for _ in {1..30}; do
  proxy_args=(--noproxy '' --proxy socks5h://127.0.0.1:40000)
  trace="$(
    curl \
      --fail \
      --silent \
      --show-error \
      --proto '=https' \
      --tlsv1.2 \
      --connect-timeout 5 \
      --max-time 10 \
      "${proxy_args[@]}" \
      "${WARP_TRACE_URL}" 2>/dev/null ||
      true
  )"
  warp_status="$(awk -F= '$1 == "warp" { print $2; exit }' <<<"${trace}")"
  if [[ "${warp_status}" == "on" || "${warp_status}" == "plus" ]]; then
    # Only the Cloudflare edge code (e.g. LAX), never the exit IP, so failures
    # can be compared by WARP exit location across runs.
    warp_colo="$(awk -F= '$1 == "colo" && $2 ~ /^[A-Z]{3}$/ { print $2; exit }' <<<"${trace}")"
    echo "WARP exit colo=${warp_colo:-unknown}"
    route_verified=true
    break
  fi
  sleep 2
done
if [[ "${route_verified}" != "true" ]]; then
  echo "WARP route verification failed" >&2
  exit 1
fi

echo "Official Cloudflare WARP ${WARP_ROUTE_MODE} route verified"
