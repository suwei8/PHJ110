#!/usr/bin/env bash
# Aliyun (alidns) DDNS updater — PHJ110 / Termux edition.
# Adapted from /root/Aliyun-DDNS-update-linux.sh on CN-玩客云.
#
# Unlike the OneCloud original this box has no `ip` command and /proc/net is
# restricted, so the record value comes from the *egress* address seen by an
# external service (mobile data has no NAT66, so egress IPv6 == an interface
# address and inbound connections to it reach the device).
#
# Policy: if a non-loopback interface carries a publicly routable IPv4 the
# record is A (IPv4 preferred); otherwise it is AAAA from the egress IPv6.
# Credentials live in $ALIYUN_ENV_FILE (0600) — never in argv or the log.
set -euo pipefail

ALIYUN_ENV_FILE="${ALIYUN_ENV_FILE:-$HOME/ddns/aliyun.env}"
API_URL="https://alidns.aliyuncs.com/"
domain="13982.com"
ttl="600"
subdomains=("phj110")

ts() { date -u '+%Y-%m-%dT%H:%M:%SZ'; }
log() { printf '%s %s\n' "$(ts)" "$*"; }
die() { printf '%s FATAL: %s\n' "$(ts)" "$*" >&2; exit 1; }

CURL_CFG=""
cleanup() { [[ -n "$CURL_CFG" ]] && rm -f "$CURL_CFG"; }
trap cleanup EXIT

urlencode() {
  local out=""
  while IFS= read -r -n1 c; do
    case $c in
    [a-zA-Z0-9._-]) out+="$c" ;;
    *) out+=$(printf '%%%02X' "'$c") ;;
    esac
  done
  echo -n "$out"
}
enc() { echo -n "$1" | urlencode; }

load_creds() {
  [[ -f "$ALIYUN_ENV_FILE" ]] || die "credential file missing: $ALIYUN_ENV_FILE"
  [[ -r "$ALIYUN_ENV_FILE" ]] || die "credential file not readable: $ALIYUN_ENV_FILE"
  local perm
  perm=$(stat -c '%a' "$ALIYUN_ENV_FILE")
  [[ "$perm" == "600" || "$perm" == "400" ]] \
    || die "insecure permissions ($perm) on $ALIYUN_ENV_FILE; run: chmod 600 $ALIYUN_ENV_FILE"
  # Read only the two known lines; the file is never sourced, so it cannot execute code.
  aliddns_ak=$(sed -n 's/^[[:space:]]*ALIDNS_AK=//p' "$ALIYUN_ENV_FILE" | head -n 1 | tr -d '\r"')
  aliddns_sk=$(sed -n 's/^[[:space:]]*ALIDNS_SK=//p' "$ALIYUN_ENV_FILE" | head -n 1 | tr -d '\r"')
  [[ -n "${aliddns_ak:-}" && -n "${aliddns_sk:-}" ]] || die "ALIDNS_AK/ALIDNS_SK empty in $ALIYUN_ENV_FILE"
  CURL_CFG=$(mktemp) || die "mktemp failed"
  chmod 600 "$CURL_CFG"
}

# HMAC-SHA1 over stdin. The secret is opened by python from the credential file itself,
# so it never reaches an argv that other processes could read.
SIGN_PY='import base64,hashlib,hmac,re,sys
sk = ""
with open(sys.argv[1], encoding="utf-8") as fh:
    for line in fh:
        m = re.match(r"\s*ALIDNS_SK\s*=\s*(.*)", line)
        if m:
            sk = m.group(1).strip().strip(chr(34))
            break
key = (sk + "&").encode()
msg = sys.stdin.buffer.read()
print(base64.b64encode(hmac.new(key, msg, hashlib.sha1).digest()).decode())'

sign() { python3 -c "$SIGN_PY" "$ALIYUN_ENV_FILE"; }

send_request() {
  # send_request ACTION PARAMS ; PARAMS are the action-specific fields, any order.
  local raw="AccessKeyId=$aliddns_ak&Action=$1&Format=json&$2&Version=2015-01-09"
  local args hash
  args=$(printf '%s' "$raw" | tr '&' '\n' | LC_ALL=C sort | paste -sd '&' -)
  hash=$(printf "GET&%%2F&%s" "$(enc "$args")" | sign)
  printf 'url = "%s?%s&Signature=%s"\n' "$API_URL" "$args" "$(enc "$hash")" >"$CURL_CFG"
  curl -sS --proto '=https' -m 20 --retry 2 --retry-delay 2 --config "$CURL_CFG" || true
}

api_field() { grep -Eo "\"$2\":\"[^\"]*\"" <<<"$1" | head -n 1 | cut -d'"' -f4 || true; }

