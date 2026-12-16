#!/usr/bin/env python3
import argparse,sys
from pathlib import Path
from PySide6.QtWidgets import QApplication,QMessageBox
from ui.main_window import MainWindow
STYLE='''QWidget{background:#152226;color:#e2ebe7;font-size:13px} QMainWindow::separator,QSplitter::handle{background:#3a4b4b;width:5px;height:5px} QMenuBar,QToolBar,QMenu{background:#1f3135} QToolButton,QPushButton{background:#223b3d;border:1px solid #41605a;border-radius:5px;padding:7px 10px} QToolButton:hover,QPushButton:hover{background:#34524e} QToolButton:disabled,QPushButton:disabled{color:#6f8280;background:#192729} QTreeView,QPlainTextEdit,QLineEdit,QSpinBox,QComboBox{background:#0e191d;border:1px solid #3a5150;selection-background-color:#41635c} QTabBar::tab{padding:9px 14px;background:#233539} QTabBar::tab:selected{background:#42655e;color:#fff} QPlainTextEdit{font-family:monospace} QLabel{padding:2px}'''
def main():
    p=argparse.ArgumentParser();p.add_argument('--project');a=p.parse_args();app=QApplication([sys.argv[0]]);app.setApplicationName('POLIGLOTA Studio');app.setStyle('Fusion');app.setStyleSheet(STYLE)
    root=Path(__file__).resolve().parents[2];project=a.project or (str(root) if (root/'Makefile').is_file() else None)
    try:w=MainWindow(project);w.show();return app.exec()
    except Exception as e:QMessageBox.critical(None,'Studio',str(e));return 1
if __name__=='__main__':sys.exit(main())
