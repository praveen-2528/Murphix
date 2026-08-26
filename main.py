import sys
# Ensure UTF-8 encoding for stdin/stdout/stderr (Python 3.7+)
try:
    sys.stdin.reconfigure(encoding='utf-8')
    sys.stdout.reconfigure(encoding='utf-8')
    sys.stderr.reconfigure(encoding='utf-8')
except Exception:
    pass
import json
import os
from datetime import datetime
import psutil
from PyQt6.QtWidgets import (
    QApplication, QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QPushButton,
    QLabel, QProgressBar, QLineEdit, QListWidget, QListWidgetItem, QCompleter,
    QGraphicsDropShadowEffect, QFrame, QStackedLayout, QStackedWidget, QGridLayout,
    QSizePolicy, QFileDialog, QInputDialog, QDialog, QTableWidget, QTableWidgetItem, QMessageBox
)
from PyQt6.QtCore import Qt, QPropertyAnimation, QTimer, QEasingCurve, QUrl, QPoint, QSize, QPropertyAnimation, QParallelAnimationGroup, QPointF, QThread, pyqtSignal, QMetaObject, Q_ARG
from PyQt6.QtGui import QColor, QClipboard, QFont, QPixmap, QMovie, QFontDatabase, QTextCursor, QIcon, QPalette, QPainter, QFontMetrics, QPen, QLinearGradient
from PyQt6.QtMultimedia import QSoundEffect
from PyQt6.QtSvg import QSvgRenderer
import ai_interface
import module_loader
import task_executor
import threading
import queue
import random
import math
from modules.file_search import search_and_open_files
from modules.file_indexing import search_indexed_files

LOG_DIR = "logs"
os.makedirs(LOG_DIR, exist_ok=True)

SESSION_CONTEXT_FILE = "session_context.json"
SUMMARY_CONTEXT_FILE = "session_context_summary.txt"
MAX_CONTEXT_TOKENS = 1500
MAX_SUMMARY_TOKENS = 1000

class AnimatedLogo(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(120, 40)
        self.setAlignment(Qt.AlignmentFlag.AlignLeft)
        self.setGraphicsEffect(None)
        
        # Load and scale logo
        logo_pixmap = QPixmap("icons/logo.png")
        self.original_pixmap = logo_pixmap.scaled(
            120, 40, 
            Qt.AspectRatioMode.KeepAspectRatio, 
            Qt.TransformationMode.SmoothTransformation
        )
        self.setPixmap(self.original_pixmap)
        
        # Setup animations
        self.fade_animation = QPropertyAnimation(self, b"windowOpacity")
        self.fade_animation.setDuration(1000)
        self.fade_animation.setStartValue(0.0)
        self.fade_animation.setEndValue(0.85)
        self.fade_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        
        # Set initial opacity
        self.setWindowOpacity(0.0)
        
    def start_animation(self):
        self.fade_animation.start()

class ClockLabel(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(220, 70)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.time = "00:00:00"
        self.date = "Loading..."
        self._opacity = 1.0  # Add opacity property
        
        # Setup fade animation
        self.fade_animation = QPropertyAnimation(self, b"opacity")
        self.fade_animation.setDuration(500)
        self.fade_animation.setEasingCurve(QEasingCurve.Type.InOutQuad)
        
        # Glass morphism effect
        self.setStyleSheet("""
            QLabel {
                background-color: rgba(10, 22, 34, 0.85);
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 35px;
                padding: 15px 30px;
                font-family: 'JetBrains Mono', 'Consolas', monospace;
                margin: 0 10px;
            }
        """)
        
        # Add a subtle gradient effect
        self.setGraphicsEffect(QGraphicsDropShadowEffect(self))
        self.graphicsEffect().setBlurRadius(15)
        self.graphicsEffect().setColor(QColor(0, 0, 0, 30))
        self.graphicsEffect().setOffset(0, 0)
    
    @property
    def opacity(self):
        return self._opacity
        
    @opacity.setter
    def opacity(self, value):
        self._opacity = value
        self.setStyleSheet(f"""
            QLabel {{
                background-color: rgba(10, 22, 34, {value * 0.85});
                border: 1px solid rgba(255, 255, 255, {value * 0.15});
                border-radius: 35px;
                padding: 15px 30px;
                font-family: 'JetBrains Mono', 'Consolas', monospace;
                color: rgba(226, 232, 240, {value});
                font-size: 18px;
                font-weight: bold;
                margin: 0 10px;
            }}
        """)
        
    def update_time(self, time_str, date_str):
        # Fade out
        self.fade_animation.setStartValue(1.0)
        self.fade_animation.setEndValue(0.0)
        self.fade_animation.start()
        
        # Update text
        self.time = time_str
        self.date = date_str
        self.setText(f"{self.time}\n{self.date}")
        
        # Fade in
        self.fade_animation.setStartValue(0.0)
        self.fade_animation.setEndValue(1.0)
        self.fade_animation.start()

class ParticleEffectWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.particles = []
        self.circles = []
        self.init_animations()
        
    def init_animations(self):
        # Create particles
        for _ in range(8):
            particle = {
                'x': 0,
                'y': 0,
                'angle': random.uniform(0, 360),
                'speed': random.uniform(1, 2),
                'size': random.uniform(2, 4),
                'opacity': random.uniform(0.3, 0.7)
            }
            self.particles.append(particle)
            
        # Create circles
        for i in range(3):
            circle = {
                'radius': 30 + i * 15,
                'angle': i * 120,
                'speed': 0.5 + i * 0.2,
                'opacity': 0.2 - i * 0.05
            }
            self.circles.append(circle)
            
        # Setup animation timer
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.update)
        self.timer.start(16)  # ~60 FPS
        
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        center = self.rect().center()
        
        # Draw circles
        for circle in self.circles:
            painter.setPen(QPen(QColor(255, 255, 255, int(circle['opacity'] * 255)), 1))
            painter.drawEllipse(center, circle['radius'], circle['radius'])
            circle['angle'] += circle['speed']
            
        # Draw particles
        for particle in self.particles:
            # Update position
            rad = math.radians(particle['angle'])
            particle['x'] = center.x() + math.cos(rad) * 40
            particle['y'] = center.y() + math.sin(rad) * 40
            
            # Draw particle
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor(255, 255, 255, int(particle['opacity'] * 255)))
            painter.drawEllipse(QPointF(particle['x'], particle['y']), 
                              particle['size'], particle['size'])
            
            # Update angle
            particle['angle'] += particle['speed']
            if particle['angle'] >= 360:
                particle['angle'] = 0

