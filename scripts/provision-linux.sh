#!/usr/bin/env bash
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  echo "Run this script with sudo/root privileges." >&2
  exit 1
fi

project_root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
app_group="ecom-app"
app_user="ecomsvc"
install_dir="/opt/kijani-store"
log_dir="/var/log/kijani-store"

getent group "${app_group}" >/dev/null || groupadd --system "${app_group}"
id -u "${app_user}" >/dev/null 2>&1 || \
  useradd --system --gid "${app_group}" --home-dir /nonexistent \
    --shell /usr/sbin/nologin "${app_user}"

install -d -o root -g "${app_group}" -m 0750 "${install_dir}"
install -d -o root -g "${app_group}" -m 0750 \
  "${install_dir}/app" "${install_dir}/web/assets"
install -d -o "${app_user}" -g "${app_group}" -m 0750 "${log_dir}"
install -d -o "${app_user}" -g "${app_group}" -m 0750 /var/lib/kijani-store
install -o root -g "${app_group}" -m 0640 \
  "${project_root}/app/main.py" "${install_dir}/app/main.py"
install -o root -g "${app_group}" -m 0640 \
  "${project_root}/web/index.html" "${install_dir}/web/index.html"
install -o root -g "${app_group}" -m 0640 \
  "${project_root}/web/assets/styles.css" "${install_dir}/web/assets/styles.css"
install -o root -g "${app_group}" -m 0640 \
  "${project_root}/web/assets/app.js" "${install_dir}/web/assets/app.js"

cat >/etc/systemd/system/kijani-store.service <<EOF
[Unit]
Description=Kijani Market Store API
After=network.target

[Service]
Type=simple
User=${app_user}
Group=${app_group}
WorkingDirectory=${install_dir}
Environment=APP_NAME=kijani-store-api
Environment=HOST=0.0.0.0
Environment=PORT=8080
Environment=PYTHONDONTWRITEBYTECODE=1
Environment=DATABASE_PATH=/var/lib/kijani-store/store.sqlite3
UMask=0077
ExecStart=/usr/bin/python3 ${install_dir}/app/main.py
Restart=on-failure
RestartSec=3
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=${log_dir} /var/lib/kijani-store

[Install]
WantedBy=multi-user.target
EOF

systemctl daemon-reload
systemctl enable --now kijani-store.service
systemctl restart kijani-store.service
systemctl --no-pager --full status kijani-store.service
