FROM ubuntu:22.04

ENV DEBIAN_FRONTEND=noninteractive \
    DISPLAY=:0 \
    HOME=/home/user \
    USER=user \
    QT_ACCESSIBILITY=1 \
    GTK_MODULES=gail:atk-bridge \
    GNOME_ACCESSIBILITY=1 \
    NO_AT_BRIDGE=0

RUN apt-get update && apt-get install -y --no-install-recommends \
    xvfb \
    xfce4 \
    xfce4-terminal \
    dbus-x11 \
    at-spi2-core \
    python3-pyatspi \
    libatk-adaptor \
    libatk-bridge2.0-0 \
    gnome-terminal \
    nautilus \
    wmctrl \
    xdotool \
    scrot \
    gnome-screenshot \
    socat \
    xdg-utils \
    libreoffice \
    python3 \
    python-is-python3 \
    python3-pip \
    python3-tk \
    python3-dev \
    libxfixes3 \
    libgl1 \
    libnss3-tools \
    psmisc \
    procps \
    sudo \
    wget \
    curl \
    ca-certificates \
    unzip \
    netcat-openbsd \
    imagemagick \
    && rm -rf /var/lib/apt/lists/*

# Install Google Chrome (amd64) so OSWorld tasks launching google-chrome work identically.
RUN wget -q -O /tmp/google-chrome.deb https://dl.google.com/linux/direct/google-chrome-stable_current_amd64.deb \
    && apt-get update \
    && apt-get install -y --no-install-recommends /tmp/google-chrome.deb \
    && rm -f /tmp/google-chrome.deb \
    && rm -rf /var/lib/apt/lists/*

# Wrapper ensures headless-safe flags, non-default user-data-dir (required for Chrome 136+ remote debugging),
# and consistent viewport when OSWorld invokes google-chrome.
RUN printf '%s\n' \
    '#!/usr/bin/env bash' \
    'EXTRA_ARGS=(--no-sandbox --disable-dev-shm-usage --disable-gpu --no-first-run --no-default-browser-check --force-renderer-accessibility --window-size=1280,720)' \
    'HAS_UDD=0' \
    'for a in "$@"; do [[ "$a" == --user-data-dir* ]] && HAS_UDD=1; done' \
    'if [ "$HAS_UDD" -eq 0 ]; then EXTRA_ARGS+=(--user-data-dir=/home/user/.config/chrome-osworld); fi' \
    'exec /usr/bin/google-chrome-stable "${EXTRA_ARGS[@]}" "$@"' \
    > /usr/local/bin/google-chrome \
    && chmod +x /usr/local/bin/google-chrome \
    && ln -sf /usr/local/bin/google-chrome /usr/local/bin/chromium

# Python dependencies required by OSWorld desktop_env/server/main.py
RUN pip3 install --no-cache-dir \
    flask==3.0.3 \
    pyautogui==0.9.54 \
    pillow==10.1.0 \
    lxml==5.3.0 \
    python3-xlib==0.15 \
    requests==2.32.3 \
    numpy==1.26.4 \
    psutil==6.1.0

# Create OSWorld's expected /home/user account (password: docker).
RUN useradd -m -u 1000 -s /bin/bash user \
    && echo "user:docker" | chpasswd \
    && usermod -aG sudo user \
    && echo "user ALL=(ALL) NOPASSWD:ALL" >> /etc/sudoers \
    && mkdir -p /home/user/Desktop /home/user/Documents /home/user/Downloads /home/user/Pictures /home/user/.config /home/user/.pki/nssdb \
    && certutil -N -d sql:/home/user/.pki/nssdb --empty-password \
    && chown -R user:user /home/user

COPY third_party/osworld/desktop_env/server /opt/osworld_server
COPY infra/osworld_desktop/entrypoint.sh /opt/entrypoint.sh
RUN apt-get update && apt-get install -y --no-install-recommends \
    shared-mime-info \
    file \
    libfile-mimeinfo-perl \
    desktop-file-utils \
    libglib2.0-bin \
    libreoffice-gtk3 \
    && update-mime-database /usr/share/mime \
    && update-desktop-database /usr/share/applications \
    && rm -rf /var/lib/apt/lists/* \
    && sed -i 's/\r$//' /opt/entrypoint.sh && chmod +x /opt/entrypoint.sh

RUN apt-get update && apt-get install -y --no-install-recommends \
    pulseaudio \
    pulseaudio-utils \
    jq \
    expect \
    && rm -rf /var/lib/apt/lists/*

USER user
WORKDIR /home/user
EXPOSE 5000 9222

ENTRYPOINT ["/opt/entrypoint.sh"]
