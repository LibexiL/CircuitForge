<p align="center"><img src="assets/circuitforge.png" width="96" alt="CircuitForge icon"></p>

<h1 align="center">CircuitForge</h1>
<p align="center">Plan and test Rust electricity builds before you craft them.</p>

---

CircuitForge is a Windows app for designing [Rust](https://rust.facepunch.com/) electrical circuits. Drag parts onto a canvas, wire them up, and watch power flow through them live: batteries drain, timers count down, turrets wake up when a sensor trips. It follows the game's current rules, so what works here works on your base.

## Features
- **Circuit editor**: drag and drop every electrical part, wire output slots to input slots, one wire per slot just like in game. Double-click parts to use them: flip switches, press buttons, trip sensors, fire clock alarms
- **Live simulation**: power on every wire, devices that are on, underpowered or off, battery charge and drain, day/night for solar, and a time speed-up to watch batteries run down
- **Warnings** for the mistakes the game won't tell you about: underpowered devices, Root Combiners fed from non-root sources, turret outputs without the extra 1 rW, branches set higher than their input
- **Premade builds**: 19 working circuits across base power, defense, doors and access, and lights and automation, each with a write-up and a parts list. Every one is tested against the simulator
- **Part reference**: power use, output, storage, inputs and outputs for every part, plus a "how Rust power works" cheat sheet
- **Power calculator**: count your devices, generators and batteries, set your server's day and night length, and see whether you make it through the night
- **Panels or models**: switch the canvas between labeled panels (every slot named) and physical models, pictures of each part that light up, swing open, spin and fill as the simulation runs
- **Save and share** builds as `.cfb` files. Double-click one to open it

## Premade builds
| Base power | Defense | Doors & access | Lights & automation |
|---|---|---|---|
| Solar Starter | Turret Line | RF Garage Door | Day/Night Auto Lights |
| Wind + Solar Grid | Sleeping Turrets (HBHF wake-up) | Pressure Pad Door | Two-Way Light Switch |
| 200 rW Battery Bank | Turret Alert to Phone | Button Door with Auto-Close | Winter Farm Heat & Light |
| Generator Backup | SAM Site Air Defense | Airlock (one door at a time) | Phone-Controlled Base |
| | Raid Alarm (latching) | Three-Press Door Lock | |
| | Laser Tripwire | | |

## Install
Install it from **ForgeHub**, or download `CircuitForge-Setup-vX.Y.Z.exe` from [Releases](https://github.com/LibexiL/CircuitForge/releases/latest) and run it. It installs for your user only, no admin needed. The build isn't code-signed yet, so Windows SmartScreen may ask you to confirm with **More info → Run anyway**.

A portable zip (`CircuitForge-vX.Y.Z-win64.zip`) is attached to each release too.

Saved builds go to `Documents\CircuitForge` by default and show up under **Builds → My builds**.

## How the simulation works
Power is in rW and battery storage in rWm (1 rW for a minute). The numbers come from the official Rust Wiki, wiki.rustclash.com and the Rustrician wiki:

- Since the March 2024 update, logic parts (Switch, Smart Switch, Splitter, Branch, Root Combiner, Blocker, Timer, Memory Cell, Counter, RAND, AND/OR/XOR) use no power.
- Devices need their full power use to turn on, and their Passthrough passes on what's left.
- Batteries put out up to their maximum (15 / 50 / 100 rW), drain by what's actually used downstream, and charge at 80% efficiency.
- Splitters share evenly between wired outputs; Branches send an exact amount and pass the rest.
- Root Combiners only add up root sources: generators, batteries or other Root Combiners.

Game updates can change numbers. If something doesn't match what you see in game, open an issue.

## Android
The `android/` folder holds CircuitForge for Android: the same editor, premade builds, part reference, power calculator and models view, made for touch. It runs fully offline and needs no permissions.

The phone app is HTML and JavaScript in `android/app/assets/www`, hosted by a small Kotlin activity. Its parts, builds and model drawings are exported from this repo's Python code by `tools/export_web.py`, and `tests/test_web.py` checks its simulator against the desktop one on every build.

Build the APK with `bash android/build.sh` (needs Java 17+). Like SPCForge, it downloads the Kotlin compiler and Android build tools from GitHub into `android/.tools`, checked against fixed fingerprints, so no Android Studio is needed. The APK lands in `android/build/`.

## Running from source
```
pip install -r requirements.txt
python run_circuitforge.py
```
Run the tests with `pip install pytest` and `python -m pytest`.

## Releasing
1. Bump `__version__` in `circuitforge/__init__.py`.
2. Optionally add `release-notes/vX.Y.Z.md`.
3. Push to `main`. When the version has no release yet, the build publishes one. (Pushing a `vX.Y.Z` tag, or running the **Build** workflow with **Publish a release** ticked, also works.)

GitHub Actions runs the tests on Windows, builds the exe with PyInstaller, wraps it in an Inno Setup installer, checks that it installs silently, and publishes the release. ForgeHub then offers the update.
