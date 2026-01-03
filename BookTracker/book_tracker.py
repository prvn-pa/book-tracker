import sys
import os
import csv
import shutil
import datetime
import urllib.request
import json
import subprocess
from PyQt6.QtWidgets import (QApplication, QMainWindow, QWidget, QVBoxLayout, 
                             QHBoxLayout, QLabel, QPushButton, QTabWidget, 
                             QCalendarWidget, QTableWidget, QTableWidgetItem, 
                             QHeaderView, QFormLayout, QLineEdit, QTextEdit, 
                             QDateEdit, QComboBox, QFileDialog, QDialog, 
                             QMessageBox, QSpinBox, QProgressBar, QFrame, QSizePolicy, 
                             QAbstractItemView, QScrollArea)
from PyQt6.QtCore import Qt, QDate, QSize, QPointF, QRectF, QThread, pyqtSignal
from PyQt6.QtGui import QPainter, QPolygonF, QColor, QBrush, QPen, QFont, QAction, QPalette, QIcon, QPixmap

# --- Constants & Config ---
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
ASSETS_DIR = os.path.join(BASE_DIR,"assets")
DATA_DIR = os.path.join(BASE_DIR,"BookTrackerData")
CSV_FILE = os.path.join(DATA_DIR, "books.csv")
NOTES_DIR = os.path.join(DATA_DIR, "notes")
COVERS_DIR = os.path.join(DATA_DIR, "covers")

CATEGORIES = ["Want to Read", "Currently Reading", "Read"]
SYNC_CONFIG = os.path.join(DATA_DIR, "sync_config.json")

# --- Styling ---
DARK_STYLESHEET = """
    QMainWindow { background-color: #121212; }
    QWidget { color: #E1E1E1; font-family: 'Roboto', 'Segoe UI', sans-serif; font-size: 14px; }
    
    QTabWidget::pane { border: 1px solid #333; background: #121212; border-radius: 8px; margin-top: -1px; }
    QTabBar::tab {
        background-color: #1E1E1E;
        padding: 12px 24px;
        border-top-left-radius: 4px;
        border-top-right-radius: 4px;
        color: #999;
    }
    QTabBar::tab:selected { 
        background-color: #333; 
        color: #2196F3;
        border-bottom: 2px solid #2196F3; 
    }
    
    QLineEdit, QTextEdit, QDateEdit, QComboBox, QSpinBox {
        background-color: #1E1E1E;
        border: 1px solid #333;
        border-radius: 4px;
        padding: 10px;
        color: #FFFFFF;
    }
    QLineEdit:focus { border: 1px solid #2196F3; }
    
    QPushButton {
        background-color: #2196F3;
        color: #FFFFFF;
        border: none;
        padding: 10px 20px;
        border-radius: 4px;
        font-weight: bold;
    }
    QPushButton:hover { background-color: #1E88E5; }
    
    QFrame { background-color: #1E1E1E; border: 1px solid #333; border-radius: 8px; }
    QProgressBar { border: none; background-color: #333; height: 6px; border-radius: 3px; }
    QProgressBar::chunk { background-color: #2196F3; border-radius: 3px; }
"""

# --- Helper Functions ---
def ensure_directories():
    for d in [DATA_DIR, NOTES_DIR, COVERS_DIR, ASSETS_DIR]:
        if not os.path.exists(d):
            os.makedirs(d)
    
    if not os.path.exists(CSV_FILE):
        with open(CSV_FILE, mode='w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            writer.writerow([
                "id", "timestamp", "title", "author", "cover_file", "category", 
                "rating", "total_pages", "current_page", 
                "start_date", "end_date", "notes_file"
            ])
    gi = os.path.join(DATA_DIR, ".gitignore") # Modified from here
    if not os.path.exists(gi):
        with open(gi, "w") as f: f.write("sync_config.json\n") #to here

