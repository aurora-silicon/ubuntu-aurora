#!/bin/bash
# SPDX-License-Identifier: MIT
current_theme() {
    if command -v plymouth-set-default-theme >/dev/null 2>&1; then
        plymouth-set-default-theme 2>/dev/null
    else
        local path
        path=$(update-alternatives --query default.plymouth 2>/dev/null | sed -n 's/^Value: //p')
        basename "${path:-none}" .plymouth
    fi
}
check() { [[ $(current_theme) == aurora ]]; }
depends() { echo plymouth; }
install() {
    inst_simple /usr/libexec/aurora-plymouth
    inst_multiple od tr cat mkdir mv
    inst_simple /usr/lib/systemd/system/plymouth-start.service.d/aurora-plymouth.conf
    inst_hook pre-trigger 01 "$moddir/prepare.sh"
}
