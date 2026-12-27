#!/usr/bin/env bash
set -euo pipefail

export DISPLAY=:0
export HOME=/home/user
export USER=user
export XAUTHORITY=/home/user/.Xauthority
export XDG_CURRENT_DESKTOP=XFCE
export QT_ACCESSIBILITY=1
export GTK_MODULES=gail:atk-bridge
export GNOME_ACCESSIBILITY=1
export NO_AT_BRIDGE=0

touch /home/user/.Xauthority
COOKIE="$(mcookie)"
xauth add :0 . "${COOKIE}" >/dev/null 2>&1 || true
xauth add "localhost:0" . "${COOKIE}" >/dev/null 2>&1 || true
xauth add "$(hostname)/unix:0" . "${COOKIE}" >/dev/null 2>&1 || true
mkdir -p /home/user/.config/chrome-osworld
if [ ! -e /home/user/.config/google-chrome ]; then
  ln -s /home/user/.config/chrome-osworld /home/user/.config/google-chrome
fi
mkdir -p /home/user/.config/libreoffice/4/user
cat <<'XCU' > /home/user/.config/libreoffice/4/user/registrymodifications.xcu
<?xml version="1.0" encoding="UTF-8"?>
<oor:items xmlns:oor="http://openoffice.org/2001/registry" xmlns:xs="http://www.w3.org/2001/XMLSchema" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">
<item oor:path="/org.openoffice.Office.Common/Misc"><prop oor:name="ShowTipOfTheDay" oor:op="fuse"><value>false</value></prop></item>
<item oor:path="/org.openoffice.Office.Common/Misc"><prop oor:name="FirstRun" oor:op="fuse"><value>false</value></prop></item>
</oor:items>
XCU

# Optional mitmproxy CA trust injection when mounted read-only into /tmp/mitmproxy-ca.crt
if [ -f /tmp/mitmproxy-ca.crt ]; then
  sudo cp /tmp/mitmproxy-ca.crt /usr/local/share/ca-certificates/mitmproxy.crt || true
  sudo update-ca-certificates >/dev/null 2>&1 || true
  if [ -d /home/user/.pki/nssdb ]; then
    certutil -A -n "mitmproxy" -t "C,," -i /tmp/mitmproxy-ca.crt -d sql:/home/user/.pki/nssdb >/dev/null 2>&1 || true
  fi
fi

# Start D-Bus session at standard /run/user/1000/bus for AT-SPI, xdg-open & desktop apps
sudo mkdir -p /run/user/1000
sudo chown user:user /run/user/1000
chmod 700 /run/user/1000
export XDG_RUNTIME_DIR=/run/user/1000
export DBUS_SESSION_BUS_ADDRESS="unix:path=/run/user/1000/bus"
rm -f /run/user/1000/bus
dbus-daemon --session --address="${DBUS_SESSION_BUS_ADDRESS}" --fork --nopidfile >/dev/null 2>&1 || true

# Clean stale X locks if container is restarted
rm -f /tmp/.X0-lock /tmp/.X11-unix/X0 || true

# Start Xvfb 1280x720 desktop
Xvfb :0 -screen 0 1280x720x24 -ac +extension GLX +render -noreset >/tmp/xvfb.log 2>&1 &
for _ in $(seq 1 50); do
  if [ -S /tmp/.X11-unix/X0 ]; then
    break
  fi
  sleep 0.1
done

mkdir -p /home/user/.config/xfce4/xfconf/xfce-perchannel-xml
cat <<'XML' > /home/user/.config/xfce4/xfconf/xfce-perchannel-xml/xfce4-keyboard-shortcuts.xml
<?xml version="1.0" encoding="UTF-8"?>
<channel name="xfce4-keyboard-shortcuts" version="1.0">
  <property name="commands" type="empty">
    <property name="custom" type="empty">
      <property name="&lt;Primary&gt;&lt;Alt&gt;t" type="string" value="xfce4-terminal"/>
    </property>
  </property>
</channel>
XML

# Enable AT-SPI & launch lightweight XFCE window manager + settings + AT-SPI bus
gsettings set org.gnome.desktop.interface toolkit-accessibility true >/dev/null 2>&1 || true
/usr/libexec/at-spi-bus-launcher --launch-immediately >/tmp/atspi_launcher.log 2>&1 &
sleep 0.3
/usr/libexec/at-spi2-registryd >/tmp/atspi_registry.log 2>&1 &
xfsettingsd --daemon >/tmp/xfsettingsd.log 2>&1 &
xfwm4 --compositor=off >/tmp/xfwm4.log 2>&1 &
sleep 0.4
xfdesktop >/tmp/xfdesktop.log 2>&1 &
nautilus --gapplication-service >/tmp/nautilus.log 2>&1 &

# Wait briefly for WM + AT-SPI readiness before exposing Flask port 5000
sleep 0.8

cd /home/user
PYTHONPATH=/opt/osworld_server exec python3 /opt/osworld_server/main.py
