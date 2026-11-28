#!/bin/bash
# devin-profile.sh — Devin CLI のアカウント（プロファイル）を選ぶ共通部品。source して使う。
#
# 複数の Devin アカウント（例: 会社用と副業用）を使い分けるための仕組み。
# プロファイルごとに次の2つを分ける:
#   - 設定:  $DEVIN_PROFILES_DIR/<name>/config.json（org_id・モデルなど。既定 ~/.config/devin/profiles）
#   - 認証:  XDG_DATA_HOME を $DEVIN_PROFILE_DATA_ROOT/<name> にする（既定 ~/.local/share/devin-profiles）。
#            devin は credentials.toml を $XDG_DATA_HOME/devin/ に置くため、ログインがプロファイルごとに分かれる
#
# 選び方（上から順に最初に決まったもの）:
#   1. 環境変数 DEVIN_PROFILE
#   2. リポジトリの .claude/devin-profile の1行目
#   3. $DEVIN_PROFILES_DIR/owners の「<GitHub の owner> <プロファイル名>」の行（git remote origin の owner で引く）
#
# $DEVIN_PROFILES_DIR が無い環境では従来どおり ~/.config/devin/config.json と既定の認証を使う。
# $DEVIN_PROFILES_DIR があるのにプロファイルを決められないときは失敗させる（別アカウントへ送るのを防ぐ）。

DEVIN_PROFILES_DIR="${DEVIN_PROFILES_DIR:-$HOME/.config/devin/profiles}"
DEVIN_PROFILE_DATA_ROOT="${DEVIN_PROFILE_DATA_ROOT:-$HOME/.local/share/devin-profiles}"

# origin の URL から GitHub の owner を取り出す（git@host:owner/repo.git / https://host/.../owner/repo(.git)）
devin_profile_remote_owner() {
  local url path
  url=$(git -C "$1" remote get-url origin 2>/dev/null) || return 0
  path=${url%.git}
  path=${path%/}
  case "$path" in
    *://*) path=${path#*://}; path=${path#*/} ;;
    *:*) path=${path#*:} ;;
  esac
  path=${path%/*}
  printf '%s\n' "${path##*/}"
}

# プロファイル名を標準出力に出す。決まらなければ何も出さない
devin_profile_resolve() {
  local dir=${1:-$PWD} root owner name
  if [ -n "${DEVIN_PROFILE:-}" ]; then
    printf '%s\n' "$DEVIN_PROFILE"
    return 0
  fi
  root=$(git -C "$dir" rev-parse --show-toplevel 2>/dev/null) || root=""
  if [ -n "$root" ] && [ -f "$root/.claude/devin-profile" ]; then
    name=$(head -n 1 "$root/.claude/devin-profile" | tr -d '[:space:]')
    [ -n "$name" ] && { printf '%s\n' "$name"; return 0; }
  fi
  if [ -n "$root" ] && [ -f "$DEVIN_PROFILES_DIR/owners" ]; then
    owner=$(devin_profile_remote_owner "$root")
    [ -n "$owner" ] || return 0
    awk -v o="$owner" '$0 !~ /^[[:space:]]*#/ && tolower($1) == tolower(o) { print $2; exit }' "$DEVIN_PROFILES_DIR/owners"
  fi
}

# プロファイルを適用する。
#   0: 適用した（または従来の単一アカウント構成）。DEVIN_PROFILE_NAME と DEVIN_PROFILE_CONFIG を設定する
#   3: プロファイル構成なのに、このリポジトリのプロファイルを決められない
#   4: 決まったプロファイル名が不正、またはそのディレクトリが無い（DEVIN_PROFILE_NAME に名前を入れる）
devin_profile_apply() {
  local name
  name=$(devin_profile_resolve "${1:-$PWD}")
  DEVIN_PROFILE_NAME=$name
  if [ -z "$name" ]; then
    [ -d "$DEVIN_PROFILES_DIR" ] && return 3
    DEVIN_PROFILE_CONFIG="$HOME/.config/devin/config.json"
    return 0
  fi
  case "$name" in
    *[!A-Za-z0-9_-]*) return 4 ;;
  esac
  [ -d "$DEVIN_PROFILES_DIR/$name" ] || return 4
  DEVIN_PROFILE_CONFIG="$DEVIN_PROFILES_DIR/$name/config.json"
  export XDG_DATA_HOME="$DEVIN_PROFILE_DATA_ROOT/$name"
  return 0
}

# 失敗理由を1行で返す（呼び出し側のエラー表示用）
devin_profile_error() {
  case "$1" in
    3) printf 'このリポジトリで使う Devin のプロファイルを決められない（DEVIN_PROFILE、リポジトリの .claude/devin-profile、%s/owners のどれかで指定する）\n' "$DEVIN_PROFILES_DIR" ;;
    4) printf "Devin のプロファイル '%s' が %s に無い\n" "$DEVIN_PROFILE_NAME" "$DEVIN_PROFILES_DIR" ;;
  esac
}