class AnimatedActionButton(QPushButton):
    def __init__(self, text, icon_path, tooltip, parent=None):
        super().__init__(text, parent)
        self.setIcon(self.create_svg_icon(icon_path, QSize(24, 24)))
        self.setIconSize(QSize(24, 24))
        self.setToolTip(tooltip)
        self.setMinimumSize(120, 120)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        
        # Initial position
        self.base_pos = QPointF(0, 0)
        # Set different hover heights based on button type
        if text in ["File Search", "Note Taking"]:
            self.hover_pos = QPointF(0, -20)  # Rise higher for File Search and Note Taking
        else:
            self.hover_pos = QPointF(0, -10)  # Normal rise for other buttons
        
        # Setup animations
        self.hover_animation = QPropertyAnimation(self, b"pos")
        self.hover_animation.setDuration(300)
        self.hover_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        
        # Setup shadow effect
        self.shadow = QGraphicsDropShadowEffect(self)
        self.shadow.setBlurRadius(20)
        self.shadow.setColor(QColor(0, 0, 0, 80))  # Increased shadow opacity
        self.shadow.setOffset(0, 0)
        self.setGraphicsEffect(self.shadow)
        
        # Setup shadow animation
        self.shadow_animation = QPropertyAnimation(self.shadow, b"offset")
        self.shadow_animation.setDuration(300)
        self.shadow_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        
        # Group animations
        self.animation_group = QParallelAnimationGroup()
        self.animation_group.addAnimation(self.hover_animation)
        self.animation_group.addAnimation(self.shadow_animation)
        
        # Set initial style
        self.update_style(False)
        
        # Add particle effect for mic button
        if text == "Voice":
            self.particle_effect = ParticleEffectWidget(self)
            self.particle_effect.setGeometry(0, 0, 120, 120)
            self.particle_effect.show()
        
    def create_svg_icon(self, svg_path, size):
        if os.path.exists(svg_path):
            renderer = QSvgRenderer(svg_path)
            pixmap = QPixmap(size)
            pixmap.fill(Qt.GlobalColor.transparent)
            renderer.render(QPainter(pixmap))
            return QIcon(pixmap)
        return QIcon()
        
    def enterEvent(self, event):
        # Animate to hover position
        self.hover_animation.setStartValue(self.pos())
        self.hover_animation.setEndValue(self.pos() + self.hover_pos.toPoint())
        
        # Animate shadow with different offset based on hover height
        self.shadow_animation.setStartValue(QPointF(0, 0))
        self.shadow_animation.setEndValue(QPointF(0, -10 if self.hover_pos.y() == -20 else -5))
        
        self.animation_group.start()
        self.update_style(True)
        super().enterEvent(event)
        
    def leaveEvent(self, event):
        # Animate back to base position
        self.hover_animation.setStartValue(self.pos())
        self.hover_animation.setEndValue(self.pos() - self.hover_pos.toPoint())
        
        # Animate shadow back
        self.shadow_animation.setStartValue(QPointF(0, -10 if self.hover_pos.y() == -20 else -5))
        self.shadow_animation.setEndValue(QPointF(0, 0))
        
        self.animation_group.start()
        self.update_style(False)
        super().leaveEvent(event)
        
    def update_style(self, is_hovered):
        if is_hovered:
            self.setStyleSheet("""
                QPushButton {
                    background-color: #1f60b8;
                    border: 1px solid #1E293B;
                    border-radius: 8px;
                    padding: 8px 12px;
                    color: #000812;
                    font-size: 14px;
                    font-weight: bold;
                }
                QPushButton:hover {
                    background-color: #89B4FA;
                }
            """)
        else:
            self.setStyleSheet("""
                QPushButton {
                    background-color: #0A1622;
                    border: 1px solid #1E293B;
                    border-radius: 8px;
                    padding: 8px 12px;
                    color: #E2E8F0;
                    font-size: 14px;
                }
                QPushButton:hover {
                    background-color: #89B4FA;
                }
            """)

class TaskGenerationThread(QThread):
    task_completed = pyqtSignal(dict)
    error_occurred = pyqtSignal(str)
    
    def __init__(self, text, available_functions, context):
        super().__init__()
        self.text = text
        self.available_functions = available_functions
        self.context = context
        
    def run(self):
        try:
            task_data = ai_interface.generate_task_steps(
                self.text, 
                self.available_functions, 
                context=self.context
            )
            self.task_completed.emit(task_data)
        except Exception as e:
            self.error_occurred.emit(str(e))

class LogoLabel(QLabel):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumSize(200, 50)
        self.setMaximumSize(200, 50)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._opacity = 0  # Add opacity property
        
        # Setup fade animation
        self.fade_animation = QPropertyAnimation(self, b"opacity")
        self.fade_animation.setDuration(1000)
        self.fade_animation.setEasingCurve(QEasingCurve.Type.InOutQuad)
        
    @property
    def opacity(self):
        return self._opacity
        
    @opacity.setter
    def opacity(self, value):
        self._opacity = value
        self.update()  # Trigger repaint
        
    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        
        # Draw the text
        painter.setPen(QColor(255, 255, 255, int(self._opacity * 255)))
        painter.setFont(QFont("Arial", 24, QFont.Weight.Bold))
        text = "MURPHIX"
        metrics = QFontMetrics(painter.font())
        text_width = metrics.horizontalAdvance(text)
        text_height = metrics.height()
        x = (self.width() - text_width) // 2
        y = (self.height() + text_height) // 2
        painter.drawText(x, y, text)
        
    def start_fade_in(self):
        self.fade_animation.setStartValue(0)
        self.fade_animation.setEndValue(1)
        self.fade_animation.start()

class FileIndexingStatusWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()
        
    def init_ui(self):
        layout = QHBoxLayout(self)
        layout.setContentsMargins(10, 5, 10, 5)
        
        # Status indicator circle
        self.status_indicator = QLabel()
        self.status_indicator.setFixedSize(12, 12)
        self.status_indicator.setStyleSheet("""
            QLabel {
                background-color: #4CAF50;
                border-radius: 6px;
                border: 1px solid rgba(255, 255, 255, 0.2);
            }
        """)
        
        # Status text
        self.status_label = QLabel("Indexing")
        self.status_label.setStyleSheet("""
            QLabel {
                color: #E2E8F0;
                font-size: 12px;
                font-weight: bold;
            }
        """)
        
        # File count label
        self.file_count_label = QLabel("0/0 files")
        self.file_count_label.setStyleSheet("""
            QLabel {
                color: #E2E8F0;
                font-size: 11px;
                margin-left: 5px;
                min-width: 80px;
            }
        """)
        
        # Progress bar
        self.progress_bar = QProgressBar()
        self.progress_bar.setFixedHeight(4)
        self.progress_bar.setTextVisible(False)
        self.progress_bar.setStyleSheet("""
            QProgressBar {
                border: none;
                background-color: rgba(255, 255, 255, 0.1);
                border-radius: 2px;
            }
            QProgressBar::chunk {
                background-color: #4CAF50;
                border-radius: 2px;
            }
        """)
        
        # Current file label with ellipsis
        self.current_file_label = QLabel("")
        self.current_file_label.setStyleSheet("""
            QLabel {
                color: #E2E8F0;
                font-size: 11px;
            }
        """)
        self.current_file_label.setFixedWidth(200)
        
        # Add widgets to layout
        layout.addWidget(self.status_indicator)
        layout.addWidget(self.status_label)
        layout.addWidget(self.file_count_label)
        layout.addWidget(self.progress_bar, 1)  # Stretch factor 1
        layout.addWidget(self.current_file_label)
        
        # Set initial state
        self.progress_bar.setValue(0)
        self.current_file_label.setText("Waiting to start...")
        
    def update_status(self, status):
        try:
            progress = status.get('progress', 0)
            current_file = status.get('current_file', '')
            processed_files = status.get('processed_files', 0)
            total_files = status.get('total_files', 0)
            
            # Update UI elements
            self.progress_bar.setValue(int(progress * 100))
            self.file_count_label.setText(f"{processed_files}/{total_files} files")
            
            # Truncate and add ellipsis for long filenames
            display_file = os.path.basename(current_file)
            if len(display_file) > 25:
                display_file = display_file[:22] + "..."
            self.current_file_label.setText(display_file)
            
            # Force update
            self.progress_bar.update()
            self.file_count_label.update()
            self.current_file_label.update()
            
        except Exception as e:
            print(f"Error updating status UI: {e}")

    def set_complete(self):
        self.progress_bar.setValue(100)
        self.status_indicator.setStyleSheet("""
            QLabel {
                background-color: #4CAF50;
                border-radius: 6px;
                border: 1px solid rgba(255, 255, 255, 0.2);
            }
        """)
        self.status_label.setText("Complete")
        self.current_file_label.setText("Indexing finished")
        
    def set_paused(self):
        self.status_indicator.setStyleSheet("""
            QLabel {
                background-color: #FFA726;
                border-radius: 6px;
                border: 1px solid rgba(255, 255, 255, 0.2);
            }
        """)
        self.status_label.setText("Paused")
        
    def set_resumed(self):
        self.status_indicator.setStyleSheet("""
            QLabel {
                background-color: #4CAF50;
                border-radius: 6px;
                border: 1px solid rgba(255, 255, 255, 0.2);
            }
        """)
        self.status_label.setText("Indexing")

