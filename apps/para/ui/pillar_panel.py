import os
import subprocess
import shutil
from PySide6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QTreeView, 
    QFileSystemModel, QHeaderView, QMenu, QLineEdit, QComboBox,
    QPushButton, QWidget
)
from PySide6.QtCore import Qt, Signal, QPoint, QDir
from PySide6.QtGui import QAction, QDragEnterEvent, QDropEvent, QDragLeaveEvent

class ParaTreeView(QTreeView):
    """Subclassed QTreeView to override default drag/drop behavior and force our move logic."""
    dropped = Signal(str, str) # src_path, dst_dir

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QTreeView.DragDrop)
        self.setDefaultDropAction(Qt.MoveAction)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()
            # UI Feedback
            self.setProperty("drag_active", "true")
            self.style().unpolish(self)
            self.style().polish(self)

    def dragLeaveEvent(self, event: QDragLeaveEvent):
        self.setProperty("drag_active", "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def dropEvent(self, event: QDropEvent):
        self.setProperty("drag_active", "false")
        self.style().unpolish(self)
        self.style().polish(self)

        urls = event.mimeData().urls()
        model = self.model()
        
        # Determine target directory
        index = self.indexAt(event.pos())
        if index.isValid():
            target_path = model.filePath(index)
            if os.path.isdir(target_path):
                dst_dir = target_path
            else:
                dst_dir = os.path.dirname(target_path)
        else:
            dst_dir = model.rootPath()

        for url in urls:
            src_path = url.toLocalFile()
            if os.path.exists(src_path):
                self.dropped.emit(src_path, dst_dir)
        
        event.acceptProposedAction()

class PillarPanel(QFrame):
    file_dropped = Signal(str, str)     # src_path, dst_dir
    file_deleted = Signal(str)          # path_to_delete
    file_conversion_requested = Signal(str, str) # src_path, target_ext ('.md' or '.ipynb')

    def __init__(self, title, root_path, object_name, icon, parent=None):
        super().__init__(parent)
        self.root_path = root_path
        self._title = title
        self._icon = icon
        self._collapsed = False
        
        self.setObjectName(object_name)
        self.setAcceptDrops(True)
        self.setMinimumWidth(200)
        
        # Consistent layout specification
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.setSpacing(4)

        # Ensure root path exists
        if not os.path.exists(root_path):
            os.makedirs(root_path, exist_ok=True)

        # 1. Header Area
        header_layout = QHBoxLayout()
        header_layout.setContentsMargins(4, 4, 4, 4)
        
        self.title_label = QLabel(f"{icon}  {title}")
        self.title_label.setObjectName("pillar_title")
        self.title_label.setStyleSheet("font-weight: bold; font-size: 14px;")
        self.title_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)
        
        self.collapse_btn = QPushButton("«")
        self.collapse_btn.setFixedSize(24, 24)
        self.collapse_btn.setStyleSheet("""
            QPushButton { background: #1a1a2a; border: 1px solid #2c2c36; border-radius: 4px; color: #58a6ff; font-weight: bold; }
            QPushButton:hover { background: #2c2c36; border-color: #00f0ff; }
        """)
        self.collapse_btn.clicked.connect(self.toggle_collapse)
        
        header_layout.addWidget(self.title_label)
        header_layout.addStretch()
        header_layout.addWidget(self.collapse_btn)
        layout.addLayout(header_layout)

        # 2. Tool Area (Search & Sort)
        self.tool_widget = QWidget()
        tool_layout = QHBoxLayout(self.tool_widget)
        tool_layout.setContentsMargins(0, 4, 0, 4)
        tool_layout.setSpacing(6)
        
        self.search_bar = QLineEdit()
        self.search_bar.setObjectName("pillar_search")
        self.search_bar.setPlaceholderText(f"🔍 Search {title.capitalize()}...")
        
        self.sort_combo = QComboBox()
        self.sort_combo.addItems(["Name (A-Z)", "Name (Z-A)", "Date Modified"])
        
        tool_layout.addWidget(self.search_bar)
        tool_layout.addWidget(self.sort_combo)
        layout.addWidget(self.tool_widget)

        # 3. The Main Content (File Tree)
        self.model = QFileSystemModel()
        self.model.setRootPath(root_path)
        self.model.setReadOnly(False)
        self.model.setFilter(QDir.AllEntries | QDir.NoDotAndDotDot | QDir.Hidden)

        self.tree = ParaTreeView()
        self.tree.setModel(self.model)
        self.tree.setRootIndex(self.model.index(root_path))
        self.tree.setSelectionMode(QTreeView.ExtendedSelection)
        self.tree.setSortingEnabled(True)
        self.tree.sortByColumn(0, Qt.AscendingOrder)
        self.tree.setAnimated(True)

        # Connect the custom tree's drop signal to our panel's signal
        self.tree.dropped.connect(self.file_dropped.emit)

        # QSS Property hooks 
        self.tree.setProperty("show-decoration-selected", "1")

        # UI Styling
        self.tree.header().setSectionResizeMode(QHeaderView.Stretch)
        self.tree.setColumnHidden(1, True) # Size
        self.tree.setColumnHidden(2, True) # Type
        self.tree.setColumnHidden(3, True) # Date Modified
        self.tree.header().hide()
        
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.show_context_menu)
        
        # Connect search and sort logic
        self.search_bar.textChanged.connect(self.on_search_changed)
        self.sort_combo.currentIndexChanged.connect(self.on_sort_changed)

        # 4. Footer Area (Status)
        self.footer_label = QLabel()
        self.footer_label.setObjectName("item_count_footer")
        self.footer_label.setAlignment(Qt.AlignCenter)
        self.footer_label.setStyleSheet("color: #a0a0a0; font-size: 11px;")

        # Initial status update
        self.update_footer_status()

        layout.addWidget(self.tree, stretch=1)
        layout.addWidget(self.footer_label)

    def toggle_collapse(self):
        self._collapsed = not self._collapsed
        
        # UI Elements to hide
        self.tool_widget.setVisible(not self._collapsed)
        self.tree.setVisible(not self._collapsed)
        self.footer_label.setVisible(not self._collapsed)
        
        if self._collapsed:
            self.setMinimumWidth(45)
            self.setMaximumWidth(45)
            self.collapse_btn.setText("»")
            self.title_label.setText(self._icon) 
            self.title_label.setAlignment(Qt.AlignCenter)
        else:
            self.setMinimumWidth(200)
            self.setMaximumWidth(10000)
            self.collapse_btn.setText("«")
            self.title_label.setText(f"{self._icon}  {self._title}")
            self.title_label.setAlignment(Qt.AlignLeft | Qt.AlignVCenter)

    def update_footer_status(self, *args):
        # Calculate item count in root directory
        root_index = self.model.index(self.root_path)
        item_count = self.model.rowCount(root_index)
        
        # Calculate selected objects
        selected_count = len(self.tree.selectionModel().selectedRows())
        
        status_text = f"{item_count} items | {selected_count} selected"
        self.footer_label.setText(status_text)

    def on_search_changed(self, text):
        filters = []
        if text:
            filters.append(f"*{text}*")
        self.model.setNameFilters(filters)
        self.model.setNameFilterDisables(False) # Hide non-matching items
        self.update_footer_status()

    def on_sort_changed(self, index):
        if index == 0:
             self.tree.sortByColumn(0, Qt.AscendingOrder)
        elif index == 1:
             self.tree.sortByColumn(0, Qt.DescendingOrder)
        elif index == 2:
             self.tree.sortByColumn(3, Qt.DescendingOrder) # Assumes column 3 is Date Modified, but it's hidden. The model sorts using it.

    def show_context_menu(self, position: QPoint):
        index = self.tree.indexAt(position)
        menu = QMenu()
        
        # Determine target directory for "New" actions
        if index.isValid():
            target_path = self.model.filePath(index)
            # If we right click a file, we probably want to create sibling or in same dir
            creation_dir = target_path if os.path.isdir(target_path) else os.path.dirname(target_path)
            
            # Primary Action: System Default
            open_default_action = QAction("📂  Open in System Viewer", self)
            open_default_action.triggered.connect(lambda: os.startfile(target_path))
            menu.addAction(open_default_action)
            
            menu.addSeparator()

            rename_action = QAction("Rename", self)
            rename_action.triggered.connect(lambda: self.tree.edit(index))
            menu.addAction(rename_action)

            delete_action = QAction("Delete", self)
            delete_action.triggered.connect(lambda checked=False, p=target_path: self.file_deleted.emit(p))
            menu.addAction(delete_action)

            menu.addSeparator()
            
            new_folder_action = QAction("📁  New Folder Here", self)
            new_folder_action.triggered.connect(lambda: self.create_new_folder(creation_dir))
            menu.addAction(new_folder_action)
            
            menu.addSeparator()

            open_explorer_action = QAction("Open in File Explorer", self)
            open_explorer_action.triggered.connect(lambda: self.open_in_explorer(target_path))
            menu.addAction(open_explorer_action)

            open_vscode_action = QAction("Open in VSCode", self)
            open_vscode_action.triggered.connect(lambda: self.open_in_vscode(target_path))
            menu.addAction(open_vscode_action)

            # Context-aware conversion
            if target_path.endswith(".md"):
                menu.addSeparator()
                convert_action = QAction("Convert to Notebook (.ipynb)", self)
                convert_action.triggered.connect(lambda checked=False, p=target_path: self.file_conversion_requested.emit(p, ".ipynb"))
                menu.addAction(convert_action)
            elif target_path.endswith(".ipynb"):
                menu.addSeparator()
                convert_action = QAction("Convert to Markdown (.md)", self)
                convert_action.triggered.connect(lambda checked=False, p=target_path: self.file_conversion_requested.emit(p, ".md"))
                menu.addAction(convert_action)
        else:
            # Clicked empty space
            new_folder_action = QAction("📁  New Folder (at root)", self)
            new_folder_action.triggered.connect(lambda: self.create_new_folder(self.root_path))
            menu.addAction(new_folder_action)

        menu.exec_(self.tree.viewport().mapToGlobal(position))

    def create_new_folder(self, parent_path: str):
        """Create a new folder and trigger rename mode."""
        base_name = "New Folder"
        new_path = os.path.join(parent_path, base_name)
        
        counter = 1
        while os.path.exists(new_path):
            new_path = os.path.join(parent_path, f"{base_name} {counter}")
            counter += 1
            
        try:
            os.makedirs(new_path, exist_ok=True)
            # After creation, we need to find the new index to edit it
            # Model might need a moment to see the change or we can force it
            idx = self.model.index(new_path)
            if idx.isValid():
                self.tree.scrollTo(idx)
                self.tree.edit(idx)
        except Exception as e:
            print(f"Error creating folder: {e}")

    def open_in_explorer(self, path):
        """Open the directory containing the file and select it."""
        path = os.path.normpath(path)
        if os.path.exists(path):
            if os.path.isfile(path):
                subprocess.run(['explorer', '/select,', path])
            else:
                os.startfile(path)

    def open_in_vscode(self, path):
        """Open the file or folder in VSCode."""
        path = os.path.normpath(path)
        if os.path.exists(path):
            code_bin = shutil.which('code')
            if code_bin:
                subprocess.Popen([code_bin, path], shell=True)
            else:
                # Fallback: hope it's on PATH
                subprocess.Popen(['code', path], shell=True)

    # Panel level drag/drop handlers for space outside the tree
    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            event.acceptProposedAction()

    def dropEvent(self, event: QDropEvent):
        urls = event.mimeData().urls()
        for url in urls:
            src_path = url.toLocalFile()
            if os.path.exists(src_path):
                self.file_dropped.emit(src_path, self.root_path)
        event.acceptProposedAction()

    def reveal_path(self, path: str):
        """Highlight and scroll to a specific file or folder within this pillar."""
        index = self.model.index(path)
        if index.isValid():
            # Expand ancestors
            parent = index.parent()
            while parent.isValid():
                self.tree.expand(parent)
                parent = parent.parent()
            
            self.tree.setCurrentIndex(index)
            self.tree.scrollTo(index)
            return True
        return False

    def update_root_path(self, new_root_path: str):
        """Update the displayed root directory for this Pillar dynamically."""
        self.root_path = new_root_path
        if not os.path.exists(new_root_path):
            os.makedirs(new_root_path, exist_ok=True)
        self.model.setRootPath(new_root_path)
        self.tree.setRootIndex(self.model.index(new_root_path))
        self.update_footer_status()
