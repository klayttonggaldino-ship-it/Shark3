"""Tema escuro do Shark3.

Inspirado no visual do Stacher7 (apenas referência de design, sem código/assets dele):
fundo quase preto, cards, sidebar de ícones e acento roxo (#7b2cbf).
"""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPalette, QPen, QPixmap
from PySide6.QtWidgets import QApplication

from .paths import UI_DIR

# --- tokens de cor -----------------------------------------------------------
BG = "#141414"          # fundo do app
SIDEBAR = "#171717"     # navegação lateral
SURFACE = "#1f1f1f"     # cards
SURFACE2 = "#242424"    # superfícies elevadas / hover
SURFACE3 = "#2b2b2b"    # hover mais forte
BORDER = "#333333"
BORDER_SOFT = "#2a2a2a"
TEXT = "#f1f1f1"
MUTED = "#828282"
ACCENT = "#7b2cbf"
ACCENT_HOVER = "#9342d9"
ACCENT_SOFT = "#2a1a3d"
ACCENT_TEXT = "#c9a6ff"
SUCCESS = "#40c057"
WARNING = "#fab005"
DANGER = "#fa5252"


QSS = """
* { font-family: "Segoe UI", "Inter", "Noto Sans", sans-serif; color: @TEXT@; }
QWidget { font-size: 10pt; }
QMainWindow, QDialog, QMessageBox { background: @BG@; }
QLabel, QCheckBox, QRadioButton { background: transparent; }
QLabel#muted, QLabel#hint { color: @MUTED@; }
QLabel#hint { font-size: 9pt; }
QLabel#title { font-size: 14pt; font-weight: 700; }
QLabel#pageTitle { font-size: 16pt; font-weight: 700; }
QLabel#pageSub { color: @MUTED@; font-size: 9.5pt; }
QLabel#sectionTitle { color: @TEXT@; font-size: 10.5pt; font-weight: 600; }
QLabel#emptyIcon { font-size: 56pt; color: #3a3a3a; }
QLabel#emptyText { color: @MUTED@; font-size: 11pt; }
QLabel#badge { background: @ACCENT_SOFT@; color: @ACCENT_TEXT@; border-radius: 8px; padding: 3px 9px;
               font-size: 9pt; font-weight: 600; }

/* --- barra superior --- */
QWidget#topBar { background: @BG@; border-bottom: 1px solid @BORDER_SOFT@; }
QToolButton#topMenu {
    background: transparent; border: none; color: #a3a3a3; padding: 6px 10px; border-radius: 8px;
    font-size: 9.5pt;
}
QToolButton#topMenu:hover { color: @TEXT@; background: @SURFACE2@; }
QToolButton#topMenu::menu-indicator { image: none; width: 0px; }
QFrame#segment { background: @SURFACE@; border: 1px solid @BORDER_SOFT@; border-radius: 16px; }
QPushButton#seg {
    background: transparent; border: none; color: @MUTED@; padding: 6px 18px; border-radius: 12px;
    font-size: 9.5pt; font-weight: 600;
}
QPushButton#seg:hover { color: @TEXT@; }
QPushButton#seg:checked { background: @ACCENT@; color: #ffffff; }
QLabel#statusBadge {
    color: @MUTED@; font-size: 8.5pt; font-weight: 700; border: 1px solid @BORDER@;
    border-radius: 12px; padding: 4px 11px; margin-right: 6px;
}
QLabel#statusBadge[warn="true"] { color: #ff8787; border-color: #8c3b3b; }
QToolButton#topIcon { background: transparent; border: none; border-radius: 9px; color: #a3a3a3; font-size: 13pt; }
QToolButton#topIcon:hover { background: @SURFACE2@; color: @TEXT@; }

/* --- campo de URL --- */
QFrame#urlBar { background: @SURFACE@; border: 1px solid @BORDER_SOFT@; border-radius: 15px; }
QFrame#urlBar QLabel { background: transparent; }
QLineEdit#urlInput {
    background: transparent; border: none; padding: 8px 2px; font-size: 10.5pt;
    selection-background-color: @ACCENT@; selection-color: white;
}
QComboBox#inline {
    background: transparent; border: none; color: #bcbcbc; padding: 6px 26px 6px 10px;
    font-size: 9.5pt;
}
QComboBox#inline:hover { color: @TEXT@; }
QComboBox#inline::drop-down { border: none; width: 22px; }
QComboBox#inline::down-arrow { image: url(@ARROW_DOWN@); width: 11px; height: 11px; }
QFrame#vline { background: @BORDER@; }
QPushButton#downloadBtn { background: @ACCENT@; border: none; border-radius: 12px; }
QPushButton#downloadBtn:hover { background: @ACCENT_HOVER@; }
QPushButton#downloadBtn:pressed { background: #67239f; }

/* --- toolbar --- */
QWidget#toolbar { background: transparent; }
QToolButton#toolIcon { background: transparent; border: none; border-radius: 9px; padding: 0px; }
QToolButton#toolIcon:hover { background: @SURFACE2@; }
QToolButton#toolIcon:pressed { background: @SURFACE3@; }
QLineEdit#toolSearch {
    background: @SURFACE@; border: 1px solid @BORDER_SOFT@; border-radius: 16px;
    padding: 7px 12px 7px 8px;
}
QLineEdit#toolSearch:focus { border-color: @ACCENT@; }
QPushButton#folderPill {
    background: transparent; border: 1px solid @ACCENT@; color: @ACCENT_TEXT@;
    border-radius: 16px; padding: 6px 14px; font-size: 9pt;
}
QPushButton#folderPill:hover { background: @ACCENT_SOFT@; }
QPushButton#outline {
    background: transparent; border: 1px solid @ACCENT@; color: @ACCENT_TEXT@;
    border-radius: 19px; padding: 8px 22px; font-weight: 600;
}
QPushButton#outline:hover { background: @ACCENT_SOFT@; }

/* --- cards --- */
QFrame#card { background: @SURFACE@; border: 1px solid @BORDER_SOFT@; border-radius: 14px; }
QFrame#listPane { background: @SURFACE@; border: 1px solid @BORDER_SOFT@; border-radius: 12px; }
QLabel#emptyTitle { font-size: 12pt; font-weight: 600; }

/* --- entradas --- */
QLineEdit, QSpinBox, QDoubleSpinBox, QComboBox, QPlainTextEdit {
    background: @SURFACE2@; border: 1px solid @BORDER@; border-radius: 10px; padding: 8px 12px;
    selection-background-color: @ACCENT@; selection-color: white;
}
QLineEdit:focus, QSpinBox:focus, QDoubleSpinBox:focus, QComboBox:focus, QPlainTextEdit:focus {
    border-color: @ACCENT@;
}
QLineEdit:disabled, QComboBox:disabled, QSpinBox:disabled { color: #6b6b6b; }
QLineEdit#search { background: @SURFACE@; border-color: @BORDER_SOFT@; padding: 7px 12px; }
QPlainTextEdit { font-family: "Cascadia Mono", "Consolas", monospace; font-size: 9pt; border-radius: 12px; }

QComboBox { padding-right: 30px; }
QComboBox::drop-down { border: none; width: 28px; }
QComboBox::down-arrow { image: url(@ARROW_DOWN@); width: 12px; height: 12px; }
QComboBox QAbstractItemView {
    background: @SURFACE@; border: 1px solid @BORDER@; selection-background-color: @ACCENT_SOFT@;
    selection-color: @ACCENT_TEXT@; outline: 0; padding: 5px;
}
QSpinBox::up-button, QDoubleSpinBox::up-button {
    subcontrol-origin: border; subcontrol-position: top right; width: 20px; border: none; background: transparent;
}
QSpinBox::down-button, QDoubleSpinBox::down-button {
    subcontrol-origin: border; subcontrol-position: bottom right; width: 20px; border: none; background: transparent;
}
QSpinBox::up-arrow, QDoubleSpinBox::up-arrow { image: url(@ARROW_UP@); width: 10px; height: 10px; }
QSpinBox::down-arrow, QDoubleSpinBox::down-arrow { image: url(@ARROW_DOWN@); width: 10px; height: 10px; }

/* --- botões --- */
QPushButton {
    background: @SURFACE2@; border: 1px solid @BORDER@; border-radius: 10px; padding: 8px 14px;
}
QPushButton:hover { background: @SURFACE3@; }
QPushButton:pressed { background: #343434; }
QPushButton:disabled { color: #6b6b6b; background: #1c1c1c; border-color: #262626; }
QPushButton#primary {
    background: @ACCENT@; border: none; color: white; font-weight: 600; padding: 9px 22px;
}
QPushButton#primary:hover { background: @ACCENT_HOVER@; }
QPushButton#primary:disabled { background: #3a2450; color: #a98bc4; }
QPushButton#ghost { background: transparent; border: none; color: #c0c0c0; padding: 7px 10px; border-radius: 8px; }
QPushButton#ghost:hover { background: @SURFACE2@; color: @TEXT@; }
QPushButton#ghost:disabled { color: #5d5d5d; background: transparent; }
QPushButton#chip {
    background: transparent; border: 1px solid @BORDER@; border-radius: 14px;
    color: @MUTED@; padding: 5px 14px; font-size: 9pt;
}
QPushButton#chip:hover { color: @TEXT@; border-color: #454545; }
QPushButton#chip:checked { background: @ACCENT_SOFT@; border-color: @ACCENT@; color: @ACCENT_TEXT@; }
QToolButton { background: transparent; border: none; border-radius: 10px; padding: 6px 9px; font-size: 13pt; }
QToolButton:hover { background: @SURFACE2@; }

/* --- checkboxes --- */
QCheckBox, QRadioButton { spacing: 9px; }
QCheckBox::indicator {
    width: 17px; height: 17px; border-radius: 5px; border: 1px solid #4a4a4a; background: @SURFACE2@;
}
QCheckBox::indicator:hover { border-color: @ACCENT@; }
QCheckBox::indicator:checked { background: @ACCENT@; border-color: @ACCENT@; image: url(@CHECK@); }
QTreeView::indicator {
    width: 17px; height: 17px; border-radius: 5px; border: 1px solid #4a4a4a; background: @SURFACE2@;
}
QTreeView::indicator:checked { background: @ACCENT@; border-color: @ACCENT@; image: url(@CHECK@); }

/* --- abas (usadas em diálogos) --- */
QTabWidget::pane { border: none; top: -1px; }
QTabBar { background: transparent; }
QTabBar::tab { background: transparent; color: @MUTED@; padding: 8px 18px; margin-right: 4px; border-radius: 10px; }
QTabBar::tab:selected { background: @SURFACE2@; color: @TEXT@; }
QTabBar::tab:hover:!selected { color: @TEXT@; }

/* --- listas/árvore --- */
QTreeWidget, QTreeView, QListWidget { background: transparent; border: none; outline: 0; }
QTreeView::item, QListWidget::item { border: none; }
QTreeView { selection-background-color: transparent; }
QTreeView::branch { background: transparent; }
QTreeView::branch:selected { background: transparent; }
QTreeView::branch:hover { background: transparent; }
QTreeView::branch:closed:has-children { image: url(@BRANCH_CLOSED@); }
QTreeView::branch:open:has-children { image: url(@BRANCH_OPEN@); }
QHeaderView::section {
    background: transparent; color: @MUTED@; border: none; border-bottom: 1px solid @BORDER_SOFT@;
    padding: 8px 8px; font-size: 9pt;
}
QListWidget#nav { background: @SIDEBAR@; border-right: 1px solid @BORDER_SOFT@; padding: 10px; }
QListWidget#nav::item { padding: 11px 13px; border-radius: 9px; margin-bottom: 3px; color: #c8c8c8; }
QListWidget#nav::item:selected { background: @ACCENT_SOFT@; color: @ACCENT_TEXT@; }
QListWidget#nav::item:hover:!selected { background: @SURFACE2@; }

/* --- rolagem --- */
QScrollArea { border: none; background: transparent; }
QScrollBar:vertical { width: 9px; background: transparent; margin: 2px; }
QScrollBar::handle:vertical { background: #3a3a3a; border-radius: 4px; min-height: 30px; }
QScrollBar::handle:vertical:hover { background: #525252; }
QScrollBar:horizontal { height: 9px; background: transparent; margin: 2px; }
QScrollBar::handle:horizontal { background: #3a3a3a; border-radius: 4px; min-width: 30px; }
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page {
    background: none; border: none; width: 0; height: 0;
}

/* --- progresso --- */
QProgressBar {
    background: @SURFACE2@; border: none; border-radius: 3px; max-height: 6px;
    text-align: center; color: transparent;
}
QProgressBar::chunk { background: @ACCENT@; border-radius: 3px; }

/* --- menus/tooltips --- */
QMenu { background: @SURFACE@; border: 1px solid @BORDER@; padding: 6px; border-radius: 10px; }
QMenu::item { padding: 7px 24px; border-radius: 6px; }
QMenu::item:selected { background: @ACCENT_SOFT@; color: @ACCENT_TEXT@; }
QMenu::separator { height: 1px; background: #38383c; margin: 5px 8px; }
QToolTip { background: @SURFACE2@; color: @TEXT@; border: 1px solid @BORDER@; padding: 6px; }

/* --- barra de status --- */
QStatusBar { background: @SIDEBAR@; border-top: 1px solid @BORDER_SOFT@; }
QStatusBar QLabel { color: @MUTED@; font-size: 9pt; }
QStatusBar::item { border: none; }

/* --- diálogos --- */
QMessageBox, QDialog { background: @BG@; }
QGroupBox { border: 1px solid @BORDER_SOFT@; border-radius: 12px; margin-top: 14px; padding: 14px 12px 10px 12px; }
QGroupBox::title { subcontrol-origin: margin; left: 14px; padding: 0 6px; color: @MUTED@; }
QDialogButtonBox QPushButton { min-width: 86px; }
QDialog QListWidget#nav { border: none; border-right: 1px solid @BORDER_SOFT@; border-radius: 0; }
QDialog QListWidget#nav::item { padding: 10px 12px; margin: 2px 8px; }

/* --- YouTube (estilo YMusic) --- */
QWidget#ytPage, QWidget#ytMain { background: @BG@; }
QFrame#ytSidebar { background: #161616; border-right: 1px solid @BORDER_SOFT@; }
QLabel#ytBrand { font-size: 14pt; font-weight: 700; }
QLabel#ytBrandSub { color: @MUTED@; font-size: 8pt; }
QToolButton#ytHamburger { background: transparent; border: none; border-radius: 8px; }
QToolButton#ytHamburger:hover { background: @SURFACE2@; }
QToolButton#ytNav {
    background: transparent; border: none; border-left: 3px solid transparent; border-radius: 8px;
    color: #c8c8c8; padding: 10px 12px; font-size: 9.5pt; text-align: left;
}
QToolButton#ytNav:hover { background: @SURFACE2@; color: @TEXT@; }
QToolButton#ytNav:checked { background: @ACCENT_SOFT@; border-left: 3px solid @ACCENT@; color: @ACCENT_TEXT@; }
QToolButton#ytNavAction {
    background: transparent; border: none; border-left: 3px solid transparent; border-radius: 8px;
    color: #c8c8c8; padding: 10px 12px; font-size: 9.5pt; text-align: left;
}
QToolButton#ytNavAction:hover { background: @SURFACE2@; color: @TEXT@; }
QWidget#ytHeader { background: @BG@; border-bottom: 1px solid @BORDER_SOFT@; }
QLabel#ytTitle { font-size: 15pt; font-weight: 700; }
QToolButton#ytTab { background: transparent; border: none; border-bottom: 2px solid transparent; border-radius: 0; }
QToolButton#ytTab:hover { background: @SURFACE2@; }
QToolButton#ytTab:checked { border-bottom: 2px solid @ACCENT@; }
QToolButton#ytIconBtn { background: transparent; border: none; border-radius: 9px; color: #d0d0d0; }
QToolButton#ytIconBtn:hover { background: @SURFACE2@; color: @TEXT@; }
QFrame#ytSearchWrap { background: @BG@; }
QLineEdit#ytSearch {
    background: @SURFACE@; border: 1px solid @BORDER@; border-radius: 18px; padding: 9px 16px;
}
QLineEdit#ytSearch:focus { border-color: @ACCENT@; }
QPushButton#ytChip {
    background: transparent; border: 1px solid @BORDER@; border-radius: 15px; padding: 7px 16px;
    color: #d0d0d0; font-size: 9.5pt;
}
QPushButton#ytChip:hover { background: @SURFACE2@; color: @TEXT@; }
QPushButton#ytChip:checked { background: @ACCENT@; border-color: @ACCENT@; color: #ffffff; }
QFrame#ytCard { background: transparent; border-radius: 12px; }
QFrame#ytCard:hover { background: #1b1b1b; }
QLabel#ytCardTitle { font-size: 9.5pt; font-weight: 600; }
QLabel#ytCardSub { color: @MUTED@; font-size: 8.5pt; }
QToolButton#ytMore { background: transparent; border: none; border-radius: 7px; color: #a0a0a0; font-size: 13pt; }
QToolButton#ytMore:hover { background: @SURFACE3@; color: @TEXT@; }
QLabel#ytKindBadge {
    background: @ACCENT_SOFT@; color: @ACCENT_TEXT@; border-radius: 7px; padding: 3px 9px;
    font-size: 8pt; font-weight: 700;
}
QLabel#ytSectionTitle { font-size: 11pt; font-weight: 700; }
QLabel#ytDetailTitle { font-size: 16pt; font-weight: 700; }
QLabel#ytDetailMeta { color: @MUTED@; font-size: 9.5pt; }
QPushButton#ytPrimary {
    background: @ACCENT@; border: none; border-radius: 17px; color: #ffffff;
    font-weight: 600; padding: 9px 20px;
}
QPushButton#ytPrimary:hover { background: @ACCENT_HOVER@; }
QPushButton#ytGhost {
    background: transparent; border: 1px solid @BORDER@; border-radius: 17px;
    color: @TEXT@; padding: 9px 18px;
}
QPushButton#ytGhost:hover { background: @SURFACE2@; }
QPushButton#ytBack { background: transparent; border: none; color: @MUTED@; padding: 6px 8px; }
QPushButton#ytBack:hover { color: @TEXT@; }
QListWidget#ytTracks {
    background: @SURFACE@; border: 1px solid @BORDER_SOFT@; border-radius: 12px; padding: 6px;
}
QListWidget#ytTracks::item { padding: 9px 10px; border-radius: 8px; }
QListWidget#ytTracks::item:selected { background: @ACCENT_SOFT@; color: @ACCENT_TEXT@; }
QLabel#ytPlaceholderIcon { font-size: 52pt; color: #3a3a3a; }
QLabel#ytPlaceholderTitle { font-size: 15pt; font-weight: 700; }
QLabel#ytPlaceholderText { color: @MUTED@; font-size: 10pt; }
QFrame#ytSkeleton { background: #242424; border-radius: 10px; }
QLabel#ytSkeletonLine { background: #242424; border-radius: 5px; }
QScrollArea#ytGrid { background: transparent; }
QWidget#ytGridInner { background: transparent; }
QWidget#ytBrowse { background: @BG@; }

/* --- filtros de pesquisa --- */
QToolButton#ytFilterBtn {
    background: transparent; border: 1px solid @BORDER@; border-radius: 18px; color: #d0d0d0;
    padding: 6px 14px; font-size: 9.5pt;
}
QToolButton#ytFilterBtn:hover { background: @SURFACE2@; color: @TEXT@; }
QToolButton#ytFilterBtn[active="true"] { background: @ACCENT_SOFT@; border-color: @ACCENT@; color: @ACCENT_TEXT@; }
QToolButton#ytFilterBtn::menu-indicator { image: none; width: 0px; }
QLabel#ytFilterBadge {
    background: @ACCENT@; color: #ffffff; border-radius: 10px; min-width: 20px; max-width: 20px;
    min-height: 20px; max-height: 20px; font-size: 8pt; font-weight: 700;
}
QFrame#ytFilterPopup { background: transparent; }
QFrame#ytFilterPanel { background: #1b1723; border: 1px solid #3b3350; border-radius: 16px; }
QLabel#ytFilterTitle { font-size: 13pt; font-weight: 700; color: #ffffff; }
QFrame#ytFilterLine { background: #322b45; border: none; }
QLabel#ytFilterHeading { color: #9b93ad; font-size: 8pt; font-weight: 700; }
QPushButton#ytFilterChip {
    background: #221d2d; border: 1px solid #383049; border-radius: 17px; color: #d6d0e2;
    padding: 6px 14px; font-size: 9pt;
}
QPushButton#ytFilterChip:hover { background: #2c2539; color: #ffffff; }
QPushButton#ytFilterChip:checked { background: @ACCENT@; border-color: @ACCENT_HOVER@; color: #ffffff; font-weight: 600; }
QPushButton#ytFilterClear {
    background: transparent; border: none; color: @ACCENT_TEXT@; padding: 8px 10px; font-weight: 600;
}
QPushButton#ytFilterClear:hover { color: #ffffff; }
QPushButton#ytFilterCancel {
    background: transparent; border: 1px solid @BORDER@; border-radius: 17px; color: @TEXT@;
    padding: 8px 20px;
}
QPushButton#ytFilterCancel:hover { background: @SURFACE2@; }

/* --- player cheio --- */
QWidget#ytFullPlayer { background: #0c0a10; }
QWidget#ytPlayerLeft { background: transparent; }
QLabel#ytPlayerTitle { font-size: 15pt; font-weight: 700; color: #ffffff; }
QLabel#ytPlayerChannel { color: #c9c2d8; font-size: 9.5pt; }
QToolButton#ytPlayerIcon { background: transparent; border: none; border-radius: 19px; }
QToolButton#ytPlayerIcon:hover { background: rgba(255,255,255,28); }
QPushButton#ytQualityPill {
    background: rgba(255,255,255,22); border: 1px solid rgba(255,255,255,34); border-radius: 16px;
    color: #ffffff; padding: 7px 16px; min-height: 30px; font-size: 9pt; font-weight: 600;
}
QPushButton#ytQualityPill:hover { background: rgba(255,255,255,38); }
QPushButton#ytQualityPill::menu-indicator { image: none; width: 0px; }
QToolButton#ytPlayBig {
    background: @ACCENT@; border: none; border-radius: 30px;
}
QToolButton#ytPlayBig:hover { background: @ACCENT_HOVER@; }
QToolButton#ytPlaySmall { background: transparent; border: none; border-radius: 22px; }
QToolButton#ytPlaySmall:hover { background: rgba(255,255,255,30); }
QLabel#ytTimeLabel { color: #d8d2e4; font-size: 9pt; }
QLabel#ytPlayerStatus { font-size: 9pt; color: transparent; }
QLabel#ytPlayerStatus[state="loading"] { color: @ACCENT_TEXT@; }
QLabel#ytPlayerStatus[state="error"] { color: @DANGER@; }
QLabel#ytPlayerStatus[state="ok"] { color: transparent; }
QSlider#ytSeek { background: transparent; }
QSlider#ytSeek::groove:horizontal { height: 4px; background: rgba(255,255,255,40); border-radius: 2px; }
QSlider#ytSeek::sub-page:horizontal { background: #9b4dff; border-radius: 2px; }
QSlider#ytSeek::add-page:horizontal { background: rgba(255,255,255,40); border-radius: 2px; }
QSlider#ytSeek::handle:horizontal { width: 12px; height: 12px; margin: -4px 0; border-radius: 6px; background: #ffffff; }
QSlider#ytSeek::handle:horizontal:hover { background: @ACCENT_TEXT@; }
QFrame#ytQueuePanel { background: #14111b; border-left: 1px solid #2a2436; }
QLabel#ytQueueHeading { font-size: 12pt; font-weight: 700; color: #ffffff; }
QLabel#ytQueueCount { color: #9b93ad; font-size: 9.5pt; }
QToolButton#ytQueueTool { background: transparent; border: none; border-radius: 17px; }
QToolButton#ytQueueTool:hover { background: rgba(255,255,255,22); }
QToolButton#ytQueueTool:checked { background: @ACCENT_SOFT@; }
QListWidget#ytQueue { background: transparent; border: none; outline: none; }
QListWidget#ytQueue::item { background: transparent; border: none; }
QWidget#ytQueueRow { background: transparent; }
QWidget#ytQueueRow:hover { background: rgba(255,255,255,16); }
QLabel#ytQueueTitle { color: #f1f1f1; font-size: 9.5pt; font-weight: 600; }
QLabel#ytQueueTitleCurrent { color: @ACCENT_TEXT@; font-size: 9.5pt; font-weight: 700; }
QLabel#ytQueueSub { color: #948ca6; font-size: 8.5pt; }
QToolButton#ytQueueMore { background: transparent; border: none; border-radius: 14px; }
QToolButton#ytQueueMore:hover { background: rgba(255,255,255,28); }
QToolButton#ytQueueMore::menu-indicator { image: none; width: 0px; }

/* --- mini player --- */
QFrame#ytMiniBar { background: #1a1622; border-top: 1px solid #2f2840; }
QToolButton#ytMiniBtn { background: transparent; border: none; border-radius: 17px; }
QToolButton#ytMiniBtn:hover { background: rgba(255,255,255,22); }
QToolButton#ytMiniBtn:checked { background: @ACCENT_SOFT@; }
QToolButton#ytMiniBtn::menu-indicator { image: none; width: 0px; }
QToolButton#ytMiniPlay { background: @ACCENT@; border: none; border-radius: 19px; }
QToolButton#ytMiniPlay:hover { background: @ACCENT_HOVER@; }
QLabel#ytMiniTitle { color: #ffffff; font-size: 9.5pt; font-weight: 600; }
QLabel#ytMiniSub { color: #9b93ad; font-size: 8.5pt; }
QLabel#ytMiniTime { color: #b8b0c8; font-size: 8.5pt; }
QSlider#ytVolume { background: transparent; }
QSlider#ytVolume::groove:horizontal { height: 4px; background: rgba(255,255,255,36); border-radius: 2px; }
QSlider#ytVolume::sub-page:horizontal { background: #9b4dff; border-radius: 2px; }
QSlider#ytVolume::add-page:horizontal { background: rgba(255,255,255,36); border-radius: 2px; }
QSlider#ytVolume::handle:horizontal { width: 11px; height: 11px; margin: -4px 0; border-radius: 5px; background: #ffffff; }
"""


