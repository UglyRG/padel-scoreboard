# Phone connection investigation · 18 December 2026

**Finding.** Home recovery worked in all nine trials. The saved PMF setting passed a subsequent phone browser trial with one station and one DHCP acknowledgement. Both phones connected during the temporary PMF comparison. In the first two monitored trials the Pi saw zero stations at every sampled instant in AP mode. The service logs showed no completed station connection and no DHCP discovery. A brief failed attempt could fall between samples. Starting dnsmasq alone does not demonstrate a phone lease.

## Pi inspection

| Component | Read-only observation |
| --- | --- |
| Board | Raspberry Pi Zero 2 W Rev 1.0, Raspbian 13 Trixie, armv7l |
| Kernel and driver | 6.18.65+rpt-rpi-v7, brcmfmac on SDIO, BCM43430/2 |
| Firmware | 9.88.4.121, FWID 01-545bd30a, board-specific 43430b0 link to brcmfmac43436-sdio.bin |
| Packages | firmware-brcm80211 1:20260519-1~bpo13+1+rpt4, NetworkManager 1.52.1-1+rpt4, wpasupplicant 2:2.10-24+rpt3+deb13u2 |
| Capabilities | AP, CCMP, AES-CMAC, SAE, PMF and WPA-PSK reported. Channel 6 listed at 20 dBm. |
| Home snapshot | Connected to home Wi-Fi, power saving on, throttling flags 0x0. This does not measure power during a trial. |

The local package index offered the installed versions for the kernel metapackage, Wi-Fi firmware, NetworkManager and wpasupplicant. No package index refresh or device change was performed.

## What the errors establish

The [Raspberry Pi kernel firmware interface](https://github.com/raspberrypi/linux/blob/rpi-6.18.y/drivers/net/wireless/broadcom/brcm80211/brcmfmac/fwil.c#L114-L120) maps multiple firmware errors to [EBADE, number 52](https://github.com/raspberrypi/linux/blob/rpi-6.18.y/include/uapi/asm-generic/errno.h#L29). The number alone cannot diagnose authentication. In the two trials after reboot, the startup messages involved [reading the firmware ARP table](https://github.com/raspberrypi/linux/blob/rpi-6.18.y/drivers/net/wireless/broadcom/brcm80211/brcmfmac/core.c#L958-L976). The [vendor information element errors](https://github.com/raspberrypi/linux/blob/rpi-6.18.y/drivers/net/wireless/broadcom/brcm80211/brcmfmac/cfg80211.c#L4797-L4800) occurred one second after hotspot shutdown in both trials. The completed key negotiations followed shutdown and correspond to the home connection. No failure code was tied to either phone.

The author of [Raspberry Pi firmware issue 59](https://github.com/RPi-Distro/firmware-nonfree/issues/59) narrowed the failure to a virtual AP interface with older firmware, after successful client association. The maintainer identified 9.88.4.121 as containing a related fix. This board already runs that build and uses primary wlan0. [Kernel issue 7634](https://github.com/raspberrypi/linux/issues/7634) concerns the Pi joining another network with a different chip revision. Neither report establishes the cause here. No firmware downgrade, package pin or driver parameter change is justified by these reports.

## WPA2 compatibility comparison

The [NetworkManager 1.52.1 source](https://github.com/NetworkManager/NetworkManager/blob/1.52.1/src/core/supplicant/nm-supplicant-config.c#L907-L945) permits WPA3 SAE alongside WPA2 PSK in AP mode when SAE, protected management frames (PMF) and management integrity protection are supported. The Pi advertises the relevant capabilities. The fifth trial changed cipher lists only. The sixth measured the unmodified baseline. A targeted CoreWLAN query returned a single channel 6 match with WPA2 Personal, WPA3 Personal and transition support. macOS redacted the returned name. No match was visible immediately before or after the baseline.

The seventh trial temporarily disabled PMF while retaining the court password, channel and cipher settings. The owner confirmed iPhone and Android joins, the console showed two simultaneous authorized stations and the Pi acknowledged two address requests. CoreWLAN reported WPA2 Personal, no WPA3 Personal and a positive transition flag. The raw authentication suite list was unavailable. The change worked in this trial but does not isolate a specific WPA3 or PMF defect.

Four possible password-mismatch notices also appeared. Their cause remains unknown. Confirm repeatability and sustained connectivity before acceptance. The trial reloaded the saved profile and left it unchanged. The owner subsequently approved disabling PMF for padel-court only. This reduces protection against forged disconnects. The Mac provisioning template now sets pmf=1, the [NetworkManager disabled value](https://networkmanager.pages.freedesktop.org/NetworkManager/NetworkManager/nm-settings-nmcli.html#nm-settings-nmcli.property.802-11-wireless-security.pmf), while retaining WPA2-Personal and CCMP.
