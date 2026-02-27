import sys
import json
import os
import requests
import re
from bs4 import BeautifulSoup
from urllib.parse import urlparse
from typing import List, Dict, Optional
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QLineEdit,
    QListWidget, QListWidgetItem, QLabel, QPushButton,
    QMessageBox, QDialog, QProgressBar, QCheckBox, QScrollArea,
    QFrame, QSplitter, QTextEdit, QGroupBox, QStackedWidget,
    QTabWidget, QFileDialog
)
from PyQt6.QtCore import Qt, QThread, pyqtSignal, QTimer, QPropertyAnimation, QRect
from PyQt6.QtGui import QFont, QPalette, QColor, QPixmap, QPainter, QBrush, QLinearGradient
from time import sleep

__version__ = "2.0"

def extract_links(url):
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        }
        response = requests.get(url, headers=headers, timeout=30)
        
        if response.status_code != 200:
            raise Exception(f"Failed to fetch page, status code: {response.status_code}")

        soup = BeautifulSoup(response.text, "html.parser")
        links = soup.select("div.su-spoiler-content a")
        
        urls = [link.get("href") for link in links if link.get("href")]
        fuckingfast_links = [link.strip() for link in urls if 'fuckingfast.co' in str(link) and link.strip()]
        
        return fuckingfast_links
        
    except Exception as e:
        raise Exception(f"Error extracting links: {str(e)}")


def find_download_link(page_url):
    """Find actual download link from intermediate page"""
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        }
        response = requests.get(page_url, headers=headers, timeout=30)
        
        if response.status_code == 200:
            html = response.text
            pattern = r'window\.open\("([^"]+)"\)'
            matches = re.findall(pattern, html)
            
            if matches:
                return matches[0]
            else:
                pattern2 = r'href="([^"]*download[^"]*)"'
                matches2 = re.findall(pattern2, html)
                if matches2:
                    return matches2[0]
                    
        raise Exception("No download link found in page")
        
    except Exception as e:
        raise Exception(f"Error finding download link: {str(e)}")


def download_file(link, filename, progress_callback=None, resume_download=False):
    """Download file with progress tracking and resume support"""
    try:
        headers = {
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Referer": "https://fuckingfast.co/"
        }
        
        existing_size = 0
        mode = "wb"
        if resume_download and os.path.exists(filename):
            existing_size = os.path.getsize(filename)
            if existing_size > 0:
                mode = "ab"
                headers["Range"] = f"bytes={existing_size}-"
        
        response = requests.get(link, headers=headers, stream=True, timeout=30)
        
        if response.status_code in [200, 206]:
            total_size = int(response.headers.get('content-length', 0))
            if resume_download and existing_size > 0:
                total_size += existing_size
            
            downloaded = existing_size
            
            with open(filename, mode) as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
                        downloaded += len(chunk)
                        
                        if progress_callback and total_size > 0:
                            progress = int((downloaded / total_size) * 100)
                            progress_callback(progress, downloaded, total_size)
                            
            return True
        else:
            raise Exception(f"Download failed, status code: {response.status_code}")
            
    except Exception as e:
        raise Exception(f"Download error: {str(e)}")


def extract_filename(url, game_name, is_optional=False):
    """Extract filename from URL"""
    try:
        # For optional files, ALWAYS preserve the original link name
        if is_optional:
            # Check if there's a hash fragment (#) - use that as the filename
            if "#" in url:
                hash_part = url.split("#")[-1]
                if hash_part and len(hash_part) > 2:
                    # Use the hash fragment as the filename
                    original_filename = hash_part
                    
                    # Ensure it has an extension
                    if "." not in original_filename:
                        original_filename += ".zip"
                    
                    return original_filename
            
            # If no hash fragment, parse the URL normally
            parsed_url = url
            
            # Remove hash fragments if present
            if "#" in parsed_url:
                parsed_url = parsed_url.split("#")[0]
            
            # Remove query parameters if present
            if "?" in parsed_url:
                parsed_url = parsed_url.split("?")[0]
            
            # Split by "/" and get the last meaningful part
            url_parts = parsed_url.split("/")
            
            # Find the last non-empty part that's not a protocol or domain
            for part in reversed(url_parts):
                if part and part not in ['http:', 'https:', 'www.', 'fuckingfast.co', 'download'] and len(part) > 2:
                    # This is the actual filename from the link
                    original_filename = part
                    
                    # Ensure it has an extension
                    if "." not in original_filename:
                        original_filename += ".zip"
                    
                    return original_filename
            
            # If we still can't find it, use the last part of the URL
            last_part = url_parts[-1] if url_parts else "unknown"
            if last_part and last_part != url and len(last_part) > 2:
                if "." not in last_part:
                    last_part += ".zip"
                return last_part
            
            # Last resort - create a name based on the URL path
            path_parts = [p for p in url_parts if p and p not in ['http:', 'https:', 'www.', 'fuckingfast.co', 'download']]
            if path_parts:
                filename = path_parts[-1]
                if "." not in filename:
                    filename += ".zip"
                return filename
            
            # If absolutely nothing works, use a descriptive name
            return "optional_file.zip"
        
        # For required files, use the existing logic
        filename_part = url.split("_")[-1] if "_" in url else url.split("/")[-1]
        
        # Clean filename
        if not filename_part or filename_part == url:
            filename_part = "part.zip"
            
        # Combine game name with filename
        safe_game_name = "".join(c for c in game_name if c.isalnum() or c in (' ', '-', '_')).strip()
        return f"{safe_game_name}_{filename_part}"
        
    except Exception as e:
        print(f"Error in extract_filename: {e}")
        if is_optional:
            return "optional_file.zip"
        return f"{game_name}_download.zip"


