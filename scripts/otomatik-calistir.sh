#!/bin/bash
# Pilmatik gözetimsiz çalıştırıcı.
# Cron her 30 dakikada bir çağırır. Claude oturumu çalışmıyorsa (kullanım limiti
# dolup kesildiyse ya da çöktüyse) docs/agents/uygulama-prompt.md ile yeniden başlatır.
# Oturum işi bitirince ~/.local/state/pilmatik-run/DONE koyar; bu betik DONE'ı
# görünce ya da süre sınırı dolunca kendi cron satırını siler.
#
# Kurulum:   scripts/otomatik-calistir.sh --kur
# Kaldırma:  scripts/otomatik-calistir.sh --kaldir
# Durum:     tail -f ~/.local/state/pilmatik-run/runner.log
set -u

REPO="/Volumes/ssd/upwork/pilmatik"
PROMPT="$REPO/docs/agents/uygulama-prompt.md"
STATE="$HOME/.local/state/pilmatik-run"
CLAUDE_BIN="/opt/Homebrew/bin/claude"
MAX_GUN=4                         # ilk başlatmadan bu kadar gün sonra vazgeç
CRON_SATIRI="*/30 * * * * $REPO/scripts/otomatik-calistir.sh >/dev/null 2>&1"

export PATH="/opt/Homebrew/bin:/usr/local/bin:/usr/bin:/bin:$HOME/.local/bin"
mkdir -p "$STATE"

log() { echo "$(date '+%F %T') $*" >> "$STATE/runner.log"; }
cron_kaldir() { crontab -l 2>/dev/null | grep -v 'otomatik-calistir.sh' | crontab -; }

case "${1:-}" in
  --kur)
    ( crontab -l 2>/dev/null | grep -v 'otomatik-calistir.sh'; echo "$CRON_SATIRI" ) | crontab -
    echo "Cron kuruldu: $CRON_SATIRI"; log "cron kuruldu"; exit 0 ;;
  --kaldir)
    cron_kaldir; echo "Cron kaldırıldı."; log "cron elle kaldırıldı"; exit 0 ;;
esac

# Cron'da macOS anahtar zinciri erişilemeyebilir: varsa dosyadaki token'ları kullan.
#   claude setup-token  →  çıktıyı ~/.config/pilmatik-run/claude-token dosyasına yaz (chmod 600)
#   gh auth token       →  çıktıyı ~/.config/pilmatik-run/gh-token dosyasına yaz (chmod 600)
[ -r "$HOME/.config/pilmatik-run/claude-token" ] && export CLAUDE_CODE_OAUTH_TOKEN="$(cat "$HOME/.config/pilmatik-run/claude-token")"
[ -r "$HOME/.config/pilmatik-run/gh-token" ] && export GH_TOKEN="$(cat "$HOME/.config/pilmatik-run/gh-token")"

if [ -f "$STATE/DONE" ]; then
  log "DONE bulundu, cron kaldırılıyor"; cron_kaldir; exit 0
fi

if [ -f "$STATE/pid" ] && kill -0 "$(cat "$STATE/pid")" 2>/dev/null; then
  exit 0   # oturum hâlâ çalışıyor
fi

simdi=$(date +%s)
[ -f "$STATE/ilk" ] || echo "$simdi" > "$STATE/ilk"
if [ $(( simdi - $(cat "$STATE/ilk") )) -gt $(( MAX_GUN * 86400 )) ]; then
  log "$MAX_GUN gün doldu, DONE yok; cron kaldırılıyor"; cron_kaldir; exit 0
fi

if ! cd "$REPO" 2>/dev/null; then
  log "repo erişilemedi (disk takılı mı? cron'a Tam Disk Erişimi verildi mi?)"; exit 1
fi

n=$(( $(cat "$STATE/sayac" 2>/dev/null || echo 0) + 1 ))
echo "$n" > "$STATE/sayac"
log "oturum #$n başlıyor"
nohup "$CLAUDE_BIN" -p --dangerously-skip-permissions < "$PROMPT" >> "$STATE/oturum-$n.log" 2>&1 &
echo $! > "$STATE/pid"