def load_books():
    books = []
    if os.path.exists(CSV_FILE):
        try:
            with open(CSV_FILE, mode='r', newline='', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    books.append(row)
        except Exception as e:
            print(f"Error loading DB: {e}")
    return books

def save_all_books(books):
    with open(CSV_FILE, mode='w', newline='', encoding='utf-8') as f:
        fieldnames = [
            "id", "timestamp", "title", "author", "cover_file", "category", 
            "rating", "total_pages", "current_page", 
            "start_date", "end_date", "notes_file"
        ]
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(books)

    auto_push_changes()
    
def get_image_pixmap(filename, width=None, height=None):
    if not filename:
        return QPixmap()
    path = os.path.join(COVERS_DIR, filename)
    if os.path.exists(path):
        pix = QPixmap(path)
        if width and height:
            return pix.scaled(width, height, Qt.AspectRatioMode.KeepAspectRatioByExpanding, Qt.TransformationMode.SmoothTransformation)
        return pix
    return QPixmap()
    
    auto_push_changes()
    
def auto_push_changes():
    if not os.path.exists(SYNC_CONFIG):
        return False, "Not configured"

    with open(SYNC_CONFIG, "r") as f:
        config = json.load(f)

    url = config.get("repo_url")
    token = config.get("token")

    if not url or not token:
        return False, "Missing credentials"

    auth_url = url.replace("https://", f"https://{token}@")

    def git(args):
        return subprocess.run(
            ["git"] + args,
            cwd=DATA_DIR,
            capture_output=True,
            text=True
        )

    if not os.path.exists(os.path.join(DATA_DIR, ".git")):
        git(["init"])

    git(["remote", "remove", "origin"])
    git(["remote", "add", "origin", auth_url])
    git(["add", "."])

    commit = git(["commit", "-m", f"Sync {datetime.datetime.now()}"])
    push = git(["push", "-u", "origin", "HEAD"])

    if push.returncode != 0:
        return False, push.stderr.strip()

    # Save last sync time
    config["last_sync"] = datetime.datetime.now().isoformat()
    config["authorized"] = True
    with open(SYNC_CONFIG, "w") as f:
        json.dump(config, f, indent=2)

    return True, "Sync successful"


    
# --- Custom Widgets ---

class StarRating(QWidget):
    def __init__(self, rating=0.0, editable=True, parent=None):
        super().__init__(parent)
        self.rating = float(rating)
        self.editable = editable
        self.max_stars = 5
        self.setMinimumSize(150, 40)
        self.setMouseTracking(True)
        # Transparent background for custom widget in dark mode
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        star_width = self.width() / self.max_stars
        height = self.height()
        
        for i in range(self.max_stars):
            x = i * star_width
            # Determine fill for this star
            if self.rating >= i + 1:
                fill = 1.0
            elif self.rating > i:
                fill = self.rating - i
            else:
                fill = 0.0
            
            self.draw_star(painter, x, 0, star_width, height, fill)

    def draw_star(self, painter, x, y, w, h, fill_pct):
        cx = x + w / 2
        cy = y + h / 2
        r = min(w, h) * 0.35 # Slightly smaller for elegance
        
        points = []
        import math
        for i in range(5):
            angle = math.radians(90 + i * 144)
            px = cx - r * math.cos(angle)
            py = cy - r * math.sin(angle)
            points.append(QPointF(px, py))
        
        polygon = QPolygonF(points)
        
        # Draw empty background star
        painter.setPen(QPen(QColor("#555555"), 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawPolygon(polygon)
        
        # Draw filled part
        if fill_pct > 0:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QBrush(QColor("#FFD700"))) # Gold
            
            if fill_pct == 1.0:
                painter.drawPolygon(polygon)
            else:
                rect = QRectF(x, y, w * fill_pct, h)
                painter.save()
                painter.setClipRect(rect)
                painter.drawPolygon(polygon)
                painter.restore()

    def mousePressEvent(self, event):
        if not self.editable: return
        width_per_star = self.width() / self.max_stars
        click_x = event.pos().x()
        star_index = int(click_x // width_per_star)
        remainder = (click_x % width_per_star) / width_per_star
        
        if remainder < 0.5:
            new_rating = star_index + 0.5
        else:
            new_rating = star_index + 1.0
        self.rating = max(0.0, min(5.0, new_rating))
        self.update()
    
    def get_rating(self): return self.rating

class BookForm(QDialog):
    def __init__(self, parent=None, book_data=None, default_category=None):
        super().__init__(parent)
        self.setWindowTitle("Book Details")
        self.resize(600, 750)
        self.book_data = book_data
        self.is_new = book_data is None
        self.downloaded_cover_filename = ""
        
        layout = QVBoxLayout()
        form_layout = QFormLayout()
        form_layout.setSpacing(15)

        # Fields
        self.title_edit = QLineEdit()
        self.author_edit = QLineEdit()
        
        # Cover Image Handling
        self.url_edit = QLineEdit()
        self.url_edit.setPlaceholderText("Paste Image URL here...")
        self.download_btn = QPushButton("Download Cover")
        self.download_btn.clicked.connect(self.download_cover)
        self.cover_preview = QLabel("No Cover")
        self.cover_preview.setFixedSize(100, 150)
        self.cover_preview.setStyleSheet("border: 1px dashed #555; background: #252525;")
        self.cover_preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.cover_preview.setScaledContents(True)
        
        self.category_combo = QComboBox()
        self.category_combo.addItems(CATEGORIES)
        self.category_combo.currentTextChanged.connect(self.update_date_visibility)

        self.rating_widget = StarRating(editable=True)
        
        self.total_pages_spin = QSpinBox()
        self.total_pages_spin.setRange(1, 10000)
        self.total_pages_spin.setValue(300)
        
        self.current_page_spin = QSpinBox()
        self.current_page_spin.setRange(0, 10000)
        
        self.start_date_edit = QDateEdit(QDate.currentDate())
        self.start_date_edit.setCalendarPopup(True)
        
        self.end_date_edit = QDateEdit(QDate.currentDate())
        self.end_date_edit.setCalendarPopup(True)
        
        self.notes_edit = QTextEdit()
        self.notes_edit.setPlaceholderText("Markdown notes here...")

        # Assemble Form
        form_layout.addRow("Title:", self.title_edit)
        form_layout.addRow("Author:", self.author_edit)
        
        cover_layout = QVBoxLayout()
        url_layout = QHBoxLayout()
        url_layout.addWidget(self.url_edit)
        url_layout.addWidget(self.download_btn)
        cover_layout.addLayout(url_layout)
        cover_layout.addWidget(self.cover_preview)
        form_layout.addRow("Cover:", cover_layout)
        
        form_layout.addRow("Category:", self.category_combo)
        form_layout.addRow("Rating:", self.rating_widget)
        
        pages_layout = QHBoxLayout()
        pages_layout.addWidget(QLabel("Current:"))
        pages_layout.addWidget(self.current_page_spin)
        pages_layout.addWidget(QLabel("Total:"))
        pages_layout.addWidget(self.total_pages_spin)
        form_layout.addRow("Progress:", pages_layout)
        
        form_layout.addRow("Date Started:", self.start_date_edit)
        form_layout.addRow("Date Finished:", self.end_date_edit)
        
        layout.addLayout(form_layout)
        layout.addWidget(QLabel("Notes:"))
        layout.addWidget(self.notes_edit)
        
        # Buttons
        btn_layout = QHBoxLayout()
        save_btn = QPushButton("Save" if self.is_new else "Update")
        save_btn.clicked.connect(self.save_book)
        cancel_btn = QPushButton("Cancel")
        cancel_btn.clicked.connect(self.reject)
        cancel_btn.setStyleSheet("background-color: #555; color: white;") # Dim cancel button
        
        btn_layout.addStretch()
        btn_layout.addWidget(cancel_btn)
        btn_layout.addWidget(save_btn)
        layout.addLayout(btn_layout)
        
        self.setLayout(layout)
        
        # Populate if editing
        if self.book_data:
            self.populate_data()
        elif default_category:
            self.category_combo.setCurrentText(default_category)
            
        self.update_date_visibility()

    def download_cover(self):
        url = self.url_edit.text().strip()
        if not url:
            QMessageBox.warning(self, "Error", "Please enter a URL first.")
            return

        try:
            # Generate filename
            timestamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
            ext = "jpg" # Default fallback
            if ".png" in url.lower(): ext = "png"
            elif ".jpeg" in url.lower(): ext = "jpeg"
            
            filename = f"cover_{timestamp}.{ext}"
            save_path = os.path.join(COVERS_DIR, filename)
            
            # Change cursor to wait
            QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
            
            # Download headers to avoid 403s on some sites
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req) as response, open(save_path, 'wb') as out_file:
                shutil.copyfileobj(response, out_file)
            
            self.downloaded_cover_filename = filename
            
            # Show preview
            pix = QPixmap(save_path)
            self.cover_preview.setPixmap(pix)
            self.url_edit.setText("") # Clear input on success
            
        except Exception as e:
            QMessageBox.critical(self, "Download Failed", f"Could not download image:\n{str(e)}")
        finally:
            QApplication.restoreOverrideCursor()

    def update_date_visibility(self):
        cat = self.category_combo.currentText()
        if cat == "Want to Read":
            self.start_date_edit.setEnabled(False)
            self.end_date_edit.setEnabled(False)
        elif cat == "Currently Reading":
            self.start_date_edit.setEnabled(True)
            self.end_date_edit.setEnabled(False)
        else: # Read
            self.start_date_edit.setEnabled(True)
            self.end_date_edit.setEnabled(True)

    def populate_data(self):
        b = self.book_data
        self.title_edit.setText(b.get('title', ''))
        self.author_edit.setText(b.get('author', ''))
        
        self.downloaded_cover_filename = b.get('cover_file', '')
        if self.downloaded_cover_filename:
            path = os.path.join(COVERS_DIR, self.downloaded_cover_filename)
            if os.path.exists(path):
                self.cover_preview.setPixmap(QPixmap(path))
            
        self.category_combo.setCurrentText(b.get('category', 'Want to Read'))
        self.rating_widget.rating = float(b.get('rating', 0.0))
        self.total_pages_spin.setValue(int(b.get('total_pages', 0) or 300))
        self.current_page_spin.setValue(int(b.get('current_page', 0)))
        
        if b.get('start_date'):
            self.start_date_edit.setDate(QDate.fromString(b['start_date'], Qt.DateFormat.ISODate))
        if b.get('end_date'):
            self.end_date_edit.setDate(QDate.fromString(b['end_date'], Qt.DateFormat.ISODate))
            
        notes_path = os.path.join(NOTES_DIR, b.get('notes_file', ''))
        if os.path.exists(notes_path):
            with open(notes_path, 'r', encoding='utf-8') as f:
                self.notes_edit.setText(f.read())

    def save_book(self):
        if not self.title_edit.text():
            QMessageBox.warning(self, "Error", "Title is required!")
            return
            
        start_qdate = self.start_date_edit.date()
        end_qdate = self.end_date_edit.date()
        today = QDate.currentDate()
        cat = self.category_combo.currentText()
        
        if cat != "Want to Read":
            if start_qdate > today:
                QMessageBox.warning(self, "Error", "Start date cannot be in the future.")
                return
            if cat == "Read" and end_qdate < start_qdate:
                QMessageBox.warning(self, "Error", "End date cannot be before Start date.")
                return

        timestamp = self.book_data['timestamp'] if not self.is_new else datetime.datetime.now().strftime("%Y%m%d%H%M%S")
        notes_filename = f"{timestamp}_{self.title_edit.text()[:20].replace(' ', '_')}.md"
        
        notes_path = os.path.join(NOTES_DIR, notes_filename)
        with open(notes_path, 'w', encoding='utf-8') as f:
            f.write(self.notes_edit.toPlainText())

        new_data = {
            "id": self.book_data['id'] if not self.is_new else timestamp,
            "timestamp": timestamp,
            "title": self.title_edit.text(),
            "author": self.author_edit.text(),
            "cover_file": self.downloaded_cover_filename,
            "category": cat,
            "rating": str(self.rating_widget.get_rating()),
            "total_pages": str(self.total_pages_spin.value()),
            "current_page": str(self.current_page_spin.value()),
            "start_date": start_qdate.toString(Qt.DateFormat.ISODate) if cat != "Want to Read" else "",
            "end_date": end_qdate.toString(Qt.DateFormat.ISODate) if cat == "Read" else "",
            "notes_file": notes_filename
        }
        
        self.result_data = new_data
        msg = "Book Saved Successfully!" if self.is_new else "Book Updated Successfully!"
        QMessageBox.information(self, "Success", msg)
        self.accept()

# --- Main Tabs ---

class CalendarView(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window

        layout = QVBoxLayout(self)

        # Calendar
        self.calendar = QCalendarWidget()
        self.calendar.setGridVisible(True)
        self.calendar.selectionChanged.connect(self.on_date_selected)
        layout.addWidget(self.calendar)

        # Scrollable list of books
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)

        self.list_container = QWidget()
        self.list_layout = QVBoxLayout(self.list_container)
        self.list_layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.scroll.setWidget(self.list_container)
        layout.addWidget(self.scroll)

        # Default message
        self.default_label = QLabel("Select a date to see reading activity.")
        self.default_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.default_label)

        # Add button
        self.add_btn = QPushButton("Add New Book Entry")
        self.add_btn.clicked.connect(
            lambda: self.main_window.add_book("Currently Reading")
        )
        layout.addWidget(self.add_btn)

    def refresh(self):
        self.on_date_selected()

    def on_date_selected(self):
        selected_date = self.calendar.selectedDate()
        books = load_books()

        # Clear existing widgets
        while self.list_layout.count():
            item = self.list_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

        active_books = []

        for b in books:
            if b.get("category") != "Currently Reading":
                continue

            start_date = QDate.fromString(
                b.get("start_date", ""), Qt.DateFormat.ISODate
            )
            if not start_date.isValid():
                continue

            if start_date <= selected_date:
                active_books.append(b)

        if not active_books:
            self.default_label.setText(
                f"No reading activity on {selected_date.toString()}."
            )
            self.default_label.show()
            return

        self.default_label.hide()

        for book in active_books:
            self.list_layout.addWidget(self.make_book_card(book))

    def make_book_card(self, book):
        frame = QFrame()
        frame.setStyleSheet("""
        QFrame {
            background-color: #1e1e1e;
            border-radius: 12px;
            border: 1px solid #2a2a2a;
        }
        QFrame:hover {
            background-color: #232323;
        }
        """)


        layout = QHBoxLayout(frame)

        # Cover
        cover = QLabel()
        cover.setFixedSize(60, 90)
        cover.setScaledContents(True)

        pix = get_image_pixmap(book.get("cover_file"), 60, 90)
        if not pix.isNull():
            cover.setPixmap(pix)
        else:
            cover.setText("No Image")

        # Info
        info = QLabel(
            f"<b>{book.get('title')}</b><br>"
            f"{book.get('author')}<br>"
            f"<i>Started: {book.get('start_date')}</i>"
        )
        info.setWordWrap(True)

        # Edit button
        edit_btn = QPushButton("Edit")
        edit_btn.setFixedSize(70, 30)
        edit_btn.clicked.connect(
            lambda _, bid=book["id"]: self.main_window.edit_book(bid)
        )

        layout.addWidget(cover)
        layout.addWidget(info, 1)
        layout.addWidget(edit_btn)

        return frame


class LibraryView(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        layout = QVBoxLayout()
        
        self.tabs = QTabWidget()
        self.lists = {}
        
        for cat in CATEGORIES:
            table = QTableWidget()
            table.setColumnCount(4)
            table.setHorizontalHeaderLabels(["Book", "Author", "Rating", "Progress"])
            table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
            table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
            table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
            table.setIconSize(QSize(40, 60)) # Size for cover icons
            table.doubleClicked.connect(self.on_row_doubled_clicked)
            table.setShowGrid(False)
            
            self.lists[cat] = table
            self.tabs.addTab(table, cat)
            
        layout.addWidget(self.tabs)
        
        add_btn = QPushButton("+ Add Book to Library")
        add_btn.clicked.connect(lambda: self.main_window.add_book("Want to Read"))
        layout.addWidget(add_btn)
        self.setLayout(layout)

    def refresh(self):
        books = load_books()
        for cat, table in self.lists.items():
            table.setRowCount(0)
            cat_books = [b for b in books if b['category'] == cat]
            
            for i, b in enumerate(cat_books):
                table.insertRow(i)
                table.setRowHeight(i, 70)
                
                # Title Item with Icon
                title_item = QTableWidgetItem(b['title'])
                pix = get_image_pixmap(b.get('cover_file'))
                if not pix.isNull():
                    title_item.setIcon(QIcon(pix))
                
                table.setItem(i, 0, title_item)
                table.setItem(i, 1, QTableWidgetItem(b['author']))
                table.setItem(i, 2, QTableWidgetItem(str(b['rating'])))
                prog = f"{b.get('current_page',0)}/{b.get('total_pages', '?')}"
                table.setItem(i, 3, QTableWidgetItem(prog))
                
                table.item(i, 0).setData(Qt.ItemDataRole.UserRole, b['id'])

    def on_row_doubled_clicked(self, index):
        table = self.sender()
        item = table.item(index.row(), 0)
        book_id = item.data(Qt.ItemDataRole.UserRole)
        self.main_window.edit_book(book_id)

class TrackerView(QWidget):
    def __init__(self, main_window):
        super().__init__()
        self.main_window = main_window
        layout = QVBoxLayout()
        
        header = QHBoxLayout()
        header.addWidget(QLabel("Track Category:"))
        self.cat_selector = QComboBox()
        self.cat_selector.addItems(["Currently Reading", "Read"])
        self.cat_selector.currentTextChanged.connect(self.refresh_stats)
        header.addWidget(self.cat_selector)
        header.addStretch()
        
        layout.addLayout(header)
        
        self.stats_area = QVBoxLayout()
        self.container = QWidget()
        self.container.setLayout(self.stats_area)
        layout.addWidget(self.container)
        
        layout.addStretch()
        self.setLayout(layout)
        
    def refresh(self):
        self.refresh_stats(self.cat_selector.currentText())
        
    def refresh_stats(self, category):
        for i in reversed(range(self.stats_area.count())): 
            self.stats_area.itemAt(i).widget().setParent(None)
            
        books = load_books()
        filtered = [b for b in books if b['category'] == category]
        
        if not filtered:
            self.stats_area.addWidget(QLabel(f"No books found in '{category}'"))
            return
            
        for b in filtered:
            frame = QFrame()
            fl = QHBoxLayout() # Horizontal layout for card
            
            # Cover
            img_lbl = QLabel()
            img_lbl.setFixedSize(50, 75)
            img_lbl.setScaledContents(True)
            img_lbl.setStyleSheet("background: #333; border-radius: 4px;")
            pix = get_image_pixmap(b.get('cover_file'), 50, 75)
            if not pix.isNull():
                img_lbl.setPixmap(pix)
            fl.addWidget(img_lbl)
            
            # Info
            info_layout = QVBoxLayout()
            info_layout.setSpacing(6)
            title = QLabel(f"<b>{b['title']}</b>")
            author = QLabel(f"{b['author']}")
            author.setStyleSheet("color: #aaa; font-size: 12px;")
            info_layout.addWidget(title)
            info_layout.addWidget(author)
            
            # Progress Bar
            cur = int(b.get('current_page', 0))
            tot = int(b.get('total_pages', 1))
            pct = int((cur / tot) * 100)
            
            pbar = QProgressBar()
            pbar.setValue(pct)
            pbar.setFixedHeight(12)
            pbar.setTextVisible(False)
            pbar.setSizePolicy(
                QSizePolicy.Policy.Expanding,
                QSizePolicy.Policy.Fixed
            )
            
            pbar.setStyleSheet("""
            QProgressBar {
                background-color: #2a2a2a;
                border-radius: 6px;
                height: 12px;
            }
            QProgressBar::chunk {
                background-color: #4CAF50;
                border-radius: 6px;
            }
            """)

            info_layout.addWidget(pbar)
            info_layout.addSpacing(4)
            
            # Time Stats
            s_date = QDate.fromString(b['start_date'], Qt.DateFormat.ISODate)
            if category == "Read":
                e_date = QDate.fromString(b['end_date'], Qt.DateFormat.ISODate)
                days = s_date.daysTo(e_date)
                lbl = QLabel(f"Finished in {max(0, days)} days.")
            else:
                days = s_date.daysTo(QDate.currentDate())
                lbl = QLabel(f"Reading for {max(0, days)} days.")
            lbl.setStyleSheet("color: #0d6efd; font-size: 12px; font-weight: bold;")
            info_layout.addWidget(lbl)
            
            fl.addLayout(info_layout)
            frame.setLayout(fl)
            self.stats_area.addWidget(frame)
class SyncTab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.layout = QVBoxLayout(self)
        self.layout.setAlignment(Qt.AlignmentFlag.AlignTop)

        self.status_label = QLabel()
        self.status_label.setWordWrap(True)

        self.repo_edit = QLineEdit()
        self.token_edit = QLineEdit()
        self.token_edit.setEchoMode(QLineEdit.EchoMode.Password)

        self.save_btn = QPushButton("Authorize & Sync")
        self.save_btn.clicked.connect(self.authorize)

        self.manual_sync_btn = QPushButton("Manual Sync")
        self.manual_sync_btn.clicked.connect(self.manual_sync)

        self.edit_btn = QPushButton("Edit / Re-authorize")
        self.edit_btn.clicked.connect(self.show_form)

        self.build_ui()

    def build_ui(self):
        self.clear_layout()

        if self.is_authorized():
            self.show_status_view()
        else:
            self.show_form()

    def clear_layout(self):
        while self.layout.count():
            item = self.layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()

    def is_authorized(self):
        if not os.path.exists(SYNC_CONFIG):
            return False
        with open(SYNC_CONFIG, "r") as f:
            return json.load(f).get("authorized", False)

    def show_form(self):
        self.clear_layout()

        form = QFormLayout()
        form.addRow("Repository URL:", self.repo_edit)
        form.addRow("Access Token:", self.token_edit)

        self.layout.addLayout(form)
        self.layout.addWidget(self.save_btn)
        self.layout.addWidget(self.status_label)

        if os.path.exists(SYNC_CONFIG):
            with open(SYNC_CONFIG, "r") as f:
                cfg = json.load(f)
                self.repo_edit.setText(cfg.get("repo_url", ""))
                self.token_edit.setText(cfg.get("token", ""))

    def show_status_view(self):
        with open(SYNC_CONFIG, "r") as f:
            cfg = json.load(f)

        repo = cfg.get("repo_url", "").split("/")[-2:]
        last = cfg.get("last_sync", "Never")

        self.status_label.setText(
            f"✅ <b>Synced with:</b><br>"
            f"{'/'.join(repo)}<br><br>"
            f"<i>Last sync:</i> {last}"
        )

        self.layout.addWidget(self.status_label)
        self.layout.addWidget(self.manual_sync_btn)
        self.layout.addWidget(self.edit_btn)

    def authorize(self):
        cfg = {
            "repo_url": self.repo_edit.text().strip(),
            "token": self.token_edit.text().strip(),
            "authorized": False
        }

        with open(SYNC_CONFIG, "w") as f:
            json.dump(cfg, f, indent=2)

        self.status_label.setText("⏳ Syncing…")
        QApplication.processEvents()

        ok, msg = auto_push_changes()
        self.status_label.setText(msg)

        if ok:
            self.build_ui()

    def manual_sync(self):
        self.status_label.setText("⏳ Syncing…")
        QApplication.processEvents()

        ok, msg = auto_push_changes()
        self.status_label.setText("✅ " + msg if ok else "❌ " + msg)


# --- Main Window ---

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        ensure_directories()
        
        self.setWindowTitle("Book Tracker")
        self.resize(500, 800)
        
        # GNOME Icon Fix
        ip = os.path.join(ASSETS_DIR, "icon.png")
        if os.path.exists(ip):
            ic = QIcon(ip); self.setWindowIcon(ic); QApplication.setWindowIcon(ic)
        
        central = QWidget()
        self.setCentralWidget(central)
        main_layout = QVBoxLayout(central)
        
        self.tabs = QTabWidget()
        self.tabs.setTabPosition(QTabWidget.TabPosition.South)
        
        self.calendar_view = CalendarView(self)
        self.library_view = LibraryView(self)
        self.tracker_view = TrackerView(self)
        self.sync_view = SyncTab(self) # here
        
        self.tabs.addTab(self.calendar_view, "Calendar")
        self.tabs.addTab(self.library_view, "Library")
        self.tabs.addTab(self.tracker_view, "Time Tracker")
        self.tabs.addTab(self.sync_view, "Sync")

        
        self.tabs.currentChanged.connect(self.on_tab_changed)
        main_layout.addWidget(self.tabs)
        self.refresh_all()

    def on_tab_changed(self, index):
        self.refresh_all()

    def refresh_all(self):
        self.calendar_view.refresh()
        self.library_view.refresh()
        self.tracker_view.refresh()

    def add_book(self, default_category=None):
        dialog = BookForm(self, default_category=default_category)
        if dialog.exec():
            self.save_book_data(dialog.result_data)
            self.refresh_all()

    def edit_book(self, book_id):
        books = load_books()
        book = next((b for b in books if b['id'] == book_id), None)
        if book:
            dialog = BookForm(self, book_data=book)
            if dialog.exec():
                updated_list = [dialog.result_data if b['id'] == book_id else b for b in books]
                save_all_books(updated_list)
                self.refresh_all()

    def save_book_data(self, data):
        books = load_books()
        books.append(data)
        save_all_books(books)

if __name__ == "__main__":
    app = QApplication(sys.argv)
    
    # Modern Theme Setup
    app.setStyle("Fusion")
    app.setStyleSheet(DARK_STYLESHEET)
    
    # Adjust Palette for Fusion
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(30, 30, 30))
    palette.setColor(QPalette.ColorRole.WindowText, Qt.GlobalColor.white)
    palette.setColor(QPalette.ColorRole.Base, QColor(45, 45, 45))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor(37, 37, 37))
    palette.setColor(QPalette.ColorRole.ToolTipBase, Qt.GlobalColor.white)
    palette.setColor(QPalette.ColorRole.ToolTipText, Qt.GlobalColor.white)
    palette.setColor(QPalette.ColorRole.Text, Qt.GlobalColor.white)
    palette.setColor(QPalette.ColorRole.Button, QColor(45, 45, 45))
    palette.setColor(QPalette.ColorRole.ButtonText, Qt.GlobalColor.white)
    palette.setColor(QPalette.ColorRole.BrightText, Qt.GlobalColor.red)
    palette.setColor(QPalette.ColorRole.Link, QColor(13, 110, 253))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(13, 110, 253))
    palette.setColor(QPalette.ColorRole.HighlightedText, Qt.GlobalColor.black)
    app.setPalette(palette)
    
    window = MainWindow()
    window.show()
    sys.exit(app.exec())
