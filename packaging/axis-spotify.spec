Name: axis-spotify
Version: 1.0.2
Release: 1
Summary: Spotify na AXIS cez MP3 alebo VAPIX
License: LicenseRef-Proprietary
BuildArch: noarch
Source0: axis.py
Source1: radio.py
Source2: volume.py
Source3: lease.py
Source4: axis-spotify.desktop
Source5: autoplay.py
Requires: python313, python313-requests, python313-gobject, python313-gobject-Gdk, typelib-1_0-Gtk-3_0
Requires: zenity, pulseaudio-utils, google-chrome-stable, ffmpeg-7, pkexec, iproute2, firewalld

%description
Desktop audio bridge for AXIS speakers on openSUSE Leap 16.1.

%install
install -d %{buildroot}/usr/share/axis-spotify %{buildroot}/usr/bin
install -m644 %{SOURCE0} %{SOURCE1} %{SOURCE2} %{SOURCE3} %{SOURCE5} %{buildroot}/usr/share/axis-spotify/
install -Dm644 %{SOURCE4} %{buildroot}/usr/share/applications/axis-spotify.desktop
echo '#!/bin/sh' > %{buildroot}/usr/bin/axis-spotify
echo 'exec /usr/bin/python3 -Es /usr/share/axis-spotify/axis.py' >> %{buildroot}/usr/bin/axis-spotify
chmod 755 %{buildroot}/usr/bin/axis-spotify

%files
%defattr(-,root,root,-)
/usr/bin/axis-spotify
/usr/share/axis-spotify
/usr/share/applications/axis-spotify.desktop
