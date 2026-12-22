#!/bin/bash
# aurora-boot's upgrade from an earlier image, against Ubuntu's real packages
# and a running systemd: units come back, the owner's choices and policy-rc.d
# hold, and a service installed afterwards stays on.
#
#   tests/unit-upgrade-container.sh [aurora-boot directory]
#
# Not part of scripts/test: it needs Docker and a privileged container.
set -euo pipefail
root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
boot=$(realpath "${1:-$root/packages/aurora-boot}")
name=aurora-unit-upgrade-$$
trap 'docker exec "$name" umount /boot >/dev/null 2>&1; docker rm -f "$name" >/dev/null 2>&1 || true' EXIT
docker run -d --name "$name" --privileged --cgroupns=private --tmpfs /run ${DOCKER_ARGS:-} \
  -v "$boot:/boot-package:ro" ubuntu:26.04 sh -c '
  apt-get update -qq
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends systemd systemd-sysv dbus >/dev/null 2>&1
  rm -f /usr/sbin/policy-rc.d; mkdir -p /var/log/journal; exec /lib/systemd/systemd' >/dev/null
for _ in $(seq 100); do
  state=$(docker exec "$name" systemctl is-system-running 2>/dev/null || true)
  [[ $state == running || $state == degraded ]] && break; sleep 3
done
docker exec -i "$name" bash -s <<'IN'
set -u
export DEBIAN_FRONTEND=noninteractive
# Nothing may start while the packages install: in a privileged container
# console-setup would set the keymap and font of the host's console.
printf '#!/bin/sh\nexit 101\n' > /usr/sbin/policy-rc.d; chmod 755 /usr/sbin/policy-rc.d
apt-get install -y -qq --no-install-recommends grub2-common console-setup keyboard-configuration ssl-cert \
  man-db systemd-oomd anacron >/dev/null 2>&1 || { echo 'setup failed'; exit 2; }
units="grub2-common.service grub-initrd-fallback.service keyboard-setup.service console-setup.service
  setvtrgb.service ssl-cert.service man-db.timer systemd-oomd.socket systemd-oomd.service anacron.service anacron.timer"
# grub-editenv needs a real file system under /boot, as on a Mac.
truncate -s 32M /boot.img; mkfs.ext4 -q /boot.img; mount -o loop /boot.img /boot || { echo 'setup failed'; exit 2; }
mkdir -p /etc/systemd/system/ssh.service.d /boot/grub
touch /etc/systemd/system/ssh.service.d/10-aurora-host-keys.conf /boot/grub/grub.cfg
printf 'exit 0\n' > /usr/sbin/update-grub; chmod 755 /usr/sbin/update-grub
failed=0
image() {                       # the state an earlier image left
  rm -rf /usr/sbin/policy-rc.d /etc/systemd/system-preset
  systemctl unmask --quiet $units; systemctl disable --quiet $units 2>/dev/null; systemctl stop $units 2>/dev/null
  systemctl reset-failed
  for _ in 1 2; do journalctl --quiet --rotate; journalctl --quiet --vacuum-time=1s >/dev/null 2>&1; sleep 2; done
  rm -f /usr/lib/systemd/system-preset/*aurora*
  cp /boot-package/preset/*.preset /usr/lib/systemd/system-preset/
  # What GRUB does on every start.
  rm -f /boot/grub/grubenv; grub-editenv /boot/grub/grubenv set recordfail=1
  grub-editenv /boot/grub/grubenv list | grep -q recordfail=1 || { echo 'setup failed'; exit 2; }
}
upgrade() { sh /boot-package/debian/aurora-boot.postinst configure "$1" >/tmp/log 2>&1 || { echo 'postinst failed'; cat /tmp/log; failed=1; }; }
expect() {                      # what expected actual
  if [[ $2 == "$3" ]]; then echo "ok    $1: $3"; else echo "FAIL  $1: $3, expected $2"; failed=1; fi
}
on() { systemctl is-enabled "$1" 2>/dev/null; }

image; upgrade 20261018.13
for u in grub2-common.service grub-initrd-fallback.service keyboard-setup.service console-setup.service ssl-cert.service; do
  expect "Beta 3 image, $u" enabled "$(on $u)"; done
expect 'GRUB waits 30 s at the next start' no "$(grub-editenv /boot/grub/grubenv list | grep -q recordfail=1 && echo yes || echo no)"
expect 'console units wait for the next start' inactive "$(systemctl is-active keyboard-setup.service)"
expect 'Beta 3 image had it on, somebody turned it off: man-db.timer' disabled "$(on man-db.timer)"

image; upgrade 20261018.12
for u in man-db.timer systemd-oomd.socket anacron.timer; do expect "earlier image, $u" enabled "$(on $u)"; done
expect 'man-db.timer runs' active "$(systemctl is-active man-db.timer)"

image; systemctl enable --quiet --now man-db.timer; systemctl disable --quiet --now man-db.timer; journalctl --sync; upgrade 20261018.12
expect 'turned on, then off again: man-db.timer' disabled "$(on man-db.timer)"

image; printf '#!/bin/sh\nexit 101\n' > /usr/sbin/policy-rc.d; chmod 755 /usr/sbin/policy-rc.d; upgrade 20261018.12
expect 'policy-rc.d denies starts, still enabled' enabled "$(on man-db.timer)"
expect 'policy-rc.d denies starts' inactive "$(systemctl is-active man-db.timer)"

image; upgrade 20261018.13
apt-get install -y -qq --no-install-recommends nginx-light >/dev/null 2>&1
expect 'nginx installed after the upgrade' enabled "$(on nginx.service)"
exit $failed
IN
