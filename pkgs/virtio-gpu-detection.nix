# Detect UTM/virtio GPUs while distinguishing real hardware GPUs.
pkgs: ''
  virtio_gpu=0
  hardware_gpu=0
  for device in /sys/class/drm/card[0-9]*/device; do
    [ -e "$device" ] || continue
    vendor=
    if [ -r "$device/vendor" ]; then
      IFS= read -r vendor < "$device/vendor" || true
    fi
    driver=
    if [ -L "$device/driver" ]; then
      driver=$(${pkgs.coreutils}/bin/readlink -f "$device/driver")
      driver=''${driver##*/}
    fi
    if [ "$vendor" = "0x1af4" ] || [ "$driver" = "virtio-pci" ] || [ "$driver" = "virtio_gpu" ]; then
      virtio_gpu=1
    elif [ -n "$vendor" ]; then
      hardware_gpu=1
    fi
  done
''