class DownloadThread(QThread):
    """Thread for handling downloads without blocking the UI"""
    progress = pyqtSignal(str, int, int, int)
    finished = pyqtSignal(bool, str)
    
    def __init__(self, links, game_name, download_folder, optional_flags=None):
        super().__init__()
        self.links = links
        self.game_name = game_name
        self.download_folder = download_folder
        self.optional_flags = optional_flags or []
        self.should_stop = False
        self.completed_files = set()
        self.partial_files = {}
        
    def stop(self):
        self.should_stop = True
        
    def run(self):
        try:
            total_files = len(self.links)
            
            for i, link in enumerate(self.links):
                if self.should_stop:
                    break
                    
                self.progress.emit(f"Processing file {i+1}/{total_files}...", 0, 0, 0)
                
                try:
                    # Use the optional flag passed from the dialog
                    is_optional = self.optional_flags[i] if i < len(self.optional_flags) else False
                    
                    filename = extract_filename(link, self.game_name, is_optional)
                    download_link = find_download_link(link)
                    
                    full_filepath = os.path.join(self.download_folder, filename)
                    
                    if os.path.exists(full_filepath):
                        file_size = os.path.getsize(full_filepath)
                        if file_size > 1024 * 1024:
                            self.completed_files.add(filename)
                            self.progress.emit(f"Skipping {filename} - already complete", 100, 0, 0)
                            continue
                    
                    def progress_callback(progress, downloaded, total):
                        if not self.should_stop:
                            self.progress.emit(f"Downloading {filename}", progress, downloaded, total)
                            if progress < 100:
                                self.partial_files[filename] = {
                                    'downloaded': downloaded,
                                    'total': total,
                                    'progress': progress
                                }

                    resume = os.path.exists(full_filepath) and filename in self.partial_files
                    download_file(download_link, full_filepath, progress_callback, resume)
                    
                    self.completed_files.add(filename)
                    if filename in self.partial_files:
                        del self.partial_files[filename]
                    
                    self.progress.emit(f"Downloaded: {filename}", 100, 0, 0)
                    
                except Exception as e:
                    self.progress.emit(f"Failed: {filename} - {str(e)}", 0, 0, 0)
            
            if not self.should_stop:
                completed_count = len(self.completed_files)
                self.finished.emit(True, f"Successfully downloaded {completed_count} files!")
            else:
                completed_count = len(self.completed_files)
                partial_count = len(self.partial_files)
                self.finished.emit(False, f"Download stopped. {completed_count} files completed, {partial_count} files partial.")
                
        except Exception as e:
            self.finished.emit(False, f"Download failed: {str(e)}")


class LinkExtractionThread(QThread):
    finished = pyqtSignal(bool, list, str)
    
    def __init__(self, game_url):
        super().__init__()
        self.game_url = game_url
        
    def run(self):
        try:
            links = extract_links(self.game_url)
            self.finished.emit(True, links, "")
        except Exception as e:
            self.finished.emit(False, [], str(e))


class GamingButton(QPushButton):
    def __init__(self, text, button_type="primary"):
        super().__init__(text)
        self.button_type = button_type
        self.setMinimumHeight(42)
        self.setFont(QFont("Segoe UI", 11, QFont.Weight.Medium))
        self.apply_style()
        
    def apply_style(self):
        if self.button_type == "primary":
            self.setStyleSheet("""
                QPushButton {
                    background-color: #3b82f6;
                    color: #ffffff;
                    border: none;
                    border-radius: 6px;
                    padding: 10px 18px;
                }
                QPushButton:hover {
                    background-color: #2563eb;
                }
                QPushButton:pressed {
                    background-color: #1d4ed8;
                }
                QPushButton:disabled {
                    background-color: #27272a;
                    color: #71717a;
                }
            """)
        elif self.button_type == "danger":
            self.setStyleSheet("""
                QPushButton {
                    background-color: #27272a;
                    color: #f87171;
                    border: 1px solid #3f3f46;
                    border-radius: 6px;
                    padding: 10px 18px;
                }
                QPushButton:hover {
                    background-color: #3f3f46;
                    color: #fca5a5;
                }
                QPushButton:pressed {
                    background-color: #52525b;
                }
            """)
        else:
            self.setStyleSheet("""
                QPushButton {
                    background-color: #27272a;
                    color: #e5e5e5;
                    border: 1px solid #3f3f46;
                    border-radius: 6px;
                    padding: 10px 18px;
                }
                QPushButton:hover {
                    background-color: #3f3f46;
                }
                QPushButton:pressed {
                    background-color: #52525b;
                }
            """)


class GamingProgressBar(QProgressBar):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(8)
        self.setStyleSheet("""
            QProgressBar {
                border: none;
                border-radius: 4px;
                background-color: #27272a;
                text-align: center;
                color: #a1a1aa;
                font-size: 11px;
            }
            QProgressBar::chunk {
                background-color: #3b82f6;
                border-radius: 4px;
            }
        """)


