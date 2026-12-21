[README.md](https://github.com/user-attachments/files/36665427/README.md)
# 🎮 PocketPad

Turn your Android phone into a game controller for your Windows laptop. Up to **4 players** can join at once, and the app needs **no internet connection**.

![PocketPad dashboard](dashboard.png)

## ✨ Features

- Android app for your phone
- Connect with a join code or QR code
- Browser option if you don't have the app
- Desktop app for your laptop
- The app works offline over WiFi or your phone's hotspot
- Up to 4 phones, each with its own player slot
- Live ping and input statistics
- Activity log of joins and disconnects
- Status lights for the server and virtual controller

## 📋 Requirements

- Windows 10 or 11 laptop
- Android phone
- Both on the same WiFi network or hotspot

## ⚙️ Installation

First, download the project to your computer: click **Code → Download ZIP** on GitHub and extract it.

### Laptop app

1. Open the `dist` folder.
2. Install the PocketPad app from there.
3. Open PocketPad. If Windows Firewall asks, allow access on **Private networks**.
4. Check that **Server running** and **Virtual controller ready** are green.

If **Virtual controller ready** doesn't turn green, install the [ViGEmBus driver](https://github.com/nefarius/ViGEmBus/releases) and restart your laptop.

### Phone app

1. Find the `.apk` file in the downloaded files.
2. Copy it to your phone (by USB cable or Bluetooth).
3. Tap the file to install it. If Android asks, allow installation from that source.

## 📱 Connecting

1. Connect the phone and laptop to the same WiFi. No WiFi? Turn on your phone's hotspot and connect the laptop to it.
2. Open PocketPad on both.
3. Connect from the phone app in one of two ways:
   - Type the 5-character code shown on the laptop, **or**
   - Scan the QR code on the laptop screen if you'd rather not type.
4. Tap **Play**.

Repeat on each extra phone, then open a game that supports controllers.

### No app? Use your browser

Type the address shown on the dashboard into your phone's browser, and the controller opens there. This method needs an internet connection.

## 🖥️ The dashboard

### Sidebar

| Item | What it does |
|---|---|
| **Home** | Connection details, statistics, players and activity |
| **Settings** | Opens PocketPad's settings |

<!-- TODO: list each option on the Settings page here -->

### Connect a phone

| Feature | What it does |
|---|---|
| **Join code** | The code you type into the phone app |
| **QR code** | Scan it to connect without typing the code |
| **Address** | Opens the controller in a browser if you don't have the app (needs internet) |
| **Copy address** | Copies the address so you can paste or share it |

### Live statistics

| Stat | Meaning |
|---|---|
| **Phones connected** | How many of the 4 slots are in use |
| **Average ping** | Delay between phones and laptop (lower is better). Shows `–` when no phone is connected |
| **Inputs per second** | How many controller inputs the laptop is receiving |

### Players

Each player has a numbered, colour-coded card. An empty slot shows *Waiting for a phone...*

| Player | Colour |
|---|---|
| 1 | 🔵 Blue |
| 2 | 🔴 Red |
| 3 | 🟢 Green |
| 4 | 🟡 Yellow |

### Activity

A log showing when phones join and disconnect.

### Status lights

| Light | Green means |
|---|---|
| **Server running** | Phones can connect to the laptop |
| **Virtual controller ready** | Games can receive controller input |

## 🛠️ Troubleshooting

| Problem | Fix |
|---|---|
| Phone can't connect | Check both devices are on the same network, and allow PocketPad through Windows Firewall |
| Still can't connect on school or public WiFi | Some networks block devices from reaching each other. Use your phone's hotspot instead |
| Lag or high ping | Move closer to the router or hotspot, or use 5 GHz |

## 👩‍💻 Run from source

For developers, with [Python 3](https://www.python.org/downloads/) installed:

```bash
pip install vgamepad
python server.py
```

You can also double-click `start.bat`. If you see `ModuleNotFoundError`, install the missing module with `pip install <module-name>`.

| File | Purpose |
|---|---|
| `server.py` | The server that runs on the laptop |
| `dashboard.html` | The laptop dashboard |
| `index.html` | The controller page on the phone |
| `settings.json` | Saved settings |
| `start.bat` | One-click start on Windows |

## 🤝 Contributing

I welcome any modifications that make PocketPad better! Fork the repository, make your changes and open a pull request. You can also open an issue to report a bug or suggest an idea.
