#!/bin/bash
# us_incognito.sh start : connect the US VPN and bring a Chrome incognito window to the front
# us_incognito.sh stop  : disconnect the VPN, only if "start" connected it
VPN="Urban VPN Desktop"
FLAG="${TMPDIR:-/tmp}/seo-outline-vpn-started"
status() { scutil --nc status "$VPN" | head -1; }
country() {
  local c
  c=$(curl -s -m 8 https://www.cloudflare.com/cdn-cgi/trace | sed -n 's/^loc=//p')
  [ -n "$c" ] || c=$(curl -s -m 8 https://api.country.is/ | sed -n 's/.*"country":"\([A-Z]*\)".*/\1/p')
  echo "$c"
}
case "$1" in
  start)
    if [ "$(country)" != US ]; then
      if [ "$(status)" != Connected ]; then
        scutil --nc start "$VPN" && touch "$FLAG"
        for _ in $(seq 10); do sleep 2; [ "$(status)" = Connected ] && break; done
      fi
      c=$(country)
      if [ "$c" != US ]; then
        echo "FAIL: exit country is '${c:-unknown}', not US. Pick United States in the $VPN app."
        exit 1
      fi
    fi
    osascript <<'A' || exit 1
tell application "Google Chrome"
  set found to missing value
  repeat with x in windows
    if mode of x is "incognito" then set found to id of x
  end repeat
  if found is missing value then set found to id of (make new window with properties {mode:"incognito"})
  set index of window id found to 1
  activate
  delay 1
  return "OK: US, front window is " & (mode of front window)
end tell
A
    ;;
  stop)
    if [ -f "$FLAG" ]; then scutil --nc stop "$VPN"; rm -f "$FLAG"; echo "VPN disconnected"
    else echo "VPN was not started by this script, left as is"; fi ;;
  *) echo "usage: $0 start|stop"; exit 2 ;;
esac
