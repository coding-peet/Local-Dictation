"""Desktop pairing and PlatformIO upload window for a Waveshare 8/8 MB board."""
import json
import os
import queue
import re
import shutil
import sqlite3
import subprocess
import tempfile
from contextlib import closing
import sys
import threading
import time
from pathlib import Path
from types import SimpleNamespace
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from pair import activate_installer_pair, pair, STATE, WINDOWS_DICTATION_MODEL

ROOT = Path(__file__).resolve().parents[1]
APPLE = "Mac + iPhone (iCloud)"
ANDROID = "PC + Galaxy A55 (Google / Microsoft)"
STOCK = "Kubo Note s vlastným OpenAI API kľúčom"


def available_profiles(root, state, platform):
    profiles = [ANDROID, STOCK]
    scripts = root / "mac-bridge"
    helper = state / "PalaApple.app/Contents/MacOS/PalaApple"
    if (platform == "darwin" and (scripts / "apple_note.js").is_file()
            and (helper.is_file() or (scripts / "build-helper.sh").is_file())):
        profiles.insert(0, APPLE)
    return profiles


def firmware_target(profile):
    return {ANDROID: "pala_note_stage3", STOCK: "pala_note_2", APPLE: "pala_note_2"}[profile]


STAGE3_VERSIONS = {
    "pala_note_stage3_diagnostic": r"2\.0\.0-stage3-trial(\d+)-diag(\d+)",
    "pala_note_stage3_trial": r"2\.0\.0-stage3-trial(\d+)",
    "pala_note_stage3": r"2\.0\.0(?:-stage3(?:-rc([0-9]+))?)?",
}


def build_version(project, target):
    """Read the exact version from the sources staged for this PlatformIO target."""
    if target == "pala_note_2":
        flags = (project / "platformio.ini").read_text(encoding="utf-8")
        versions = re.findall(r'PALA_NOTE_VERSION=\\?"(2\.0\.0-rc\d+)\\?"', flags)
    else:
        source = (project / "pala_note/config.h").read_text(encoding="utf-8")
        versions = [value for value in re.findall(r'^#define PALA_NOTE_VERSION "([^"]+)"', source, re.MULTILINE)
                    if re.fullmatch(STAGE3_VERSIONS[target], value)]
    if len(versions) != 1:
        raise ValueError(f"Nedá sa určiť verzia zostavovaného cieľa {target}.")
    return "v" + versions[0]


def _stage3_rank(match):
    """Compare within one target. Both final spellings rank above every RC."""
    if match[1] is None:
        return (1,)
    return (0, *map(int, match.groups()))


def select_installed_target(profile, version):
    """Keep the installed recorder family, including trial and diagnostic capabilities."""
    base = firmware_target(profile)
    if not isinstance(version, str):
        raise ValueError("Note neoznámil overiteľnú verziu firmvéru.")
    for target, pattern in STAGE3_VERSIONS.items():
        installed = re.fullmatch(pattern, version.removeprefix("v"))
        if installed:
            current = re.fullmatch(pattern, build_version(ROOT, target)[1:])
            if profile == ANDROID and _stage3_rank(installed) <= _stage3_rank(current):
                return target
            raise ValueError("Zvolený profil by odstránil funkcie alebo znížil verziu Stage 3.")
    legacy = re.fullmatch(r"v?2\.0\.0-rc(\d+)", version)
    if legacy and int(legacy[1]) <= int(build_version(ROOT, "pala_note_2").rsplit("rc", 1)[1]):
        return base
    raise ValueError("Tento nainštalovaný firmvér sa nedá bezpečne aktualizovať cez zvolený profil.")


def selected_serial(port):
    from serial.tools.list_ports import comports
    from usb_sync import usb_identity

    found = [usb_identity(entry.serial_number) for entry in comports()
             if entry.device.casefold() == port.casefold() and (entry.vid, entry.pid) == (0x303A, 0x1001)]
    if len(found) != 1 or not re.fullmatch(r"[a-f0-9]{12}", found[0]):
        raise ValueError("Vyber dátový USB port ESP32-S3 so stabilným sériovým číslom.")
    return found[0]


