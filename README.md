DM vincityverdict on Discord for suggestions/feedback
I just started coding 2 months ago :)

# HUMANITYOS 1.0


HUMANITYOS is a Python-powered desktop environment that runs as a normal
application on Windows. It provides its own desktop, Start launcher, taskbar,
movable application windows, local profiles, and built-in tools. Windows
continues to provide the kernel, drivers, login, networking, and permissions;
HUMANITYOS is not a bootable operating system or a replacement for Windows.


## Run it


Use Python 3.10 or later on Windows. From the project folder:


```powershell
python -m pip install -r requirements.txt
python main.py
```


On first launch, create a HUMANITYOS profile with a password of at least eight
characters. More local profiles can be created from **System Settings →
Profiles**. Passwords are stored as salted PBKDF2-HMAC-SHA256 hashes in the
HUMANITYOS database. These profiles only protect HUMANITYOS app sessions; they
are not Windows accounts and do not encrypt files.


## Desktop and included apps


The desktop uses a restrained slate theme, a searchable Start panel,
quick-launch shortcuts, a taskbar, notifications, network status, and a clock
calendar. Application windows can be moved, resized, minimized, maximized,
restored, snapped to the desktop edges, and switched from the taskbar.
The desktop UI uses a restrained slate palette and includes a firmware-inspired
startup screen. Press **F2** on that screen for its simulated setup view or
**Esc** to continue. This is part of HUMANITYOS only; it does not access or
change the PC's actual BIOS/UEFI settings.


Included applications: HUMANITY Explorer, HUMANITY Browser, HUMANITY Terminal,
Task Manager, System Settings, Text Editor, Calculator, Calendar, Clock,
Screenshot & Annotator, Image Viewer, Archive Manager, System Information, Network
Manager, Storage Analysis, System Logs, Windows Device Manager, Windows
Security, Control Panel, Media Player, My Library, To-do List, Paint Studio,
Sticky Notes, Unit Converter, Music Player, and HUMANITY Store. Network Manager
reports adapter state and interface traffic and can run a DNS lookup. The Clock
includes an in-session countdown and alarm; alarms run only while HUMANITYOS is
open. Device Manager, Windows Security, and Control Panel launch the
corresponding Windows tools using the current account's normal permissions.
Taskbar pins and keyboard shortcuts are configurable per profile in System
Settings. Virtual desktop count and app preferences are stored per profile.
My Library copies selected files and folders to a per-profile HUMANITYOS
library without moving or changing the originals. Its My Games tab saves
shortcuts to existing `.exe` game launchers or Windows `.lnk` shortcuts; it
does not copy large game installations. Files can also be dropped onto the
Library or desktop to import them. Library previews supported image and text
files and can launch an item with a selected Windows application. Game
categories, optional cover images, and last-played times are saved per profile.
To-do items and Sticky Notes are saved per profile, Paint Studio can save
drawings as PNG files, and Music Player plays selected local audio files.


The Start panel remembers recently opened apps. HUMANITYOS saves the active
virtual desktop and open application windows when the session closes, then
restores enabled apps and their window positions at the next launch. Widgets
show local system metrics and upcoming HUMANITYOS calendar events. Weather is
off until a city is configured in System Settings; when enabled, the city name
is sent to Open-Meteo for a forecast, without requesting precise location.
System Settings can export/import preferences as JSON. These backups do not
include password hashes, browser history, notes, files, or other personal
content; the manually entered weather city is included.


HUMANITYOS Terminal provides PowerShell and Command Prompt tabs, split panes,
command history, output search, copy/paste, and font zoom. HUMANITYOS commands
such as `open <app>`, `apps`, and `profile` are available alongside the native
shell commands. Windows supplies the command and scripting capabilities; this
is not a separate implementation of every Windows Terminal feature. Commands
run as the signed-in Windows user, are not sandboxed, and can modify or delete
files and affect processes that user can access. No elevation is requested.


HUMANITY Control Panel manages HUMANITYOS profile appearance and app
availability and provides links to Windows system settings and hardware
storage information. The Store includes Snake, 2048, Tic-Tac-Toe, and Memory
Match as profile-installable built-in games; these work offline and do not
install third-party software.


The optional HUMANITYOS Tor Browser is a separate, isolated HUMANITYOS-styled
window. It requires an already-running local Tor SOCKS5 service on port 9050
(Tor service) or 9150 (Tor Browser default). It checks the Tor Project status
endpoint through that SOCKS connection before allowing browsing and disables
browsing if Tor is unavailable or cannot be verified. Its Chromium process is
configured to use that proxy, block proxy bypass and local DNS resolution,
disable QUIC/WebRTC, and use in-memory cookies/cache; it does not save browser
history. This is a QtWebEngine browser routed through Tor, **not the official
Tor Browser** and it does not include Tor Browser's full anti-fingerprinting
protections. Do not rely on it for anonymity or high-risk activity; install and
use the official Tor Browser for that. HUMANITYOS does not download, install,
or start Tor itself.


## Windows permissions and data


- Explorer works with files accessible to the signed-in Windows user. Deletes
 are permanent and require confirmation. Copy, cut, paste, rename, and create
 folder actions use normal Windows permissions.
- Terminal runs commands entered by the user in Windows PowerShell or Command
 Prompt without requesting administrator elevation. Commands can affect the
 same files and processes that this Windows account can access.
- Task Manager displays Windows processes. Ending a process requires
 confirmation and remains subject to Windows permissions.
- Network Manager and Storage Analysis display metrics provided by Windows;
 they do not change adapter, firewall, or disk configuration.
- Network, sound, display, privacy, and startup settings open the corresponding
 Windows Settings page; HUMANITYOS does not change Windows startup behavior
 automatically.
- The app catalog enables or hides bundled HUMANITYOS apps per profile. It does
 not silently download or execute third-party installers.
- Games are launched only after the user adds a chosen local launcher and
 presses Play. The launcher runs under the current Windows account's normal
 permissions.
- Profile settings, notifications, calendar events, and browser profiles live
 in `%LOCALAPPDATA%\HUMANITYOS`. Notes and Explorer operate on real Windows
 files selected by the user.


## Browser and dependencies


The browser uses PySide6 QtWebEngine. It has separate persistent browser data
per HUMANITYOS profile and only loads HTTP/HTTPS addresses. Downloads use a
save dialog. No Python APIs are exposed to web pages.


The desktop and built-in interfaces use PySide6; system metrics use psutil;
Pillow is available for image processing. No pygame dependency is used.


## Tests


Run the unit tests with:


```powershell
python -m unittest discover -s tests -v
```
