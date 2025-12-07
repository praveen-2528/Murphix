import sys
from PyQt6.QtWidgets import (
    QApplication, QMainWindow, QWidget, QTextEdit, QVBoxLayout, QHBoxLayout,
    QPushButton, QTabWidget, QFileDialog, QLabel, QSplitter, QListWidget
)
from PyQt6.QtGui import QIcon, QFont
from PyQt6.QtCore import Qt

class EchoBoardWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle('EchoBoard - Murphix')
        self.setGeometry(100, 100, 1200, 800)
        self.setWindowIcon(QIcon('icons/logo.png'))  # Use your logo icon
        self.init_ui()

    def init_ui(self):
        # Main layout
        main_widget = QWidget()
        main_layout = QHBoxLayout()
        main_widget.setLayout(main_layout)
        self.setCentralWidget(main_widget)

        # Sidebar for AI actions
        sidebar = QVBoxLayout()
        sidebar.setAlignment(Qt.AlignmentFlag.AlignTop)
        btn_outline = QPushButton('Outline')
        btn_edit = QPushButton('Edit')
        btn_generate = QPushButton('Generate')
        btn_upload = QPushButton('Upload')
        btn_save = QPushButton('Save')
        for btn in [btn_outline, btn_edit, btn_generate, btn_upload, btn_save]:
            btn.setMinimumHeight(40)
            sidebar.addWidget(btn)
        sidebar.addStretch()
        sidebar_widget = QWidget()
        sidebar_widget.setLayout(sidebar)
        sidebar_widget.setFixedWidth(120)

        # Splitter for editor and canvas
        splitter = QSplitter(Qt.Orientation.Horizontal)

        # Tabs: Document Editor and Canvas
        tabs = QTabWidget()
        # Rich Text Editor Tab
        self.text_editor = QTextEdit()
        self.text_editor.setFont(QFont('Arial', 12))
        tabs.addTab(self.text_editor, 'Document Editor')
        # Canvas/Brainstorming Tab (placeholder)
        self.canvas_placeholder = QLabel('Canvas/Brainstorming Area (Coming Soon)')
        self.canvas_placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        tabs.addTab(self.canvas_placeholder, 'Canvas')

        splitter.addWidget(tabs)
        splitter.setSizes([900, 300])

        # Add widgets to main layout
        main_layout.addWidget(sidebar_widget)
        main_layout.addWidget(splitter)

        # Connect buttons to placeholder methods
        btn_outline.clicked.connect(self.ai_outline)
        btn_edit.clicked.connect(self.ai_edit)
        btn_generate.clicked.connect(self.ai_generate)
        btn_upload.clicked.connect(self.upload_document)
        btn_save.clicked.connect(self.save_document)

    # Placeholder methods for AI actions
    def ai_outline(self):
        # TODO: Connect to AI backend
        self.text_editor.append('\n[AI] Outline feature coming soon.')

    def ai_edit(self):
        # TODO: Connect to AI backend
        self.text_editor.append('\n[AI] Edit feature coming soon.')

    def ai_generate(self):
        # TODO: Connect to AI backend
        self.text_editor.append('\n[AI] Generate feature coming soon.')

    def upload_document(self):
        file_path, _ = QFileDialog.getOpenFileName(self, 'Upload Document', '', 'Text Files (*.txt);;All Files (*)')
        if file_path:
            with open(file_path, 'r', encoding='utf-8') as f:
                self.text_editor.setPlainText(f.read())

    def save_document(self):
        file_path, _ = QFileDialog.getSaveFileName(self, 'Save Document', '', 'Text Files (*.txt);;All Files (*)')
        if file_path:
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(self.text_editor.toPlainText())

if __name__ == '__main__':
    app = QApplication(sys.argv)
    window = EchoBoardWindow()
    window.show()
    sys.exit(app.exec()) 