def verify_blank_board(port):
    """Use a device-side checksum. Never request flash contents or a diff."""
    from platformio.package.manager.tool import ToolPackageManager

    roots = (Path(ToolPackageManager().package_dir), STATE / "platformio/packages")
    script = next((root / "tool-esptoolpy/esptool.py" for root in roots
                   if (root / "tool-esptoolpy/esptool.py").is_file()), None)
    if script is None:
        raise ValueError("Chýba nástroj esptool. Najprv zvoľ Zostaviť pre prípravu PlatformIO.")
    with tempfile.TemporaryDirectory() as folder:
        reference = Path(folder) / "erased.bin"
        reference.write_bytes(b"\xff" * (8 * 1024 * 1024))
        command = [sys.executable, str(script), "--chip", "esp32s3", "--port", port,
                   "verify_flash", "--diff", "no", "0x0", str(reference)]
        result = subprocess.run(command, capture_output=True, timeout=90)
    if result.returncode == 0:
        return True
    if b"digest mismatch" in (result.stdout + result.stderr).lower():
        return False
    raise ValueError("Nepodarilo sa overiť flash na zvolenej ESP32-S3. Skontroluj USB port a kábel.")


def inspect_install(profile, port, serial):
    from note_settings import EnrollmentStore
    from note_web import read_object
    from usb_sync import _open_link, paired_config, usb_identity

    if selected_serial(port) != serial:
        raise ValueError("Počas inštalácie sa zmenilo zariadenie na USB porte.")
    config = read_object(STATE / "config.json")
    store = EnrollmentStore(STATE, config)
    devices = store.devices()
    credentials = {usb_identity(key): (key, value) for key, value in store.tokens().items()}
    target = firmware_target(profile)
    pending = config.get("installer_pending", {}).get(serial, {})
    if serial not in credentials and not pending:
        return serial, None, None, target
    key, token = credentials.get(serial, (serial, pending.get("token")))
    try:
        with _open_link(port, devices.get(serial, {}).get("id")) as link:
            status = paired_config(link, token, {"op": "get"})
    except (OSError, RuntimeError, ValueError):
        if serial not in credentials and pending.get("target") == target:
            # First build only staged a credential. Upload still requires a blank-flash check.
            return serial, None, None, target
        raise
    if not status.get("ok") or status.get("transport") != "USB":
        raise ValueError("Nedá sa overiť nainštalovaný firmvér cez párované USB.")
    version = status.get("device", {}).get("firmware")
    return key, token, version, select_installed_target(profile, version)


def confirm_new_pairing(port, serial, expected_version, token):
    from usb_sync import _open_link, paired_config

    for attempt in range(4):
        try:
            if selected_serial(port) != serial:
                raise ValueError("Na USB porte je iná doska.")
            with _open_link(port) as link:
                reply = paired_config(link, token, {"op": "get"})
            if (reply.get("ok") and reply.get("transport") == "USB"
                    and reply.get("device", {}).get("firmware") == expected_version):
                return
        except (OSError, RuntimeError, ValueError):
            pass
        if attempt < 3:
            time.sleep(1)
    raise ValueError(f"Note nepotvrdil verziu {expected_version} a nové párovanie po nahratí. "
                     "Zobuď ho a skontroluj verziu a USB párovanie v nastaveniach Note.")


