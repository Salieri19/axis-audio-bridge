# Axis Audio Bridge to Spotify 

Play browser audio on a compatible AXIS speaker. Tested on openSUSE Leap 16.1 with the AXIS C1004-E. Independent project, unaffiliated with AXIS or Spotify.

## Slovensky

Spustite `python3 axis.py`. Zadajte IPv4 adresu a údaje reproduktora. Pri prvom pripojení porovnajte odtlačok certifikátu s tým v prehliadači. Zvoľte MP3 a v AXIS Audio Playeri uložte zobrazenú adresu ako samostatné rádio. Povoľte dočasnú výnimku a spustite Spotify v osobitnom okne Chrome. Ak sa zmení IP počítača, aktualizujte adresu rádia.

Stream používa nešifrované HTTP na porte TCP 8095. Používajte ho iba v dôveryhodnej sieti. Zmena výstupnej hlasitosti zostane uložená v reproduktore.

## English

Install the dependencies listed in `packaging/axis-spotify.spec`, including Google Chrome and FFmpeg with libmp3lame. Run `python3 axis.py`. Enter the speaker IPv4 address and credentials, verify its certificate fingerprint and select MP3. Save the displayed URL as a radio station in AXIS Audio Player once. Allow the temporary firewall rule and play Spotify in the dedicated Chrome window. Update the station URL if the computer IP changes.

Use only on a trusted LAN. The stream is unencrypted HTTP on TCP 8095. Speaker gain changes persist. Direct VAPIX output is also available on Linux.

Windows 11 beta is untested and captures all applications on the selected output. See [Windows instructions](win/Navod.txt).

## Downloads / Na stiahnutie

- [openSUSE Leap 16.1 RPM](downloads/axis-spotify-1.0.2-1.noarch.rpm)
- [Source RPM](downloads/axis-spotify-1.0.2-1.src.rpm)
- [Windows 11 beta ZIP](downloads/AxisSpotify-Windows11-beta.zip)
- [SHA-256](downloads/SHA256SUMS)

The RPM is unsigned. The Windows beta requires Python 3.12 x64.