class DownloadDialog(QDialog):
    def __init__(self, game_name: str, links: List[str], parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"RA : Download Manager - {game_name}")
        self.setGeometry(400, 300, 900, 700)
        self.game_name = game_name
        self.links = links
        self.download_thread = None
        self.download_folder = os.path.expanduser("~/Downloads")
        
        self.setup_ui()
        self.apply_gaming_theme()
        
    def setup_ui(self):
        layout = QVBoxLayout()
        self.setLayout(layout)
        
        header = QLabel(f"Game: {self.game_name}")
        header.setFont(QFont("Segoe UI", 18, QFont.Weight.Medium))
        header.setAlignment(Qt.AlignmentFlag.AlignCenter)
        header.setStyleSheet("color: #e5e5e5; margin: 16px 0; padding: 12px; background-color: #1a1a1a; border-radius: 6px; border: 1px solid #27272a;")
        layout.addWidget(header)
        
        folder_group = QGroupBox("Download Location")
        folder_group.setFont(QFont("Segoe UI", 11, QFont.Weight.Medium))
        folder_layout = QHBoxLayout(folder_group)
        
        self.folder_label = QLabel(f"Save to: {self.download_folder}")
        self.folder_label.setStyleSheet("color: #a1a1aa; padding: 10px; background-color: #1a1a1a; border-radius: 6px; border: 1px solid #27272a; font-size: 12px;")
        self.folder_label.setWordWrap(True)
        folder_layout.addWidget(self.folder_label)
        
        browse_btn = GamingButton("Browse", "secondary")
        browse_btn.clicked.connect(self.select_download_folder)
        browse_btn.setMaximumWidth(100)
        folder_layout.addWidget(browse_btn)
        
        layout.addWidget(folder_group)
        
        required_count = 0
        optional_count = 0
        for link in self.links:
            link_name = link.split('/')[-1] if '/' in link else link
            if not link_name or len(link_name) < 5:
                link_name = f"download_part"
            link_name_lower = link_name.lower()
            is_optional = any(keyword in link_name_lower for keyword in ['selective', 'optional', 'bonus', 'extras', 'dlc', 'addon'])
            if is_optional:
                optional_count += 1
            else:
                required_count += 1
        
        links_group = QGroupBox(f"Download Links ({len(self.links)} found — {required_count} required, {optional_count} optional)")
        links_group.setFont(QFont("Segoe UI", 11, QFont.Weight.Medium))
        links_layout = QVBoxLayout(links_group)
        
        # Add explanation about colors (matches Help text)
        color_info = QLabel("White = Required (will be renamed) · Yellow = Optional (keep original names)")
        color_info.setStyleSheet("color: #71717a; font-size: 11px; padding: 8px 10px; background-color: #1a1a1a; border-radius: 6px; margin-bottom: 8px; border: 1px solid #27272a;")
        color_info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        links_layout.addWidget(color_info)
        
        scroll_area = QScrollArea()
        scroll_widget = QWidget()
        self.scroll_layout = QVBoxLayout(scroll_widget)
        scroll_area.setWidget(scroll_widget)
        scroll_area.setWidgetResizable(True)
        scroll_area.setMinimumHeight(200)
        links_layout.addWidget(scroll_area)
        
        self.link_checkboxes = []
        for i, link in enumerate(self.links):
            checkbox = QCheckBox()
            link_name = link.split('/')[-1] if '/' in link else link
            if not link_name or len(link_name) < 5:
                link_name = f"download_part_{i+1}"
            link_name_lower = link_name.lower()
            is_optional = any(keyword in link_name_lower for keyword in ['selective', 'optional', 'bonus', 'extras', 'dlc', 'addon'])
            
            checkbox.setText(f"Part {i+1}: {link_name}")
            checkbox.setChecked(not is_optional)
            
            # Store the optional status with the checkbox
            checkbox.is_optional = is_optional

            if is_optional:
                checkbox.setStyleSheet("""
                    QCheckBox {
                        color: #eab308;
                        font-size: 13px;
                        padding: 6px 0;
                        spacing: 10px;
                    }
                    QCheckBox::indicator {
                        width: 16px;
                        height: 16px;
                    }
                    QCheckBox::indicator:unchecked {
                        background-color: #27272a;
                        border: 1px solid #eab308;
                        border-radius: 3px;
                    }
                    QCheckBox::indicator:checked {
                        background-color: #eab308;
                        border: 1px solid #eab308;
                        border-radius: 3px;
                    }
                """)
            else:
                checkbox.setStyleSheet("""
                    QCheckBox {
                        color: #ffffff;
                        font-size: 13px;
                        padding: 6px 0;
                        spacing: 10px;
                    }
                    QCheckBox::indicator {
                        width: 16px;
                        height: 16px;
                    }
                    QCheckBox::indicator:unchecked {
                        background-color: #27272a;
                        border: 1px solid #71717a;
                        border-radius: 3px;
                    }
                    QCheckBox::indicator:checked {
                        background-color: #ffffff;
                        border: 1px solid #ffffff;
                        border-radius: 3px;
                    }
                """)
            
            self.link_checkboxes.append((checkbox, link))
            self.scroll_layout.addWidget(checkbox)
            
        layout.addWidget(links_group)
        
        selection_layout = QHBoxLayout()
        
        select_all_btn = GamingButton("Select All", "secondary")
        select_all_btn.clicked.connect(self.select_all_links)
        selection_layout.addWidget(select_all_btn)
        
        deselect_all_btn = GamingButton("Deselect All", "secondary")
        deselect_all_btn.clicked.connect(self.deselect_all_links)
        selection_layout.addWidget(deselect_all_btn)
        
        layout.addLayout(selection_layout)
        
        self.progress_bar = GamingProgressBar()
        self.progress_bar.setVisible(False)
        layout.addWidget(self.progress_bar)
        
        self.status_label = QLabel("Ready to download")
        self.status_label.setStyleSheet("color: #a1a1aa; font-size: 12px; padding: 6px 0;")
        layout.addWidget(self.status_label)
        
        self.download_info = QLabel("")
        self.download_info.setStyleSheet("color: #71717a; font-size: 11px; padding: 4px 0;")
        layout.addWidget(self.download_info)
        
        button_layout = QHBoxLayout()
        
        self.download_btn = GamingButton("Start Download", "primary")
        self.download_btn.clicked.connect(self.start_download)
        button_layout.addWidget(self.download_btn)
        
        self.stop_btn = GamingButton("Stop", "danger")
        self.stop_btn.setVisible(False)
        self.stop_btn.clicked.connect(self.stop_download)
        button_layout.addWidget(self.stop_btn)
        
        self.resume_info_btn = GamingButton("Help", "secondary")
        self.resume_info_btn.clicked.connect(self.show_resume_info)
        self.resume_info_btn.setMaximumWidth(120)
        button_layout.addWidget(self.resume_info_btn)
        
        close_btn = GamingButton("Close", "secondary")
        close_btn.clicked.connect(self.close)
        button_layout.addWidget(close_btn)
        
        layout.addLayout(button_layout)
        
    def apply_gaming_theme(self):
        self.setStyleSheet("""
            QDialog {
                background-color: #0d0d0d;
                color: #e5e5e5;
            }
            QGroupBox {
                color: #e5e5e5;
                font-weight: normal;
                border: 1px solid #27272a;
                border-radius: 6px;
                margin-top: 10px;
                padding-top: 12px;
                background-color: #161616;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 6px 0 6px;
                color: #a1a1aa;
            }
            QScrollArea {
                background-color: #1a1a1a;
                border: 1px solid #27272a;
                border-radius: 6px;
            }
        """)
        
    def select_all_links(self):
        for checkbox, _ in self.link_checkboxes:
            checkbox.setChecked(True)
            
    def deselect_all_links(self):
        for checkbox, _ in self.link_checkboxes:
            checkbox.setChecked(False)
            
    def select_download_folder(self):
        folder = QFileDialog.getExistingDirectory(
            self,
            "Select Download Folder",
            self.download_folder,
            QFileDialog.Option.ShowDirsOnly
        )
        
        if folder:
            self.download_folder = folder
            self.folder_label.setText(f"Save to: {self.download_folder}")
            
    def get_selected_links(self) -> List[str]:
        selected_links = []
        for checkbox, link in self.link_checkboxes:
            if checkbox.isChecked():
                selected_links.append(link)
        return selected_links
        
    def start_download(self):
        selected_links = self.get_selected_links()
        
        if not selected_links:
            QMessageBox.warning(self, "No Selection", "Please select at least one file to download.")
            return
            
        if not os.path.exists(self.download_folder):
            QMessageBox.warning(self, "Invalid Folder", f"The selected download folder does not exist:\n{self.download_folder}\n\nPlease select a valid folder.")
            return
            
        if not os.access(self.download_folder, os.W_OK):
            QMessageBox.warning(self, "Invalid Folder", f"You don't have permission to write to:\n{self.download_folder}\n\nPlease select a different folder.")
            return
            
        existing_files = []
        for link in selected_links:
            # Check if this is an optional file
            link_name = link.split('/')[-1] if '/' in link else link
            if not link_name or len(link_name) < 5:
                link_name = f"download_part"
            link_name_lower = link_name.lower()
            is_optional = any(keyword in link_name_lower for keyword in ['selective', 'optional', 'bonus', 'extras', 'dlc', 'addon'])
            
            filename = extract_filename(link, self.game_name, is_optional)
            full_filepath = os.path.join(self.download_folder, filename)
            if os.path.exists(full_filepath):
                file_size = os.path.getsize(full_filepath)
                if file_size > 1024 * 1024:
                    existing_files.append(f"{filename} ({format_bytes(file_size)})")
        
        if existing_files:
            resume_msg = f"Found {len(existing_files)} existing files that will be skipped:\n\n"
            resume_msg += "\n".join(existing_files[:5])
            if len(existing_files) > 5:
                resume_msg += f"\n... and {len(existing_files) - 5} more"
            resume_msg += "\n\nDownloads will resume from where they left off for incomplete files."
            
            QMessageBox.information(self, "Resume Download", resume_msg)
            
        self.download_btn.setVisible(False)
        self.stop_btn.setVisible(True)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 100)
        
        # Get the optional flags for the selected links
        optional_flags = []
        for checkbox, link in self.link_checkboxes:
            if checkbox.isChecked():
                optional_flags.append(checkbox.is_optional)
        
        self.download_thread = DownloadThread(selected_links, self.game_name, self.download_folder, optional_flags)
        self.download_thread.progress.connect(self.update_progress)
        self.download_thread.finished.connect(self.download_finished)
        self.download_thread.start()
        
    def stop_download(self):
        if self.download_thread and self.download_thread.isRunning():
            reply = QMessageBox.question(
                self, "Stop Download", 
                "Are you sure you want to stop the download?\n\n"
                "Completed files will be saved. Incomplete files can be resumed later.",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            
            if reply == QMessageBox.StandardButton.Yes:
                self.download_thread.stop()
                self.download_thread.wait(3000)  # Wait up to 3 seconds
                self.reset_ui()
                self.status_label.setText("Download stopped by user")
                
                # Show summary of what was completed
                if hasattr(self.download_thread, 'completed_files'):
                    completed_count = len(self.download_thread.completed_files)
                    partial_count = len(self.download_thread.partial_files)
                    if completed_count > 0:
                        QMessageBox.information(
                            self, "Download Stopped",
                            f"Download stopped successfully!\n\n"
                            f"✅ {completed_count} files completed\n"
                            f"⏸️ {partial_count} files partial (can be resumed)\n\n"
                            f"To resume, just start the download again."
                        )
        
    def update_progress(self, message: str, progress: int, downloaded: int, total: int):
        self.status_label.setText(message)
        
        if progress > 0:
            self.progress_bar.setValue(progress)
            
        if downloaded > 0 and total > 0:
            downloaded_mb = downloaded / (1024 * 1024)
            total_mb = total / (1024 * 1024)
            self.download_info.setText(f"Downloaded: {downloaded_mb:.1f} MB / {total_mb:.1f} MB")
        
    def download_finished(self, success: bool, message: str):
        self.reset_ui()
        
        if success:
            QMessageBox.information(self, "Success", message)
        else:
            QMessageBox.critical(self, "Error", message)
            
    def reset_ui(self):
        self.download_btn.setVisible(True)
        self.stop_btn.setVisible(False)
        self.progress_bar.setVisible(False)
        self.download_info.setText("")
        
    def closeEvent(self, event):
        if self.download_thread and self.download_thread.isRunning():
            reply = QMessageBox.question(
                self, "Download in Progress", 
                "Downloads are still running. Stop and close?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.No:
                event.ignore()
                return
            self.download_thread.stop()
            
        event.accept()
        
    def show_resume_info(self):
        """Show information about resume functionality"""
        info_text = """
        <h3>Select Game Parts</h3>

        <p><b>How it works:</b></p>
        <ul>
            <li>✅ <b>White files:</b> Required game parts (will be renamed with game name)</li>
            <li>🟡 <b>Yellow files:</b> Optional parts (keep original link names)</li>
            <li>⏸️ <b>Select the important parts</b> to download first</li>
            <li>🔄 <b>Then you can download the rest later (if needed)</b></li>
        </ul>

        <p><b>File naming:</b></p>
        <ul>
            <li>Required files: <code>GameName_part.zip</code></li>
            <li>Optional files: <code>original_link_name.zip</code></li>
        </ul>
        """
        
        msg = QMessageBox()
        msg.setWindowTitle("Parts Download Help")
        msg.setTextFormat(Qt.TextFormat.RichText)
        msg.setText(info_text)
        msg.setIcon(QMessageBox.Icon.Information)
        msg.exec()


class GameInfoPage(QWidget):
    def __init__(self, game_name: str, game_url: str, parent=None):
        super().__init__(parent)
        self.game_name = game_name
        self.game_url = game_url
        self.parent_app = parent
        self.game_description = ""
        self.system_requirements = ""
        self.screenshots = []

        self.setup_ui()
        self.apply_gaming_theme()

    def setup_ui(self):
        main_widget = QWidget()
        self.main_layout = QVBoxLayout(main_widget)
        
        scroll_area = QScrollArea()
        scroll_area.setWidget(main_widget)
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        
        layout = QVBoxLayout()
        self.setLayout(layout)
        layout.addWidget(scroll_area)

        header_widget = QWidget()
        header_widget.setStyleSheet("background-color: #161616; border: 1px solid #27272a; border-radius: 8px; margin: 6px;")
        header_layout = QVBoxLayout(header_widget)

        top_header = QHBoxLayout()
        back_btn = GamingButton("← Back to Search", "secondary")
        back_btn.clicked.connect(self.go_back_to_search)
        back_btn.setMaximumWidth(140)
        top_header.addWidget(back_btn)
        top_header.addStretch()
        header_layout.addLayout(top_header)

        title = QLabel(self.game_name)
        title.setFont(QFont("Segoe UI", 20, QFont.Weight.Medium))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("color: #e5e5e5; margin: 8px; padding: 8px;")
        header_layout.addWidget(title)
        
        subtitle = QLabel("Download options")
        subtitle.setFont(QFont("Segoe UI", 12))
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("color: #71717a; margin-bottom: 12px;")
        header_layout.addWidget(subtitle)
        
        self.main_layout.addWidget(header_widget)

        hero_widget = QWidget()
        hero_widget.setStyleSheet("background-color: #161616; border: 1px solid #27272a; border-radius: 8px; margin: 6px; padding: 16px;")
        hero_layout = QHBoxLayout(hero_widget)
        
        image_container = QWidget()
        image_layout = QVBoxLayout(image_container)
        
        self.game_image = QLabel()
        self.game_image.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.game_image.setMinimumSize(400, 250)
        self.game_image.setMaximumSize(500, 350)
        self.game_image.setStyleSheet("border: 1px solid #27272a; border-radius: 6px; background-color: #1a1a1a;")

        placeholder = QPixmap(400, 250)
        placeholder.fill(Qt.GlobalColor.darkGray)
        self.game_image.setPixmap(placeholder)
        
        image_layout.addWidget(self.game_image)
        hero_layout.addWidget(image_container)

        details_container = QWidget()
        details_layout = QVBoxLayout(details_container)
        
        info_group = QGroupBox("Game Information")
        info_group.setFont(QFont("Segoe UI", 11, QFont.Weight.Medium))
        info_layout = QVBoxLayout(info_group)
         
        genre_label = QLabel("Genre: Action, Adventure, RPG")
        genre_label.setStyleSheet("color: #a1a1aa; font-size: 12px; padding: 4px 0;")
        info_layout.addWidget(genre_label)
        
        release_label = QLabel("Release Date: 2023")
        release_label.setStyleSheet("color: #a1a1aa; font-size: 12px; padding: 4px 0;")
        info_layout.addWidget(release_label)
        
        developer_label = QLabel("Developer: Premium Studios")
        developer_label.setStyleSheet("color: #a1a1aa; font-size: 12px; padding: 4px 0;")
        info_layout.addWidget(developer_label)
        
        details_layout.addWidget(info_group)
        
        req_group = QGroupBox("System Requirements")
        req_group.setFont(QFont("Segoe UI", 11, QFont.Weight.Medium))
        req_layout = QVBoxLayout(req_group)
        
        req_text = QLabel("• OS: Windows 10/11\n• Processor: Intel i5 or equivalent\n• Memory: 8 GB RAM\n• Graphics: GTX 1060 or equivalent\n• Storage: 50 GB available space")
        req_text.setStyleSheet("color: #71717a; font-size: 11px; padding: 8px 0;")
        req_text.setWordWrap(True)
        req_layout.addWidget(req_text)
        details_layout.addWidget(req_group)
        
        self.button_layout = QVBoxLayout()
        
        self.extract_btn = GamingButton("Download Game", "primary")
        self.extract_btn.setMinimumHeight(44)
        self.extract_btn.clicked.connect(self.extract_links)
        self.button_layout.addWidget(self.extract_btn)
        
        self.progress_bar = GamingProgressBar()
        self.progress_bar.setVisible(False)
        self.button_layout.addWidget(self.progress_bar)
        
        self.status_label = QLabel("Ready to download your game")
        self.status_label.setStyleSheet("color: #71717a; font-size: 12px; padding: 8px 0; text-align: center;")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.button_layout.addWidget(self.status_label)
        
        details_layout.addLayout(self.button_layout)
        hero_layout.addWidget(details_container)
        
        self.main_layout.addWidget(hero_widget)


        QTimer.singleShot(1000, self.load_content_from_html)

    def load_content_from_html(self):
        try:
            r = requests.get(self.game_url, timeout=5)
            r.raise_for_status()
            soup = BeautifulSoup(r.text, "html.parser")
            img_tag = soup.find("img")
            if img_tag:
                img_url = img_tag["src"]
                img_resp = requests.get(img_url, timeout=5)
                img_resp.raise_for_status()
                pixmap = QPixmap()
                pixmap.loadFromData(img_resp.content)
                self.game_image.setPixmap(
                    pixmap.scaled(450, 300, Qt.AspectRatioMode.KeepAspectRatio)
                )
            else:
                self.game_image.setText("⚠️ No image found in HTML")
        except Exception as e:
            self.game_image.setText(f"⚠️ Failed to load image: {e}")
        
    def apply_gaming_theme(self):
        self.setStyleSheet("""
            QWidget {
                background-color: #0d0d0d;
                color: #e5e5e5;
            }
            QGroupBox {
                color: #e5e5e5;
                font-weight: normal;
                border: 1px solid #27272a;
                border-radius: 6px;
                margin-top: 10px;
                padding-top: 12px;
                background-color: #161616;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 6px 0 6px;
                color: #a1a1aa;
            }
            QScrollArea {
                border: none;
                background: transparent;
            }
            QScrollBar:vertical {
                background-color: #1a1a1a;
                width: 10px;
                border-radius: 5px;
            }
            QScrollBar::handle:vertical {
                background-color: #3f3f46;
                border-radius: 5px;
                min-height: 24px;
            }
            QScrollBar::handle:vertical:hover {
                background-color: #52525b;
            }
        """)
        
    def go_back_to_search(self):
        if self.parent_app:
            self.parent_app.show_search_page()
        
    def extract_links(self):
        self.extract_btn.setEnabled(False)
        self.progress_bar.setVisible(True)
        self.progress_bar.setRange(0, 0)
        self.status_label.setText("Extracting download links from webpage...")
        

        self.extraction_thread = LinkExtractionThread(self.game_url)
        self.extraction_thread.finished.connect(self.on_extraction_finished)
        self.extraction_thread.start()
        
    def on_extraction_finished(self, success: bool, links: List[str], error_message: str):
        self.progress_bar.setVisible(False)
        self.extract_btn.setEnabled(True)
        
        if success and links:
            self.status_label.setText(f"Found {len(links)} download links!")
            

            dialog = DownloadDialog(self.game_name, links, self)
            dialog.exec()
        elif success and not links:
            self.status_label.setText("No download links found")
            QMessageBox.warning(self, "No Links", "No download links were found for this game.")
        else:
            self.status_label.setText("Error occurred while extracting links")
            QMessageBox.critical(self, "Error", f"Failed to extract links:\n{error_message}")


class GameSearchApp(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("RA : Game Downloader")
        self.setGeometry(250, 200, 1000, 800)
        self.setMinimumSize(1000, 800)
        self.games = []
        self.game_names = []
        
        self.setup_ui()
        self.apply_gaming_theme()
        self.load_game_data()
        
    def setup_ui(self):

        main_layout = QVBoxLayout()
        self.setLayout(main_layout)
        

        self.stacked_widget = QStackedWidget()
        main_layout.addWidget(self.stacked_widget)
        

        self.create_search_page()
        
    def create_search_page(self):
        self.search_page = QWidget()
        layout = QVBoxLayout()
        self.search_page.setLayout(layout)
        

        title = QLabel("RA : Game Downloader")
        title.setFont(QFont("Segoe UI", 20, QFont.Weight.Medium))
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("""
            color: #e5e5e5;
            margin: 16px 0;
            padding: 16px;
            background-color: #161616;
            border: 1px solid #27272a;
            border-radius: 8px;
        """)
        layout.addWidget(title)
        

        subtitle = QLabel("Search and download games")
        subtitle.setFont(QFont("Segoe UI", 12))
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("color: #71717a; margin-bottom: 16px;")
        layout.addWidget(subtitle)
        

        search_group = QGroupBox("Game Search")
        search_group.setFont(QFont("Segoe UI", 11, QFont.Weight.Medium))
        search_layout = QVBoxLayout(search_group)
        
        self.search_input = QLineEdit()
        self.search_input.setPlaceholderText("Type game name (e.g. cyberpunk, witcher, gta)")
        self.search_input.setMinimumHeight(42)
        self.search_input.setFont(QFont("Segoe UI", 12))
        self.search_input.setStyleSheet("""
            QLineEdit {
                padding: 10px 14px;
                font-size: 13px;
                background-color: #1a1a1a;
                border: 1px solid #27272a;
                border-radius: 6px;
                color: #e5e5e5;
            }
            QLineEdit:focus {
                border-color: #3b82f6;
            }
            QLineEdit::placeholder {
                color: #52525b;
            }
        """)
        search_layout.addWidget(self.search_input)
        
        layout.addWidget(search_group)
        

        results_group = QGroupBox("Search Results")
        results_group.setFont(QFont("Segoe UI", 11, QFont.Weight.Medium))
        results_layout = QVBoxLayout(results_group)
        
        self.suggestion_list = QListWidget()
        self.suggestion_list.setStyleSheet("""
            QListWidget {
                background-color: #1a1a1a;
                border: 1px solid #27272a;
                border-radius: 6px;
                font-size: 13px;
                color: #e5e5e5;
            }
            QListWidget::item {
                padding: 10px 12px;
                border-bottom: 1px solid #27272a;
            }
            QListWidget::item:hover {
                background-color: #27272a;
            }
            QListWidget::item:selected {
                background-color: #3b82f6;
                color: #ffffff;
            }
        """)
        results_layout.addWidget(self.suggestion_list)
        
        layout.addWidget(results_group)
        

        self.status_label = QLabel("Ready to search for games")
        self.status_label.setStyleSheet("""
            color: #71717a;
            font-size: 12px;
            padding: 8px 0;
            margin: 4px 0;
        """)
        layout.addWidget(self.status_label)
        

        bottom_buttons_layout = QHBoxLayout()
        

        about_btn = GamingButton("About", "secondary")
        about_btn.clicked.connect(self.show_about)
        bottom_buttons_layout.addWidget(about_btn)
        

        website_btn = GamingButton("Visit Website", "secondary")
        website_btn.clicked.connect(self.open_website)
        bottom_buttons_layout.addWidget(website_btn)
        
        layout.addLayout(bottom_buttons_layout)
        

        self.search_input.textChanged.connect(self.update_suggestions)
        self.suggestion_list.itemClicked.connect(self.show_game_info)
        self.suggestion_list.itemDoubleClicked.connect(self.show_game_info)
        

        self.stacked_widget.addWidget(self.search_page)
        
    def apply_gaming_theme(self):
        self.setStyleSheet("""
            QWidget {
                background-color: #0d0d0d;
                color: #e5e5e5;
            }
            QGroupBox {
                color: #e5e5e5;
                font-weight: normal;
                border: 1px solid #27272a;
                border-radius: 8px;
                margin-top: 12px;
                padding-top: 14px;
                background-color: #161616;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                left: 12px;
                padding: 0 8px 0 8px;
                color: #a1a1aa;
            }
        """)
        
    def load_game_data(self):
        """Load game data from JSON file"""
        
        def resource_path(relative_path):
            """ Get absolute path to resource, works for dev and for PyInstaller """
            if hasattr(sys, '_MEIPASS'):
                return os.path.join(sys._MEIPASS, relative_path)
            else:
                return os.path.join(os.path.abspath("."), relative_path)

        json_path = resource_path("game_list.json")
        json_file = json_path
        if not os.path.exists(json_file):
            self.status_label.setText("Game database not found - Please add game_list.json")
            QMessageBox.warning(
                self, "Database Missing", 
                f"The game database file '{json_file}' was not found.\n"
                "Please ensure the file exists in the same directory."
            )
            # Create sample data for testing
            self.create_sample_data()
            return
            
        try:
            with open(json_file, "r", encoding="utf-8") as f:
                self.games = json.load(f)
                
            self.game_names = [self.extract_name(game.get("name", "")) for game in self.games]
            self.status_label.setText(f"Loaded {len(self.games)} games from database")
            
        except json.JSONDecodeError as e:
            self.status_label.setText("Invalid JSON file format")
            QMessageBox.critical(
                self, "JSON Error", 
                f"Error parsing the game database:\n{str(e)}"
            )
            self.create_sample_data()
        except Exception as e:
            self.status_label.setText("Error loading database")
            QMessageBox.critical(
                self, "Load Error", 
                f"Error loading game database:\n{str(e)}"
            )
            self.create_sample_data()
            
    def create_sample_data(self):
        """Create sample data for testing when JSON file is missing"""
        self.games = [
            {"name": "cyberpunk-2077-v2-1-phantom-liberty"},
            {"name": "the-witcher-3-wild-hunt-complete-edition"},
            {"name": "grand-theft-auto-v-premium-edition"},
            {"name": "red-dead-redemption-2"},
            {"name": "assassins-creed-valhalla-complete-edition"},
            {"name": "call-of-duty-modern-warfare-ii-2022"},
            {"name": "resident-evil-4-remake"},
            {"name": "hogwarts-legacy"},
            {"name": "spider-man-remastered"},
            {"name": "god-of-war-2018"}
        ]
        self.game_names = [self.extract_name(game["name"]) for game in self.games]
        self.status_label.setText("Using sample game data (10 games)")
            
    def extract_name(self, url_path: str) -> str:
        """Extract readable game name from URL path"""
        if not url_path:
            return "Unknown Game"
            
        try:
            # Remove URL prefix if present
            if url_path.startswith('http'):
                path = urlparse(url_path).path
            else:
                path = url_path
                
            # Clean up the path
            name = path.strip("/").replace("-", " ").replace("_", " ")
            
            # Handle version numbers and editions
            name = re.sub(r'\bv\d+[\.\d]*\b', '', name)  # Remove version numbers
            name = re.sub(r'\b\d{4}\b', '', name)  # Remove years
            name = re.sub(r'\s+', ' ', name)  # Multiple spaces to single
            
            # Capitalize words properly
            words = name.split()
            capitalized_words = []
            
            for word in words:
                if word.lower() in ['of', 'the', 'and', 'in', 'on', 'at', 'to', 'for', 'with']:
                    capitalized_words.append(word.lower())
                else:
                    capitalized_words.append(word.capitalize())
            
            result = " ".join(capitalized_words)
            return result.strip() if result.strip() else "Unknown Game"
            
        except Exception:
            return url_path.replace("-", " ").replace("_", " ").title()
            
    def update_suggestions(self, text: str):
        """Update suggestion list based on search text"""
        self.suggestion_list.clear()
        
        if not text.strip():
            self.status_label.setText("Ready to search for games")
            return
            
        text_lower = text.lower().strip()
        matches = []
        
        # Search in game names
        for i, name in enumerate(self.game_names):
            if text_lower in name.lower():
                matches.append((name, self.games[i].get("name", "")))
                
        if matches:
            # Sort matches by relevance (exact matches first)
            matches.sort(key=lambda x: (
                0 if x[0].lower().startswith(text_lower) else 1,
                len(x[0])
            ))
            
            # Limit results to prevent UI lag
            for name, url_path in matches[:30]:
                item = QListWidgetItem(f"{name}")
                item.setData(Qt.ItemDataRole.UserRole, url_path)
                # Add tooltip with full path
                item.setToolTip(f"Path: {url_path}")
                self.suggestion_list.addItem(item)
                
            self.status_label.setText(f"Found {len(matches)} games matching '{text}'")
        else:
            self.status_label.setText(f"No games found matching '{text}'")
            
    def show_search_page(self):
        """Show the search page"""
        self.stacked_widget.setCurrentWidget(self.search_page)
        
    def show_game_info(self, item: QListWidgetItem):
        """Show game information page"""
        game_name = item.text()
        game_path = item.data(Qt.ItemDataRole.UserRole)
        
        # Construct full URL
        if game_path.startswith('http'):
            game_url = game_path
        else:
            game_url = f"https://fitgirl-repacks.site/{game_path.lstrip('/')}"
            
        # Create game info page
        game_info_page = GameInfoPage(game_name, game_url, self)
        
        # Add to stacked widget
        self.stacked_widget.addWidget(game_info_page)
        self.stacked_widget.setCurrentWidget(game_info_page)
        
        self.status_label.setText(f"Viewing details for: {game_path}")
        
    def show_about(self):
        """Show about dialog"""
        about_text = """
        <h2>RA : Game Downloader v""" + __version__ + """</h2>
        <p>Download your favorite games with style!</p>
        <p>website: <a href="https://rezaafrasyabi.com">https://rezaafrasyabi.com</a></p>
        
        <p><b>Developer:</b> Reza Afrasyabi</p>
        <p><b>Version:</b> """ + __version__ + """</p>
        <p>Made with love ❤️</p>
        """
        
        msg = QMessageBox()
        msg.setWindowTitle("About RA : Game Downloader")
        msg.setTextFormat(Qt.TextFormat.RichText)
        msg.setText(about_text)
        msg.setIcon(QMessageBox.Icon.Information)
        msg.exec()
        
    def open_website(self):
        """Open the developer's website"""
        import webbrowser
        try:
            webbrowser.open("https://rezaafrasyabi.com")
        except Exception as e:
            QMessageBox.warning(
                self, "Error", 
                f"Failed to open website:\n{str(e)}\n\n"
                "Please visit: https://rezaafrasyabi.com"
            )


def format_bytes(bytes_value):
    if bytes_value == 0:
        return "0 B"
    
    sizes = ['B', 'KB', 'MB', 'GB', 'TB']
    i = 0
    
    while bytes_value >= 1024 and i < len(sizes) - 1:
        bytes_value /= 1024.0
        i += 1
        
    return f"{bytes_value:.1f} {sizes[i]}"


def main():
    app = QApplication(sys.argv)
    app.setApplicationName("RA : Game Downloader")
    app.setApplicationVersion(__version__)
    app.setOrganizationName("Gaming Tools")
    app.setStyle('Fusion')
    dark_palette = QPalette()
    dark_palette.setColor(QPalette.ColorRole.Window, QColor(13, 13, 13))
    dark_palette.setColor(QPalette.ColorRole.WindowText, QColor(229, 229, 229))
    dark_palette.setColor(QPalette.ColorRole.Base, QColor(22, 22, 22))
    dark_palette.setColor(QPalette.ColorRole.AlternateBase, QColor(26, 26, 26))
    dark_palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(26, 26, 26))
    dark_palette.setColor(QPalette.ColorRole.ToolTipText, QColor(229, 229, 229))
    dark_palette.setColor(QPalette.ColorRole.Text, QColor(229, 229, 229))
    dark_palette.setColor(QPalette.ColorRole.Button, QColor(33, 33, 33))
    dark_palette.setColor(QPalette.ColorRole.ButtonText, QColor(229, 229, 229))
    dark_palette.setColor(QPalette.ColorRole.BrightText, QColor(239, 68, 68))
    dark_palette.setColor(QPalette.ColorRole.Link, QColor(59, 130, 246))
    dark_palette.setColor(QPalette.ColorRole.Highlight, QColor(59, 130, 246))
    dark_palette.setColor(QPalette.ColorRole.HighlightedText, QColor(255, 255, 255))
    app.setPalette(dark_palette)
    try:
        window = GameSearchApp()
        window.show()
        QTimer.singleShot(1000, lambda: QMessageBox.information(
            window, "Welcome!", 
            "Welcome to RA : Game Downloader v" + __version__ + "!\n\n"
            "Search for games by typing in the search box\n"
            "Click on a game to view download options\n"
            "Select files and start downloading\n\n"
            "Enjoy gaming!\n"
            "Visit https://rezaafrasyabi.com for more information."
        ))
        
    except Exception as e:
        QMessageBox.critical(None, "Startup Error", f"Failed to start application:\n{str(e)}")
        sys.exit(1)
    sys.exit(app.exec())

if __name__ == "__main__":
    main()