class Installer:
    def __init__(self, window):
        self.window = window
        self.messages = queue.Queue()
        self.busy = False
        self.bridge = None
        window.title("Kubo Note – inštalácia")
        box = ttk.Frame(window, padding=14)
        box.pack(fill="both", expand=True)
        self.box = box
        config = json.loads((STATE / "config.json").read_text()) if (STATE / "config.json").exists() else {}
        self.shopping_list = config.get("shopping", "Nákup")
        self.fields = {}
        self.profiles = available_profiles(ROOT, STATE, sys.platform)
        default = APPLE if (config.get("destination") == "apple" or
                            ("destination" not in config and APPLE in self.profiles)) else ANDROID
        if default not in self.profiles:
            default = ""
        ttk.Label(box, text="Profil zariadenia").grid(row=0, column=0, sticky="w")
        self.profile = ttk.Combobox(box, values=self.profiles, state="readonly", width=43)
        self.profile.set(default)
        self.profile.grid(row=0, column=1, sticky="ew")
        self.profile.bind("<<ComboboxSelected>>", self.profile_changed)
        self.add("IPv4 počítača", config.get("host", os.environ.get("PALA_INITIAL_IP", "")))
        if os.name == "nt":
            self.add("Model Local Dictation", config.get("transcription_model", WINDOWS_DICTATION_MODEL))
        else:
            self.add("Model Whisper (.bin)", config.get("model", os.environ.get("PALA_INITIAL_MODEL", "")))
            ttk.Button(box, text="Vybrať…", command=self.choose_model).grid(row=2, column=2)
        self.add("Predajňa – zemepisná šírka", str(config.get("lat", "")))
        self.add("Predajňa – zemepisná dĺžka", str(config.get("lon", "")))
        self.add("Kalendár (názov iCloud / ID Google)", config.get("calendar", "primary" if default == ANDROID else ""))
        self.add("Additional approved IPv4 networks (CIDR)",
                 ", ".join(config.get("discovery_networks", [])))
        ttk.Label(box, text="USB port zariadenia").grid(row=7, column=0, sticky="w")
        self.port = ttk.Combobox(box, state="readonly")
        self.port.grid(row=7, column=1, sticky="ew")
        ttk.Button(box, text="Obnoviť", command=self.ports).grid(row=7, column=2)
        actions = ttk.Frame(box); actions.grid(row=8, columnspan=3, pady=8)
        for label, fn in [("Zostaviť", lambda: self.run(False)), ("Nahrať cez USB", lambda: self.run(True)),
                          ("Spustiť prepojenie", self.start_bridge)]:
            ttk.Button(actions, text=label, command=fn).pack(side="left", padx=3)
        ttk.Button(box, text="Prvá inštalácia na nepárovanú dosku…",
                   command=lambda: self.run(True, replace=True)).grid(row=11, columnspan=3)
        accounts = ttk.Frame(box); accounts.grid(row=10, columnspan=3)
        for label, provider in [("Pripojiť Google", "google"), ("Pripojiť Microsoft 365", "ms")]:
            ttk.Button(accounts, text=label, command=lambda p=provider: self.account(p)).pack(side="left", padx=4)
        ttk.Button(accounts, text="Zostaviť aplikáciu pre Samsung", command=self.android).pack(side="left", padx=4)
        self.log = tk.Text(box, width=76, height=12, state="disabled")
        self.log.grid(row=9, columnspan=3, sticky="nsew")
        box.columnconfigure(1, weight=1); box.rowconfigure(9, weight=1)
        self.ports()
        self.window.after(100, self.poll)

    def add(self, name, value):
        row = len(self.fields) + 1
        ttk.Label(self.box, text=name).grid(row=row, column=0, sticky="w")
        field = ttk.Entry(self.box)
        field.insert(0, value); field.grid(row=row, column=1, sticky="ew")
        self.fields[name] = field

    def android(self):
        if self.busy: return
        source = ROOT / "samsung"
        self.busy = True
        def build():
            try:
                command = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(ROOT / "Telefon.ps1")]
                subprocess.run(command, check=True, creationflags=subprocess.CREATE_NEW_CONSOLE)
                self.messages.put("APK je pripravené. Otvoril sa priečinok so súbormi pre mobil.")
            except Exception as exc: self.messages.put("Chyba: " + str(exc))
            finally: self.messages.put(None)
        threading.Thread(target=build, daemon=True).start()

    def account(self, provider):
        if self.busy: return
        if not (STATE / "config.json").exists():
            messagebox.showinfo("Kubo Note", "Najprv použi Zostaviť v profile pre Galaxy."); return
        if json.loads((STATE / "config.json").read_text()).get("destination") != "google":
            messagebox.showinfo("Kubo Note", "Najprv zostav profil pre Galaxy."); return
        name = "google-client.json" if provider == "google" else "microsoft.json"
        if not (STATE / name).exists():
            file = filedialog.askopenfilename(title="Vyber " + name, filetypes=[("JSON", "*.json")])
            if not file: return
            shutil.copyfile(file, STATE / name)
        self.busy = True
        def login():
            try: self.stream([sys.executable, str(ROOT / "mac-bridge/bridge.py"), "--" + provider + "-login"], ROOT)
            except Exception as exc: self.messages.put(str(exc))
            finally: self.messages.put(None)
        threading.Thread(target=login, daemon=True).start()

    def profile_changed(self, _):
        calendar = self.fields["Kalendár (názov iCloud / ID Google)"]
        if self.profile.get() == ANDROID and not calendar.get(): calendar.insert(0, "primary")
        elif self.profile.get() == APPLE and calendar.get() == "primary": calendar.delete(0, tk.END)

    def choose_model(self):
        file = filedialog.askopenfilename(filetypes=[("Whisper GGML", "*.bin")])
        if file:
            field = list(self.fields.values())[1]
            field.delete(0, tk.END); field.insert(0, file)

    def ports(self):
        try:
            from serial.tools import list_ports
            values = [p.device for p in list_ports.comports()]
            self.port["values"] = values
            if self.port.get() not in values: self.port.set(values[0] if len(values) == 1 else "")
        except ImportError:
            self.messages.put("USB vyžaduje inštaláciu PlatformIO (pozri návod).")

    def poll(self):
        while not self.messages.empty():
            msg = self.messages.get()
            if msg is None: self.busy = False; continue
            self.log.config(state="normal"); self.log.insert("end", msg + "\n")
            self.log.see("end"); self.log.config(state="disabled")
        self.window.after(100, self.poll)

    def stream(self, args, cwd):
        with subprocess.Popen(args, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              text=True, errors="replace") as job:
            for line in job.stdout: self.messages.put(line.rstrip())
            if job.wait(): raise RuntimeError("Príkaz zlyhal. Podrobnosti sú vyššie.")

    def run(self, upload, *, replace=False):
        if self.busy: return
        profile, port = self.profile.get(), self.port.get()
        if profile not in self.profiles:
            messagebox.showerror("Kubo Note", "Vyber dostupný profil. Profil iCloud vyžaduje pomocné nástroje pre macOS.")
            return
        serial = None
        pairing = (None, None, None, firmware_target(profile))
        if upload or profile != STOCK:
            try:
                serial = selected_serial(port)
                pairing = inspect_install(profile, port, serial)
            except Exception as error:
                messagebox.showerror("USB", str(error))
                return
        pair_key, credential, version, target = pairing
        if replace and credential is not None:
            messagebox.showerror("USB", "Táto doska je už spárovaná. Použi aktualizáciu cez USB.")
            return
        if upload:
            current = version or "USB reset a overenie prázdnej 8 MB flash"
            question = "Prepísať firmvér?"
            if replace:
                current = "Prvá inštalácia na nepárovanú dosku"
                question = "Existujúci firmvér na tejto doske sa prepíše, aj keď je flash neprázdna. Pokračovať?"
            if not messagebox.askyesno("Nahrať firmvér?", f"{port} · {serial}\n{current}\n{profile}\n{target}\n{question}"):
                return
        ip, model, lat, lon, calendar, networks = [f.get().strip() for f in self.fields.values()]

        def build():
            if serial and inspect_install(profile, port, serial) != pairing:
                raise ValueError("Cieľ sa od potvrdenia inštalácie zmenil.")
            if upload and credential is None:
                blank_before = verify_blank_board(port)
                if not blank_before and not replace:
                    raise ValueError("Flash už obsahuje údaje. Obnov párovanie alebo zvoľ prvú inštaláciu na nepárovanú dosku.")
            if profile == APPLE and sys.platform != "darwin":
                raise ValueError("iCloud prepojenie vyžaduje Mac.")
            project = STATE / ("build-stock" if profile == STOCK else "build-paired")
            project.mkdir(mode=0o700, parents=True, exist_ok=True)
            # Keep the compiled dependency cache, replace our managed source tree on updates.
            for folder in ("pala_note", "certs"):
                if (project / folder).exists():
                    shutil.rmtree(project / folder)
                shutil.copytree(ROOT / folder, project / folder, dirs_exist_ok=True,
                                ignore=shutil.ignore_patterns("bridge_pairing.h", "secrets.h", "*.ino.cpp"))
            (project / "pala_note/secrets.h").write_text('#pragma once\n#define WIFI_SSID ""\n#define WIFI_PASS ""\n#define OPENAI_KEY ""\n')
            for name in ("platformio.ini", "partitions_pala_8MB.csv"):
                shutil.copy2(ROOT / name, project / name)
            if profile != STOCK:
                if not model or not calendar or (os.name != "nt" and not Path(model).is_file()):
                    raise ValueError("Vyber model Whisper a kalendár.")
                staged_token = pair(STATE, project / "pala_note/bridge_pairing.h",
                     SimpleNamespace(ip=ip, model=model, lat=float(lat), lon=float(lon),
                                     calendar=calendar, shopping=self.shopping_list, work="Práca", voice="Laura",
                                     timezone="Europe/Bratislava", destination="apple" if profile == APPLE else "google",
                                     device_id=pair_key, paired_token=credential, prepare_target=target if credential is None else None,
                                     networks=[part.strip() for part in networks.split(",") if part.strip()]))
                if profile == APPLE and not (STATE / "PalaApple.app/Contents/MacOS/PalaApple").exists():
                    self.stream(["sh", str(ROOT / "mac-bridge/build-helper.sh"), str(STATE / "PalaApple.app")], ROOT)
            cmd = [sys.executable, "-m", "platformio", "run", "-e", target]
            expected_version = build_version(project, target)
            self.stream(cmd, project)
            if upload:
                if inspect_install(profile, port, serial) != pairing:
                    raise ValueError("Identita, párovanie alebo firmvér sa počas zostavenia zmenili.")
                if credential is None and verify_blank_board(port) != blank_before:
                    raise ValueError("Stav flash sa počas zostavenia zmenil.")
                if selected_serial(port) != serial:
                    raise ValueError("Po kontrole sa zmenila doska na USB porte.")
                self.stream(cmd + ["-t", "nobuild", "-t", "upload", "--upload-port", port], project)
                if profile != STOCK and credential is None:
                    confirm_new_pairing(port, serial, expected_version, staged_token)
                    activate_installer_pair(STATE, pair_key, target, staged_token)
            self.messages.put("Firmvér nahratý. Wi-Fi nastav cez obe tlačidlá a Web Companion." if upload else "Firmvér zostavený.")
        def work():
            try:
                STATE.mkdir(mode=0o700, parents=True, exist_ok=True)
                with closing(sqlite3.connect(STATE / "installer.lock.sqlite", timeout=1)) as lock:
                    lock.execute("BEGIN IMMEDIATE")
                    build()
            except Exception as exc: self.messages.put("Chyba: " + str(exc))
            finally: self.messages.put(None)
        self.busy = True
        threading.Thread(target=work, daemon=True).start()

    def start_bridge(self):
        if self.busy: return
        if self.profile.get() not in self.profiles:
            messagebox.showinfo("Kubo Note", "Najprv vyber dostupný profil."); return
        if self.profile.get() == STOCK:
            messagebox.showinfo("Kubo Note", "Tento profil komunikuje priamo s OpenAI."); return
        if self.bridge and self.bridge.poll() is None: return
        self.bridge = subprocess.Popen([sys.executable, "-u", str(ROOT / "mac-bridge/bridge.py")],
                                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace")
        proc = self.bridge
        def read():
            for line in proc.stdout: self.messages.put(line.rstrip())
        threading.Thread(target=read, daemon=True).start()
        self.window.protocol("WM_DELETE_WINDOW", self.close)

    def close(self):
        if self.busy: return
        if self.bridge and self.bridge.poll() is None: self.bridge.terminate()
        self.window.destroy()


if __name__ == "__main__":
    os.umask(0o077)
    window = tk.Tk()
    Installer(window)
    window.mainloop()
