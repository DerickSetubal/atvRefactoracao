"""Bounded project-file navigator; emits paths without owning workflow actions."""
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor, QStandardItem, QStandardItemModel
from PySide6.QtWidgets import QTreeView

from core.backup import EXCLUDED


class ProjectTree(QTreeView):
    path_activated = Signal(str)
    visible_suffixes = {'.glb', '.sh', '.json', '.png', '.wgsl', '.go', '.rs', '.py', '.html', '.md'}

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setHeaderHidden(True)
        self.doubleClicked.connect(self._activate)
        self.tree_model = QStandardItemModel(self)
        self.setModel(self.tree_model)

    def populate(self, project):
        self.tree_model.clear()
        count = 0

        def visit(path, parent, depth=0):
            nonlocal count
            if depth > 12 or count >= 4000:
                return
            try:
                entries = sorted(path.iterdir(), key=lambda item: (not item.is_dir(), item.name.lower()))
            except OSError:
                return
            for item_path in entries:
                if count >= 4000:
                    break
                if item_path.is_symlink() or item_path.name in EXCLUDED or item_path.name.startswith('.') or item_path.name == 'vendor':
                    continue
                if item_path.is_dir():
                    node = QStandardItem(item_path.name)
                    node.setEditable(False)
                    node.setData(str(item_path), Qt.ItemDataRole.UserRole)
                    parent.appendRow(node)
                    count += 1
                    visit(item_path, node, depth + 1)
                elif item_path.suffix.lower() in self.visible_suffixes or item_path.name == 'Makefile':
                    node = QStandardItem(item_path.name)
                    node.setEditable(False)
                    node.setData(str(item_path), Qt.ItemDataRole.UserRole)
                    if item_path.name == 'manifest.json':
                        node.setForeground(QColor('#d5bf82'))
                    elif item_path.suffix == '.glb':
                        node.setForeground(QColor('#84cdb8'))
                    parent.appendRow(node)
                    count += 1

        visit(Path(project), self.tree_model.invisibleRootItem())
        self.expandToDepth(0)

    def _activate(self, index):
        path = index.data(Qt.ItemDataRole.UserRole)
        if path:
            self.path_activated.emit(path)