class CircleTabWidget(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()
        
    def init_ui(self):
        self.layout = QHBoxLayout(self)
        self.layout.setSpacing(8)
        self.layout.setContentsMargins(0, 0, 0, 0)
        
        # Create circle tabs
        self.tabs = []
        self.active_tab = 0
        
        # Add tabs with icons
        self.add_tab("icons/search.svg", "Search")
        self.add_tab("icons/notes.svg", "Notes")
        self.add_tab("icons/chat.svg", "Chat")
        self.add_tab("icons/settings.svg", "Settings")
        
    def create_svg_icon(self, svg_path, size):
        if os.path.exists(svg_path):
            renderer = QSvgRenderer(svg_path)
            pixmap = QPixmap(size)
            pixmap.fill(Qt.GlobalColor.transparent)
            painter = QPainter(pixmap)
            renderer.render(painter)
            painter.end()
            return QIcon(pixmap)
        return QIcon()
        
    def add_tab(self, icon_path, tooltip):
        tab = QPushButton()
        tab.setFixedSize(32, 32)
        tab.setIcon(self.create_svg_icon(icon_path, QSize(20, 20)))
        tab.setIconSize(QSize(20, 20))
        tab.setToolTip(tooltip)
        tab.setCursor(Qt.CursorShape.PointingHandCursor)
        
        # Style for inactive state
        tab.setStyleSheet("""
            QPushButton {
                background-color: rgba(255, 255, 255, 0.1);
                border: 1px solid rgba(255, 255, 255, 0.2);
                border-radius: 16px;
            }
            QPushButton:hover {
                background-color: rgba(255, 255, 255, 0.15);
            }
        """)
        
        self.tabs.append(tab)
        self.layout.addWidget(tab)
        
    def set_active_tab(self, index):
        if 0 <= index < len(self.tabs):
            # Reset all tabs
            for tab in self.tabs:
                tab.setStyleSheet("""
                    QPushButton {
                        background-color: rgba(255, 255, 255, 0.1);
                        border: 1px solid rgba(255, 255, 255, 0.2);
                        border-radius: 16px;
                    }
                    QPushButton:hover {
                        background-color: rgba(255, 255, 255, 0.15);
                    }
                """)
            
            # Set active tab
            self.tabs[index].setStyleSheet("""
                QPushButton {
                    background-color: #4CAF50;
                    border: 1px solid rgba(255, 255, 255, 0.2);
                    border-radius: 16px;
                }
                QPushButton:hover {
                    background-color: #45a049;
                }
            """)
            self.active_tab = index

class DocumentAITab(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.init_ui()
        self.current_file_path = None

    def init_ui(self):
        layout = QVBoxLayout(self)
        layout.setSpacing(18)
        # Title
        title = QLabel("Document AI Editor")
        title.setStyleSheet("font-size: 20px; font-weight: bold; margin-bottom: 8px;")
        layout.addWidget(title, alignment=Qt.AlignmentFlag.AlignHCenter)

        # File Actions Section
        file_actions_label = QLabel("File Actions")
        file_actions_label.setStyleSheet("font-size: 13px; font-weight: bold; margin-top: 8px;")
        layout.addWidget(file_actions_label)
        file_bar = QHBoxLayout()
        file_bar.setSpacing(10)
        self.open_btn = QPushButton("Open (.docx/.pdf)")
        self.save_btn = QPushButton("Save As (.docx/.pdf)")
        self.new_btn = QPushButton("New Document")
        file_bar.addWidget(self.open_btn)
        file_bar.addWidget(self.save_btn)
        file_bar.addWidget(self.new_btn)
        layout.addLayout(file_bar)

        # Editor Section
        editor_label = QLabel("Editor")
        editor_label.setStyleSheet("font-size: 13px; font-weight: bold; margin-top: 18px;")
        layout.addWidget(editor_label)
        self.editor = QTextEdit()
        self.editor.setMinimumHeight(500)
        self.editor.setStyleSheet("""
            QTextEdit {
                background-color: #181f2a;
                border: 2px solid #4CAF50;
                border-radius: 8px;
                color: #E2E8F0;
                font-size: 15px;
                padding: 12px;
            }
        """)
        layout.addWidget(self.editor)

        # AI Prompt Section
        prompt_label = QLabel("AI Prompt")
        prompt_label.setStyleSheet("font-size: 13px; font-weight: bold; margin-top: 18px;")
        layout.addWidget(prompt_label)
        prompt_bar = QHBoxLayout()
        prompt_bar.setSpacing(10)
        self.prompt_input = QLineEdit()
        self.prompt_input.setPlaceholderText("Type an instruction (e.g., 'Summarize', 'Change color to red', 'Make font size 20')...")
        self.apply_ai_btn = QPushButton("Apply AI")
        prompt_bar.addWidget(self.prompt_input)
        prompt_bar.addWidget(self.apply_ai_btn)
        layout.addLayout(prompt_bar)

        # Connect actions
        self.open_btn.clicked.connect(self.open_file)
        self.save_btn.clicked.connect(self.save_file)
        self.new_btn.clicked.connect(self.new_document)
        self.apply_ai_btn.clicked.connect(self.apply_ai_to_selection)

    def open_file(self):
        file_path, _ = QFileDialog.getOpenFileName(self, "Open Document", "", "Documents (*.docx *.pdf)")
        if file_path:
            self.current_file_path = file_path
            if file_path.endswith(".docx"):
                import docx
                doc = docx.Document(file_path)
                text = "\n".join([p.text for p in doc.paragraphs])
                self.editor.setPlainText(text)
            elif file_path.endswith(".pdf"):
                import fitz
                doc = fitz.open(file_path)
                text = "\n".join([page.get_text() for page in doc])
                self.editor.setPlainText(text)

    def save_file(self):
        file_path, _ = QFileDialog.getSaveFileName(self, "Save Document As", "", "Word Document (*.docx);;PDF Document (*.pdf)")
        if file_path:
            text = self.editor.toPlainText()
            if file_path.endswith(".docx"):
                import docx
                doc = docx.Document()
                for line in text.splitlines():
                    doc.add_paragraph(line)
                doc.save(file_path)
            elif file_path.endswith(".pdf"):
                from fpdf import FPDF
                pdf = FPDF()
                pdf.add_page()
                pdf.set_font("Arial", size=12)
                for line in text.splitlines():
                    pdf.cell(200, 10, txt=line, ln=1)
                pdf.output(file_path)

    def new_document(self):
        self.editor.clear()
        self.current_file_path = None

    def apply_ai_to_selection(self):
        cursor = self.editor.textCursor()
        selected_text = cursor.selectedText()
        if not selected_text:
            return
        prompt = self.prompt_input.text().strip()
        if not prompt:
            return
        # Call AI to edit the selected text
        from modules.ai_companion import generate_text
        # For context, use the whole document as a list of (user, ai) pairs (MVP: just user for now)
        context = [("user", self.editor.toPlainText())]
        ai_instruction = f"{prompt} (Selection: {selected_text})"
        new_text = generate_text(ai_instruction, context=context)
        # Replace selection with AI output
        cursor.insertText(new_text)
        self.editor.setTextCursor(cursor)

class FileSearchTab(QDialog):
    def __init__(self, results, parent=None):
        super().__init__(parent)
        self.setWindowTitle("File Search Results")
        self.resize(900, 500)
        layout = QVBoxLayout(self)
        self.table = QTableWidget(self)
        self.table.setColumnCount(5)
        self.table.setHorizontalHeaderLabels(["Name", "Path", "Type", "Summary", "Date"])
        self.table.setRowCount(len(results))
        for row, entry in enumerate(results):
            self.table.setItem(row, 0, QTableWidgetItem(entry.get('name', '')))
            self.table.setItem(row, 1, QTableWidgetItem(entry.get('path', '')))
            self.table.setItem(row, 2, QTableWidgetItem(entry.get('type', '')))
            self.table.setItem(row, 3, QTableWidgetItem(entry.get('summary', '')[:100]))
            date = entry.get('metadata', {}).get('modified', '')
            self.table.setItem(row, 4, QTableWidgetItem(date))
        self.table.setSelectionBehavior(self.table.SelectionBehavior.SelectRows)
        self.table.setEditTriggers(self.table.EditTrigger.NoEditTriggers)
        self.table.resizeColumnsToContents()
        layout.addWidget(self.table)
        btn_layout = QHBoxLayout()
        self.open_btn = QPushButton("Open Selected", self)
        self.cancel_btn = QPushButton("Cancel", self)
        btn_layout.addWidget(self.open_btn)
        btn_layout.addWidget(self.cancel_btn)
        layout.addLayout(btn_layout)
        self.open_btn.clicked.connect(self.open_selected)
        self.cancel_btn.clicked.connect(self.reject)
        self.table.itemDoubleClicked.connect(self.open_selected)
        self.selected_path = None
    def open_selected(self):
        row = self.table.currentRow()
        if row >= 0:
            self.selected_path = self.table.item(row, 1).text()
            self.accept()
        else:
            QMessageBox.warning(self, "No Selection", "Please select a file to open.")

class AIAssistantUI(QWidget):
    def __init__(self):
        super().__init__()
        QFontDatabase.addApplicationFont("mmbnthin.ttf")
        self.setWindowTitle("Murphix")
        self.setMinimumSize(800, 600)
        
        # Color palette
        self.colors = {
            'bg_primary': '#000812',      # Dark background
            'bg_secondary': '#0A1622',    # Slightly lighter background
            'accent': '#89B4FA',          # Accent color
            'text': '#E2E8F0',            # Text color
            'text_secondary': '#94A3B8',  # Secondary text
            'success': '#A6E3A1',         # Success color
            'error': '#F38BA8',           # Error color
            'border': '#1E293B'           # Border color
        }
        
        self.setStyleSheet(f"""
            QWidget {{
                background-color: {self.colors['bg_primary']};
                color: {self.colors['text']};
            }}
            QLabel {{
                color: {self.colors['text']};
            }}
            QLineEdit {{
                background-color: {self.colors['bg_secondary']};
                border: 1px solid {self.colors['border']};
                border-radius: 8px;
                padding: 8px 12px;
                color: {self.colors['text']};
                font-size: 14px;
            }}
            QPushButton {{
                background-color: {self.colors['bg_secondary']};
                border: 1px solid {self.colors['border']};
                border-radius: 8px;
                padding: 8px 12px;
                color: {self.colors['text']};
                font-size: 14px;
            }}
            QPushButton:hover {{
                background-color: {self.colors['accent']};
                color: {self.colors['bg_primary']};
            }}
            QTextEdit {{
                background-color: {self.colors['bg_secondary']};
                border: 1px solid {self.colors['border']};
                border-radius: 8px;
                padding: 12px;
                color: {self.colors['text']};
                font-size: 14px;
            }}
        """)

        self.context_history = self.load_context_history()
        self.context_summary = self.load_context_summary()
        self.command_count = 0
        self.completion_messages = [
            "✨ Task completed with a sprinkle of magic!",
            "🚀 Mission accomplished! Ready for the next adventure?",
            "🎯 Bullseye! Task executed with precision.",
            "🌟 Operation successful! The stars are aligned.",
            "🎮 Level completed! +100 points to your productivity.",
            "🎨 Masterpiece created! Task executed with artistic flair.",
            "⚡ Lightning fast execution! What's next?",
            "🎪 Task completed with a spectacular performance!",
            "🎭 Curtain call! Task executed with dramatic flair.",
            "🎪 Ta-da! Your wish is my command.",
            "🎯 Target acquired and completed!",
            "🚀 To infinity and beyond! Task accomplished.",
            "🎨 Picasso would be proud of this execution!",
            "🎮 High score achieved! Task completed.",
            "🌟 Stellar performance! Task executed.",
            "🎪 Standing ovation! Task completed with style.",
            "🎭 Encore! Task executed perfectly.",
            "🎯 Bullseye! Task completed with precision.",
            "🚀 Mission accomplished! Ready for the next adventure?",
            "✨ Task completed with a sprinkle of magic!"
        ]

        self.button_sound = QSoundEffect()
        self.button_sound.setSource(QUrl.fromLocalFile("click.wav"))
        self.button_sound.setVolume(0.5)

        self.file_indexer = None
        self.file_indexing_status = None
        self.init_ui()
        self.play_startup_animation()
        self.setup_timers()
        self.setup_sounds()
        # Start file indexing after a short delay to ensure UI is ready
        QTimer.singleShot(1000, self.start_file_indexing)
        
        # Start logo animation after a short delay
        QTimer.singleShot(100, self.start_logo_animation)

    def init_ui(self):
        # Set window properties
        self.setWindowTitle("Murphix")
        self.setMinimumSize(800, 600)
        
        # Main layout
        main_layout = QVBoxLayout()
        main_layout.setSpacing(16)
        main_layout.setContentsMargins(16, 16, 16, 16)

        # Header
        header = QHBoxLayout()
        header.setSpacing(16)
        header.setContentsMargins(0, 0, 0, 0)
        
        # Create and add logo with fade effect
        self.logo_label = LogoLabel()
        header.addWidget(self.logo_label)
        self.logo_label.start_fade_in()
        
        # Add a spacer to push clock to center
        header.addStretch()
        
        # Clock
        self.clock_label = ClockLabel()
        header.addWidget(self.clock_label, alignment=Qt.AlignmentFlag.AlignCenter)
        
        # Add another spacer to maintain center alignment
        header.addStretch()
        
        # Status pill
        self.status_label = QLabel("Online Mode")
        self.status_label.setStyleSheet(f"""
            background-color: {self.colors['bg_secondary']};
            border-radius: 12px;
            padding: 6px 12px;
            color: {self.colors['success']};
            font-size: 12px;
        """)
        header.addWidget(self.status_label, alignment=Qt.AlignmentFlag.AlignRight)
        
        main_layout.addLayout(header)

        # Central Command Area
        command_area = QVBoxLayout()
        command_area.setSpacing(16)
        
        # Input bar with icons
        input_container = QHBoxLayout()
        input_container.setSpacing(8)
        
        self.input_box = QLineEdit()
        self.input_box.setPlaceholderText("Type or speak a command (with internet research capabilities)...")
        self.input_box.returnPressed.connect(self.handle_text_command)
        self.input_box.setMinimumHeight(40)
        
        keyboard_btn = QPushButton()
        keyboard_btn.setIcon(self.create_svg_icon("icons/keyboard.svg", QSize(20, 20)))
        keyboard_btn.setIconSize(QSize(20, 20))
        keyboard_btn.setFixedSize(40, 40)
        
        mic_btn = QPushButton()
        mic_btn.setIcon(self.create_svg_icon("icons/mic.svg", QSize(20, 20)))
        mic_btn.setIconSize(QSize(20, 20))
        mic_btn.setFixedSize(40, 40)
        
        input_container.addWidget(keyboard_btn)
        input_container.addWidget(self.input_box)
        input_container.addWidget(mic_btn)
        
        command_area.addLayout(input_container)
        
        # Quick suggestions
        suggestions = QLabel("Try: 'Research AI trends' | 'Latest news about space' | 'Fact check climate change' | 'Find my invoices'")
        suggestions.setStyleSheet(f"color: {self.colors['text_secondary']}; font-size: 12px;")
        command_area.addWidget(suggestions)
        
        # Generated text box
        self.generated_text_box = QTextEdit()
        self.generated_text_box.setReadOnly(True)
        self.generated_text_box.setMinimumHeight(200)
        command_area.addWidget(self.generated_text_box)
        
        # Recent Activity
        recent_frame = QFrame()
        recent_frame.setStyleSheet(f"""
            background-color: {self.colors['bg_secondary']};
            border-radius: 8px;
            padding: 12px;
        """)
        recent_layout = QVBoxLayout()
        recent_layout.setSpacing(8)
        
        recent_title = QLabel("Recent Tasks")
        recent_title.setStyleSheet(f"""
            font-size: 16px;
            font-weight: bold;
            color: {self.colors['accent']};
        """)
        recent_layout.addWidget(recent_title)
        
        # Add some example recent tasks
        tasks = [
            "Created 'meeting_notes.txt' (2 mins ago)",
            "Set alarm for 7:00 AM (Today)",
            "Found 12 PDFs in /Documents"
        ]
        
        for task in tasks:
            task_label = QLabel(task)
            task_label.setStyleSheet(f"color: {self.colors['text_secondary']};")
            recent_layout.addWidget(task_label)
        
        recent_frame.setLayout(recent_layout)
        command_area.addWidget(recent_frame)
        
        # Quick Actions Grid
        actions_grid = QGridLayout()
        actions_grid.setSpacing(12)
        actions = [
            ("icons/search.svg", "File Search", "Search files"),
            ("icons/note.svg", "Note Taking", "Take notes"),
            ("icons/settings.svg", "System Control", "Control system"),
            ("icons/media.svg", "Media Playback", "Play media")
        ]
        self.action_buttons = []
        for i, (icon_path, text, tooltip) in enumerate(actions):
            btn = AnimatedActionButton(text, icon_path, tooltip)
            actions_grid.addWidget(btn, i // 2, i % 2)
            self.action_buttons.append(btn)
        # Connect File Search button
        self.action_buttons[0].clicked.connect(self.handle_file_search)
        
        command_area.addLayout(actions_grid)
        main_layout.addLayout(command_area)

        # Footer
        footer = QHBoxLayout()
        footer.setSpacing(16)
        
        settings_btn = QPushButton()
        settings_btn.setIcon(self.create_svg_icon("icons/settings.svg", QSize(24, 24)))
        settings_btn.setIconSize(QSize(24, 24))
        settings_btn.setFixedSize(48, 48)
        
        help_btn = QPushButton()
        help_btn.setIcon(self.create_svg_icon("icons/help.svg", QSize(24, 24)))
        help_btn.setIconSize(QSize(24, 24))
        help_btn.setFixedSize(48, 48)
        
        mic_btn = QPushButton()
        mic_btn.setIcon(self.create_svg_icon("icons/mic_large.svg", QSize(32, 32)))
        mic_btn.setIconSize(QSize(32, 32))
        mic_btn.setFixedSize(80, 80)
        mic_btn.setStyleSheet(f"""
            QPushButton {{
                background-color: {self.colors['accent']};
                border-radius: 40px;
            }}
            QPushButton:hover {{
                background-color: {self.colors['success']};
            }}
        """)
        
        footer.addWidget(settings_btn)
        footer.addWidget(mic_btn, alignment=Qt.AlignmentFlag.AlignCenter)
        footer.addWidget(help_btn)
        
        main_layout.addLayout(footer)
        
        # Replace the old tab widget with the new circle tab widget
        self.tab_widget = CircleTabWidget()
        self.tab_widget.setFixedHeight(40)
        
        # Add file indexing status widget with updated styling
        self.file_indexing_status = FileIndexingStatusWidget()
        self.file_indexing_status.setFixedHeight(30)
        self.file_indexing_status.setStyleSheet("""
            QWidget {
                background-color: rgba(10, 22, 34, 0.85);
                border: 1px solid rgba(255, 255, 255, 0.15);
                border-radius: 15px;
            }
        """)
        
        # Add to main layout
        main_layout.addWidget(self.tab_widget)
        # Replace Notes tab with Document AI tab
        self.document_ai_tab = DocumentAITab()
        # Remove the Notes tab if it exists and add Document AI tab
        tab_layout = self.tab_widget.layout
        old_widget = tab_layout.itemAt(1).widget()
        if old_widget:
            old_widget.setParent(None)
        tab_layout.insertWidget(1, self.document_ai_tab)
        main_layout.addWidget(self.file_indexing_status)
        
        self.setLayout(main_layout)

    def setup_timers(self):
        # Update clock every second
        self.clock_timer = QTimer()
        self.clock_timer.timeout.connect(self.update_clock)
        self.clock_timer.start(1000)

        # Add resource check timer
        self.resource_timer = QTimer(self)
        self.resource_timer.timeout.connect(self.check_system_resources)
        self.resource_timer.start(5000)  # Check every 5 seconds

    def setup_sounds(self):
        # Temporarily disable sound effects
        pass

    def update_clock(self):
        now = datetime.now()
        time_str = now.strftime('%I:%M:%S %p')
        date_str = now.strftime('%B %d, %Y')
        self.clock_label.update_time(time_str, date_str)

    def get_random_completion_message(self):
        import random
        return random.choice(self.completion_messages)

    def handle_text_command(self):
        text = self.input_box.text().strip()
        if not text:
            return
        self.command_count += 1
        self.status_label.setText(f"Processing: {text} (#{self.command_count})")
        self.context_history.append(("user", text))
        if len(self.context_history) > 70:
            self.context_history = self.context_history[-70:]
        self.save_context_history()
        
        # Clear previous response
        self.generated_text_box.clear()
        
        def stream_callback(chunk: str):
            # Update text box with new chunk
            cursor = self.generated_text_box.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
            cursor.insertText(chunk)
            self.generated_text_box.setTextCursor(cursor)
            self.generated_text_box.ensureCursorVisible()
            # Process events to update UI
            QApplication.processEvents()

        # Create and start the task generation thread
        self.task_thread = TaskGenerationThread(
            text,
            module_loader.load_modules(),
            self.get_trimmed_context()[0]
        )
        
        # Connect signals
        self.task_thread.task_completed.connect(
            lambda task_data: self.execute_task(task_data, stream_callback)
        )
        self.task_thread.error_occurred.connect(
            lambda error: self.handle_task_error(error)
        )
        
        # Start the thread
        self.task_thread.start()
        
        # Clear input
        self.input_box.clear()

    def execute_task(self, task_data, stream_callback):
        try:
            original_command = None
            for role, msg in reversed(self.context_history):
                if role == "user":
                    original_command = msg
                    break
            # Check for file search/open tasks from AI
            steps = task_data.get('steps', []) if isinstance(task_data, dict) else []
            # If steps indicate an internet research function, execute as usual via task_executor
            for step in steps:
                func = step.get('function')
                params = step.get('input', {})
                if func in ["search_file", "search_and_open_files"]:
                    query = params.get('filename') or params.get('query') or ''
                    from modules.file_search import search_files
                    matches = search_files(query)
                    if not matches:
                        QMessageBox.information(self, "No Results", f"No files found matching: {query}")
                        return
                    if len(matches) == 1:
                        from modules.file_management import open_file
                        open_file(matches[0]['path'])
                    else:
                        dlg = FileSearchTab(matches, self)
                        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_path:
                            from modules.file_management import open_file
                            open_file(dlg.selected_path)
                    return  # Only handle one file search per task
            # Auto-detect queries that genuinely need LIVE internet info.
            # Personal, conversational, and context-based questions must stay offline.
            def needs_internet_research(text: str) -> bool:
                if not text:
                    return False
                lowered = text.strip().lower()

                # Never research personal or conversational messages
                conversational = (
                    "how are you", "who are you", "what's up", "whats up",
                    "wanna know", "want to know", "do you know me",
                    "know my name", "tell me about yourself", "remember me",
                    "good morning", "good afternoon", "good evening",
                    "thank you", "thanks", "nice to meet you", "love you"
                )
                if any(p in lowered for p in conversational):
                    return False
                personal_markers = ("my name", "my ", "me ", "myself", "our ",
                                    "your ", "you ", " u ", "ur ")
                if any(m in lowered for m in personal_markers):
                    return False

                # Require an explicit current/live-data signal
                current_info_signals = (
                    "latest", "news", "today", "tonight", "current", "right now",
                    "weather", "temperature outside", "forecast", "price of",
                    "stock", "score", "who won", "release date", "upcoming",
                    "trending", "search for", "search about", "look up",
                    "research", "fact check", "2024", "2025", "2026"
                )
                return any(s in lowered for s in current_info_signals)

            internet_funcs = {"research_topic", "search_web", "get_latest_news", "fact_check"}
            step_funcs = {s.get('function') for s in steps}
            should_internet = False
            if needs_internet_research(original_command or "") and not (step_funcs & internet_funcs):
                # If AI only chose generate_text for a clearly live-data question, use internet research instead
                if step_funcs == {"generate_text"} or not step_funcs:
                    should_internet = True

            if should_internet:
                try:
                    from modules.internet_research import research_topic
                    self.generated_text_box.append("\nResearching on the internet...\n")
                    QApplication.processEvents()
                    answer = research_topic(original_command or task_data.get('task', ''))
                    if answer:
                        # Stream in chunks for better UX
                        for i in range(0, len(answer), 600):
                            stream_callback(answer[i:i+600])
                    return
                except Exception as e:
                    # If internet research fails, continue with default executor
                    self.generated_text_box.append(f"\nInternet research failed: {e}\nFalling back to offline response...\n")

            # Default: fallback to old logic (module-driven execution)
            result = task_executor.execute_task_steps(
                task_data,
                stream_callback=stream_callback,
                context=self.get_trimmed_context()[0],
                original_command=original_command
            )
            if isinstance(result, str):
                self.context_history.append(("ai", result))
                if len(self.context_history) > 70:
                    self.context_history = self.context_history[-70:]
                self.save_context_history()
            else:
                completion_msg = self.get_random_completion_message()
                self.generated_text_box.append(f"\n{completion_msg}")
                QTimer.singleShot(1000, lambda: self.generated_text_box.append(
                    "\n💫 Ready to assist with your next command!"
                ))
            self.status_label.setText("Ready")
        except Exception as e:
            self.handle_task_error(str(e))

    def handle_task_error(self, error_message):
        error_messages = [
            "Oops! A tiny hiccup occurred.",
            "Houston, we have a problem!",
            "Well, that didn't go as planned.",
            "A wild error appeared!",
            "Task failed successfully! (Just kidding, it failed)"
        ]
        import random
        error_msg = random.choice(error_messages)
        
        self.status_label.setText("Error occurred")
        self.generated_text_box.append(f"\n{error_msg}")
        self.generated_text_box.append(f"\nError details: {error_message}")
        self.generated_text_box.append("\nPlease try again or rephrase your request.")

    def play_button_sound(self):
        # Temporarily disable sound effects
        pass

    def animated_next_slide(self):
        next_index = (self.sliding_stack.currentIndex() + 1) % self.sliding_stack.count()
        current_widget = self.sliding_stack.currentWidget()
        next_widget = self.sliding_stack.widget(next_index)

        fade_out = QPropertyAnimation(current_widget, b"windowOpacity")
        fade_out.setDuration(400)
        fade_out.setStartValue(1.0)
        fade_out.setEndValue(0.0)

        fade_in = QPropertyAnimation(next_widget, b"windowOpacity")
        fade_in.setDuration(400)
        fade_in.setStartValue(0.0)
        fade_in.setEndValue(1.0)

        def on_fade_out_finished():
            self.sliding_stack.setCurrentIndex(next_index)
            fade_in.start()

        fade_out.finished.connect(on_fade_out_finished)
        fade_out.start()

    def play_startup_animation(self):
        anim = QPropertyAnimation(self, b"windowOpacity")
        anim.setDuration(1500)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.Type.InOutCubic)
        anim.start()
        self.fade_anim = anim

    def start_logo_animation(self):
        self.logo_label.start_fade_in()

    def create_svg_icon(self, svg_path, size):
        """Create an icon from SVG file with specified size"""
        if os.path.exists(svg_path):
            renderer = QSvgRenderer(svg_path)
            pixmap = QPixmap(size)
            pixmap.fill(Qt.GlobalColor.transparent)
            renderer.render(QPainter(pixmap))
            return QIcon(pixmap)
        return QIcon()  # Return empty icon if file doesn't exist

    def start_file_indexing(self):
        print("Starting file indexing process...")
        try:
            from file_indexing import FileIndexerThread
            base_dir = os.path.expanduser("~")
            print(f"Initializing file indexer with base directory: {base_dir}")
            
            self.file_indexer = FileIndexerThread(base_dir)
            # Connect signals using the correct syntax
            self.file_indexer.progress_updated.connect(self.update_file_indexing_status)
            self.file_indexer.indexing_complete.connect(self.file_indexing_complete)
            
            # Ensure the thread is properly started
            if not self.file_indexer.isRunning():
                print("Starting file indexer thread...")
                self.file_indexer.start()
            else:
                print("File indexer thread is already running")
                
        except Exception as e:
            print(f"Error starting file indexing: {e}")
        
    def update_file_indexing_status(self, status):
        print(f"Updating file indexing status: {status}")
        if self.file_indexing_status:
            self.file_indexing_status.update_status(status)
            
    def file_indexing_complete(self):
        print("File indexing completed")
        if self.file_indexing_status:
            self.file_indexing_status.set_complete()
            
    def check_system_resources(self):
        # Check CPU and memory usage
        cpu_percent = psutil.cpu_percent()
        memory = psutil.virtual_memory()
        
        # If system is under heavy load, pause indexing
        if cpu_percent > 80 or memory.percent > 80:
            if self.file_indexer and not self.file_indexer.is_paused:
                self.file_indexer.is_paused = True
                self.file_indexing_status.set_paused()
        else:
            if self.file_indexer and self.file_indexer.is_paused:
                self.file_indexer.is_paused = False
                self.file_indexing_status.set_resumed()
                
    def save_context_history(self):
        try:
            with open(SESSION_CONTEXT_FILE, "w", encoding="utf-8") as f:
                json.dump(self.context_history, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"Error saving context: {e}")

    def load_context_history(self):
        if os.path.exists(SESSION_CONTEXT_FILE):
            try:
                with open(SESSION_CONTEXT_FILE, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception as e:
                print(f"Error loading context: {e}")
        return []

    def save_context_summary(self):
        try:
            with open(SUMMARY_CONTEXT_FILE, "w", encoding="utf-8") as f:
                f.write(self.context_summary or "")
        except Exception as e:
            print(f"Error saving summary: {e}")

    def load_context_summary(self):
        if os.path.exists(SUMMARY_CONTEXT_FILE):
            try:
                with open(SUMMARY_CONTEXT_FILE, "r", encoding="utf-8") as f:
                    return f.read()
            except Exception as e:
                print(f"Error loading summary: {e}")
        return None

    def estimate_tokens(self, text):
        return max(1, len(text) // 4)

    def get_trimmed_context(self):
        # Format context as conversation
        context = self.context_history.copy()
        conversation = []
        for role, msg in context:
            if role == "user":
                conversation.append(f"User: {msg}")
            elif role == "ai":
                conversation.append(f"AI: {msg}")
        full_text = "\n".join(conversation)
        tokens = self.estimate_tokens(full_text)
        if tokens <= MAX_CONTEXT_TOKENS:
            return context, self.context_summary
        # Need to trim and summarize
        # Move oldest messages to summarize
        trimmed = []
        to_summarize = []
        running_tokens = 0
        for pair in reversed(context):
            role, msg = pair
            msg_tokens = self.estimate_tokens(msg)
            if running_tokens + msg_tokens <= MAX_CONTEXT_TOKENS:
                trimmed.insert(0, pair)
                running_tokens += msg_tokens
            else:
                to_summarize.insert(0, pair)
        # Start background summarization if needed
        if to_summarize:
            threading.Thread(target=self.summarize_context, args=(to_summarize,), daemon=True).start()
        return trimmed, self.context_summary

    def summarize_context(self, context_to_summarize):
        # Use AI to summarize the context
        from modules.ai_companion import generate_text
        conversation = []
        for role, msg in context_to_summarize:
            if role == "user":
                conversation.append(f"User: {msg}")
            elif role == "ai":
                conversation.append(f"AI: {msg}")
        text = "\n".join(conversation)
        prompt = f"Summarize the following conversation in 1000 tokens or less, preserving important facts, names, and context for future reference.\n\n{text}"
        summary = generate_text(prompt)
        # Truncate summary if needed
        summary_tokens = self.estimate_tokens(summary)
        if summary_tokens > MAX_SUMMARY_TOKENS:
            summary = summary[:MAX_SUMMARY_TOKENS * 4]
        self.context_summary = summary
        self.save_context_summary()

    def handle_file_search(self):
        # Ask user for search query
        query, ok = QInputDialog.getText(self, "File Search", "Enter file name, type, summary, or date:")
        if not ok or not query.strip():
            return
        # Use file_summary.json for detailed search
        from modules.file_indexing import search_indexed_files
        import json
        with open('file_summary.json', encoding='utf-8') as f:
            all_entries = json.load(f)
        # Find all matches (show all details)
        matches = [entry for entry in all_entries if any(query.strip().lower() in str(entry.get(field, '')).lower() for field in ['name', 'path', 'type', 'summary', 'label', 'metadata'])]
        if not matches:
            QMessageBox.information(self, "No Results", "No files found matching your query.")
            return
        dlg = FileSearchTab(matches, self)
        if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_path:
            from modules.file_management import open_file
            open_file(dlg.selected_path)

    def handle_file_open(self, query):
        # Use file_summary.json for detailed search
        from modules.file_indexing import search_indexed_files
        import json
        with open('file_summary.json', encoding='utf-8') as f:
            all_entries = json.load(f)
        matches = [entry for entry in all_entries if any(query.strip().lower() in str(entry.get(field, '')).lower() for field in ['name', 'path', 'type', 'summary', 'label', 'metadata'])]
        if not matches:
            QMessageBox.information(self, "No Results", "No files found matching your query.")
            return
        if len(matches) == 1:
            from modules.file_management import open_file
            open_file(matches[0]['path'])
        else:
            dlg = FileSearchTab(matches, self)
            if dlg.exec() == QDialog.DialogCode.Accepted and dlg.selected_path:
                from modules.file_management import open_file
                open_file(dlg.selected_path)

if __name__ == '__main__':
    app = QApplication(sys.argv)
    assistant = AIAssistantUI()
    assistant.show()
    sys.exit(app.exec())