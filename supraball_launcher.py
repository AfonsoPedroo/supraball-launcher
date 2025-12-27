import sys
import os
import json
import re
import string
import subprocess

from PyQt6.QtWidgets import (
    QApplication,
    QWidget,
    QPushButton,
    QLabel,
    QFileDialog,
    QMessageBox,
    QVBoxLayout,
    QHBoxLayout,
    QMenu,
    QToolButton,
    QSizePolicy
)
from PyQt6.QtCore import Qt, QSize
from PyQt6.QtGui import QPixmap, QIcon


# --------------------------------------------------
# Files
# --------------------------------------------------
CONFIG_FILE = "config.json"
SERVERS_FILE = "servers.json"
MENU_ICON = "menu.png"   # must be PNG with transparency


# --------------------------------------------------
# Steam / drive detection
# --------------------------------------------------
def get_all_drives():
    return [f"{d}:\\" for d in string.ascii_uppercase if os.path.exists(f"{d}:\\")]


def find_steam_path():
    for drive in get_all_drives():
        for p in ("Program Files (x86)\\Steam", "Program Files\\Steam", "Steam"):
            path = os.path.join(drive, p)
            if os.path.exists(path):
                return path
    return None


def get_steam_libraries(steam_path):
    vdf = os.path.join(steam_path, "steamapps", "libraryfolders.vdf")
    if not os.path.exists(vdf):
        return []

    with open(vdf, "r", encoding="utf-8") as f:
        content = f.read()

    libs = re.findall(r'"path"\s+"([^"]+)"', content)
    return [lib.replace("\\\\", "\\") for lib in libs]


def find_udk_exe():
    steam_path = find_steam_path()
    if not steam_path:
        return None

    for lib in get_steam_libraries(steam_path):
        candidate = os.path.join(
            lib,
            "steamapps",
            "common",
            "Supraball",
            "Binaries",
            "Win32",
            "UDK.exe"
        )
        if os.path.exists(candidate):
            return candidate
    return None


# --------------------------------------------------
# Config
# --------------------------------------------------
def load_config():
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE, "r") as f:
            return json.load(f)
    return {}


def save_config(cfg):
    with open(CONFIG_FILE, "w") as f:
        json.dump(cfg, f, indent=2)


# --------------------------------------------------
# Servers
# --------------------------------------------------
def load_servers():
    if not os.path.exists(SERVERS_FILE):
        raise FileNotFoundError("servers.json not found")

    with open(SERVERS_FILE, "r") as f:
        return json.load(f)