resp_ok() { grep -q '"RequestId"' <<<"$1" && [[ -z "$(api_field "$1" Code)" ]]; }
resp_problem() {
  local body="$1"
  local code
  code=$(api_field "$body" Code)
  if [[ -z "$code" && "$body" != *'"RequestId"'* ]]; then
    printf 'no valid API reply (transport failure?)'
  elif [[ -z "$code" ]]; then
    printf 'unexpected reply: %.120s' "$body"
  else
    printf 'API error: %s — %s' "$code" "$(api_field "$body" Message)"
  fi | sed -E 's/AccessKeyId(%3D|=)[A-Za-z0-9]+/AccessKeyId\1****/g'
}

is_public_v4() {
  # publicly routable IPv4 (not loopback/private/CGNAT/link-local)
  case "$1" in
    ""|10.*|127.*|169.254.*|192.168.*|0.*|224.*) return 1 ;;
    172.*)
      local b="${1#172.}"; b="${b%%.*}"
      [[ "$b" =~ ^[0-9]+$ ]] && (( b >= 16 && b <= 31 )) && return 1 ;;
    100.*)
      local b="${1#100.}"; b="${b%%.*}"
      [[ "$b" =~ ^[0-9]+$ ]] && (( b >= 64 && b <= 127 )) && return 1 ;;
  esac
  return 0
}

# --- pick record type + value -------------------------------------------------
local_v4=$(ifconfig 2>/dev/null | awk '/inet / && $2 !~ /^127\./ {print $2; exit}' || true)
if is_public_v4 "${local_v4:-}"; then
  rrtype="A"
  ip=$(curl -4 -sS -m 10 https://api.ipify.org || curl -4 -sS -m 10 https://ifconfig.me || true)
  [[ -n "$ip" ]] || die "public IPv4 on interface ($local_v4) but egress IPv4 lookup failed"
else
  rrtype="AAAA"
  ip=$(curl -6 -sS -m 10 https://api6.ipify.org || curl -6 -sS -m 10 https://ifconfig.co || curl -6 -sS -m 10 https://ifconfig.me || true)
  [[ -n "$ip" ]] || die "no usable IPv6 egress (local_v4=${local_v4:-none} is not public)"
fi
[[ "$ip" =~ ^[0-9a-fA-F:.]+$ ]] || die "unexpected egress address: $ip"

load_creds
log "egress $rrtype=$ip (local_v4=${local_v4:-none}, domain=$domain)"

rc=0
for name in "${subdomains[@]}"; do
  full_name="$name.$domain"
  stamp=$(date -u "+%Y-%m-%dT%H%%3A%M%%3A%SZ")
  nonce="$stamp-$$-$RANDOM"
  describe_resp=$(send_request "DescribeSubDomainRecords" "SignatureMethod=HMAC-SHA1&SignatureNonce=$nonce&SignatureVersion=1.0&SubDomain=$full_name&Timestamp=$stamp&Type=$rrtype")
  if ! resp_ok "$describe_resp"; then
    log "[$full_name] query failed: $(resp_problem "$describe_resp")"
    rc=1
    continue
  fi
  record_id=$(grep -Eo '"RecordId":"[0-9]+"' <<<"$describe_resp" | head -n1 | cut -d':' -f2 | tr -d '"' || true)
  current_ip=$(grep -Eo '"Value":"[^"]+"' <<<"$describe_resp" | head -n1 | cut -d':' -f2- | tr -d '"' || true)

  log "INFO: $full_name $rrtype current_api_dns=${current_ip:-<none>} egress=$ip"

  if [[ -n "${current_ip:-}" && "$ip" == "$current_ip" ]]; then
    log "OK: [$full_name] $rrtype unchanged"
    continue
  fi

  stamp=$(date -u "+%Y-%m-%dT%H%%3A%M%%3A%SZ")
  nonce="$stamp-$$-$RANDOM"
  if [[ -z "${record_id:-}" ]]; then
    add_resp=$(send_request "AddDomainRecord" "DomainName=$domain&RR=$name&SignatureMethod=HMAC-SHA1&SignatureNonce=$nonce&SignatureVersion=1.0&TTL=$ttl&Timestamp=$stamp&Type=$rrtype&Value=$(enc "$ip")")
    if ! resp_ok "$add_resp"; then
      log "ADD failed: $(resp_problem "$add_resp")"
      rc=1
    else
      log "ADD: [$full_name] $rrtype record_id=$(api_field "$add_resp" RecordId) ip=$ip"
    fi
  else
    stamp=$(date -u "+%Y-%m-%dT%H%%3A%M%%3A%SZ")
    nonce="$stamp-$$-$RANDOM"
    update_resp=$(send_request "UpdateDomainRecord" "RR=$name&RecordId=$record_id&SignatureMethod=HMAC-SHA1&SignatureNonce=$nonce&SignatureVersion=1.0&TTL=$ttl&Timestamp=$stamp&Type=$rrtype&Value=$(enc "$ip")")
    if ! resp_ok "$update_resp"; then
      log "UPDATE failed: $(resp_problem "$update_resp")"
      rc=1
    else
      log "UPDATE: [$full_name] $rrtype record_id=$record_id ip=$ip"
    fi
  fi
done

exit "$rc"