def ensure_icons() -> dict[str, str]:
    """Gera os pequenos ícones (check/setas/chevrons) usados pelo QSS."""
    UI_DIR.mkdir(parents=True, exist_ok=True)

    def make(name: str, points: list[tuple[float, float]], color: str, width: float) -> str:
        pm = QPixmap(16, 16)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor(color), width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        path = QPainterPath()
        path.moveTo(*points[0])
        for pt in points[1:]:
            path.lineTo(*pt)
        p.drawPath(path)
        p.end()
        path_str = UI_DIR / name
        pm.save(str(path_str), "PNG")
        return path_str.as_posix()

    def make_filled(name: str, draw) -> str:
        pm = QPixmap(16, 16)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        draw(p)
        p.end()
        path_str = UI_DIR / name
        pm.save(str(path_str), "PNG")
        return path_str.as_posix()

    def folder(p: QPainter, color: str = "#8f8f8f") -> None:
        path = QPainterPath()
        path.moveTo(1.5, 4.0)
        path.lineTo(6.0, 4.0)
        path.lineTo(7.6, 5.8)
        path.lineTo(14.5, 5.8)
        path.lineTo(14.5, 12.6)
        path.lineTo(1.5, 12.6)
        path.closeSubpath()
        p.setPen(QPen(QColor(color), 1.2))
        p.setBrush(QColor(color))
        p.drawPath(path)

    def link(p: QPainter) -> None:
        pen = QPen(QColor("#8f8f8f"), 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.save()
        p.translate(8, 8)
        p.rotate(-45)
        p.drawRoundedRect(QRectF(-6.0, -2.4, 7.4, 4.8), 2.4, 2.4)
        p.drawRoundedRect(QRectF(-1.4, -2.4, 7.4, 4.8), 2.4, 2.4)
        p.restore()

    def arrow_down(p: QPainter, color: str = "#8f8f8f", width: float = 1.8) -> None:
        pen = QPen(QColor(color), width)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        p.setPen(pen)
        p.drawLine(8, 3, 8, 12)
        p.drawLine(4.5, 8.5, 8, 12)
        p.drawLine(11.5, 8.5, 8, 12)

    def x_mark(p: QPainter) -> None:
        pen = QPen(QColor("#8f8f8f"), 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawLine(4.5, 4.5, 11.5, 11.5)
        p.drawLine(11.5, 4.5, 4.5, 11.5)

    def retry(p: QPainter) -> None:
        pen = QPen(QColor("#8f8f8f"), 1.8)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(3, 3, 10, 10), 40 * 16, 285 * 16)
        p.drawLine(11.5, 2.5, 11.5, 6)
        p.drawLine(11.5, 6, 8, 5.2)

    def trash(p: QPainter) -> None:
        pen = QPen(QColor("#8f8f8f"), 1.6)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.drawLine(3, 4.5, 13, 4.5)
        p.drawLine(6.5, 2.5, 9.5, 2.5)
        p.drawLine(4.4, 5.2, 5.0, 13)
        p.drawLine(11.6, 5.2, 11.0, 13)
        p.drawLine(5.0, 13, 11.0, 13)
        p.drawLine(6.6, 7.5, 6.8, 11)
        p.drawLine(9.4, 7.5, 9.2, 11)

    def search(p: QPainter) -> None:
        pen = QPen(QColor("#8f8f8f"), 1.7)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(3, 3, 8, 8))
        p.drawLine(10.2, 10.2, 13.2, 13.2)

    return {
        "CHECK": make("check.png", [(4, 8.5), (7, 11.5), (12, 5)], "#ffffff", 2.2),
        "CHECK_MUTED": make("check_muted.png", [(4, 8.5), (7, 11.5), (12, 5)], MUTED, 2.1),
        "ARROW_DOWN": make("arrow_down.png", [(4, 6), (8, 10), (12, 6)], MUTED, 1.8),
        "ARROW_UP": make("arrow_up.png", [(4, 10), (8, 6), (12, 10)], MUTED, 1.8),
        "BRANCH_CLOSED": make("branch_closed.png", [(6, 4), (10, 8), (6, 12)], MUTED, 1.7),
        "BRANCH_OPEN": make("branch_open.png", [(4, 6), (8, 10), (12, 6)], MUTED, 1.7),
        "FOLDER": make_filled("folder.png", folder),
        "FOLDER_ACCENT": make_filled("folder_accent.png", lambda p: folder(p, ACCENT_TEXT)),
        "LINK": make_filled("link.png", link),
        "ARROW_WHITE": make_filled("arrow_white.png", lambda p: arrow_down(p, "#ffffff", 2.0)),
        "DOWNLOAD": make_filled("download.png", lambda p: arrow_down(p, MUTED, 1.8)),
        "X": make_filled("x.png", x_mark),
        "RETRY": make_filled("retry.png", retry),
        "TRASH": make_filled("trash.png", trash),
        "SEARCH": make_filled("search.png", search),
    }