# --------------------------------------------------
# Launcher window
# --------------------------------------------------
class Launcher(QWidget):
    def __init__(self):
        super().__init__()

        self.setWindowIcon(QIcon("icon.png"))
        self.setWindowTitle("Supraball Community Launcher")
        self.setFixedSize(460, 440)

        self.server_buttons = []
        self.config = load_config()
        self.udk_path = self.config.get("udk_path")

        self.apply_style()
        self.init_ui()
        self.find_game()

    # --------------------------------------------------
    # Styles
    # --------------------------------------------------
    def apply_style(self):
        self.setStyleSheet("""
            QWidget {
                background-color: #0b1c2d;
                color: #eaeaea;
                font-family: "Segoe UI", Arial, sans-serif;
                font-size: 12px;
            }

            QLabel#Title {
                font-size: 22px;
                font-weight: bold;
                color: #fbc02d;
                letter-spacing: 1px;
            }

            QLabel#Subtitle {
                font-size: 11px;
                color: #b0bec5;
            }

            QLabel#Status {
                font-size: 11px;
                color: #b0bec5;
                padding: 6px;
            }

            QPushButton {
                background-color: #1e88e5;
                border: none;
                border-radius: 10px;
                padding: 12px;
                font-size: 13px;
                font-weight: bold;
                color: #ffffff;
            }

            QPushButton:hover {
                background-color: #42a5f5;
            }

            QPushButton:disabled {
                background-color: #455a64;
                color: #90a4ae;
            }

            QMenu {
                background-color: #10263d;
                border: 1px solid #1e88e5;
                min-width: 240px;
            }

            QMenu::item:selected {
                background-color: #1e88e5;
            }

            /* THIS REMOVES THE ARROW COMPLETELY */
            QToolButton::menu-indicator {
                image: none;
            }
        """)

    # --------------------------------------------------
    # UI
    # --------------------------------------------------
    def init_ui(self):
        main_layout = QVBoxLayout()
        main_layout.setSpacing(12)

        # ---------- Top bar ----------
        top_bar = QHBoxLayout()

        # Options button (icon only, NO arrow)
        self.options_button = QToolButton()
        self.options_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.options_button.setFixedSize(30, 30)

        pixmap = QPixmap(MENU_ICON)
        if not pixmap.isNull():
            self.options_button.setIcon(QIcon(pixmap))
            self.options_button.setIconSize(QSize(16, 16))

        self.options_button.setStyleSheet("""
            QToolButton {
                border: none;
                background: transparent;
            }
            QToolButton:hover {
                background-color: rgba(255, 255, 255, 0.10);
                border-radius: 6px;
            }
        """)

        options_menu = QMenu(self)
        options_menu.addAction("Change game location", self.ask_for_udk)

        self.options_button.setMenu(options_menu)
        self.options_button.setPopupMode(
            QToolButton.ToolButtonPopupMode.InstantPopup
        )

        # Placeholder to keep title visually centered
        placeholder = QWidget()
        placeholder.setFixedSize(self.options_button.size())

        # Title block
        title_block = QVBoxLayout()
        title_block.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title = QLabel("SUPRABALL")
        title.setObjectName("Title")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        subtitle = QLabel("Community Launcher")
        subtitle.setObjectName("Subtitle")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title_block.addWidget(title)
        title_block.addWidget(subtitle)

        top_bar.addWidget(placeholder)
        top_bar.addStretch()
        top_bar.addLayout(title_block)
        top_bar.addStretch()
        top_bar.addWidget(self.options_button)

        main_layout.addLayout(top_bar)

        # ---------- Status ----------
        self.status = QLabel("Preparing launcher…")
        self.status.setObjectName("Status")
        self.status.setAlignment(Qt.AlignmentFlag.AlignCenter)

        main_layout.addStretch(1)
        main_layout.addWidget(self.status)
        main_layout.addStretch(2)

        # ---------- Bottom buttons ----------
        self.bottom_container = QVBoxLayout()
        self.bottom_container.setSpacing(12)

        main_layout.addLayout(self.bottom_container)
        main_layout.addSpacing(16)

        self.setLayout(main_layout)

    # --------------------------------------------------
    # Status
    # --------------------------------------------------
    def set_status(self, text, color="#b0bec5"):
        self.status.setText(text)
        self.status.setStyleSheet(f"color: {color};")
        QApplication.processEvents()

    # --------------------------------------------------
    # Game detection
    # --------------------------------------------------
    def find_game(self):
        self.set_status("Searching for Supraball…", "#fbc02d")

        if not self.udk_path or not os.path.exists(self.udk_path):
            self.udk_path = find_udk_exe()
            if self.udk_path:
                self.config["udk_path"] = self.udk_path
                save_config(self.config)
            else:
                self.ask_for_udk()

        self.load_servers_ui()
        self.set_status("Ready to play", "#4caf50")

    # --------------------------------------------------
    # Servers
    # --------------------------------------------------
    def load_servers_ui(self):
        for b in self.server_buttons:
            b.deleteLater()
        self.server_buttons.clear()

        servers = load_servers()

        for s in servers:
            btn = QPushButton(s["name"])
            btn.setFixedHeight(54)
            btn.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Fixed
            )
            btn.setCursor(Qt.CursorShape.PointingHandCursor)

            btn.clicked.connect(
                lambda _, ip=s["ip"], p=s["port"]:
                self.launch_game(ip, p)
            )

            self.bottom_container.addWidget(btn)
            self.server_buttons.append(btn)

    # --------------------------------------------------
    # Manual path selection
    # --------------------------------------------------
    def ask_for_udk(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select UDK.exe",
            "",
            "UDK.exe (UDK.exe)"
        )

        if path:
            self.udk_path = path
            self.config["udk_path"] = path
            save_config(self.config)

    # --------------------------------------------------
    # Launch game
    # --------------------------------------------------
    def launch_game(self, ip, port):
        self.set_status("Launching game…", "#42a5f5")

        self.options_button.setDisabled(True)
        for b in self.server_buttons:
            b.setDisabled(True)

        try:
            subprocess.Popen(
                [self.udk_path, f"{ip}?Port={port}", "-d3d9"],
                cwd=os.path.dirname(self.udk_path)
            )
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
            self.set_status("Failed to launch game", "#e53935")

            self.options_button.setDisabled(False)
            for b in self.server_buttons:
                b.setDisabled(False)


# --------------------------------------------------
# Entry point
# --------------------------------------------------
app = QApplication(sys.argv)
launcher = Launcher()
launcher.show()
sys.exit(app.exec())