def install(app: QApplication) -> None:
    app.setStyle("Fusion")
    font = QFont("Segoe UI", 10)
    font.setStyleHint(QFont.StyleHint.SansSerif)
    app.setFont(font)
    pal = QPalette()
    for role, color in {
        QPalette.ColorRole.Window: BG, QPalette.ColorRole.WindowText: TEXT, QPalette.ColorRole.Base: SURFACE,
        QPalette.ColorRole.AlternateBase: SURFACE2, QPalette.ColorRole.Text: TEXT, QPalette.ColorRole.Button: SURFACE2,
        QPalette.ColorRole.ButtonText: TEXT, QPalette.ColorRole.Highlight: ACCENT,
        QPalette.ColorRole.HighlightedText: "#ffffff", QPalette.ColorRole.ToolTipBase: SURFACE2,
        QPalette.ColorRole.ToolTipText: TEXT, QPalette.ColorRole.PlaceholderText: "#6f6f6f",
    }.items():
        pal.setColor(role, QColor(color))
    app.setPalette(pal)
    qss = QSS
    tokens = {
        "BG": BG, "SIDEBAR": SIDEBAR, "SURFACE": SURFACE, "SURFACE2": SURFACE2, "SURFACE3": SURFACE3,
        "BORDER": BORDER, "BORDER_SOFT": BORDER_SOFT, "TEXT": TEXT, "MUTED": MUTED, "ACCENT": ACCENT,
        "ACCENT_HOVER": ACCENT_HOVER, "ACCENT_SOFT": ACCENT_SOFT, "ACCENT_TEXT": ACCENT_TEXT,
        **ensure_icons(),
    }
    for key, val in tokens.items():
        qss = qss.replace(f"@{key}@", val)
    app.setStyleSheet(qss)
