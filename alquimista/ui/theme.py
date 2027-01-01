from __future__ import annotations

# Shared component dimensions, colors, and animation timings (Linear / Raycast aesthetic).
SOURCE_CARD_MIN_HEIGHT = 186
SOURCE_CARD_MAX_HEIGHT = 236
BLUR_RADIUS_NORMAL = 6
BLUR_RADIUS_HOVER = 10
BLUR_RADIUS_CLICK = 12
ANIMATION_DURATION_HOVER = 180
ANIMATION_DURATION_CLICK = 120
CARD_BACKGROUND = "#13161C"
CARD_HOVER_BACKGROUND = "#1A1E26"
SELECTED_BACKGROUND_GRADIENT_START = "#1B2030"
SELECTED_BACKGROUND_GRADIENT_END = "#151924"
SELECTED_HOVER_GRADIENT_START = "#21273A"
SELECTED_HOVER_GRADIENT_END = "#1A202E"
ACCENT_COLOR = "#5E6AD2"
TEXT_PRIMARY = "#F1F3F5"
TEXT_SECONDARY = "#8A93A2"
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication

LIGHT = {
    "window": "#F7F8FA",
    "sidebar": "#F1F3F6",
    "surface": "#FFFFFF",
    "surface_alt": "#EEF0F4",
    "text": "#111318",
    "muted": "#646C7A",
    "border": "#E1E4EA",
    "border_strong": "#C8CDD8",
    "primary": "#126E75",
    "primary_hover": "#0F5D63",
    "accent": "#5E6AD2",
    "success": "#16845B",
    "warning": "#B7791F",
    "danger": "#C2414B",
}

DARK = {
    "window": "#0C0E12",
    "sidebar": "#090B0E",
    "surface": "#13161C",
    "surface_alt": "#1A1E26",
    "text": "#F1F3F5",
    "muted": "#8A93A2",
    "border": "#232833",
    "border_strong": "#333A4A",
    "primary": "#5E6AD2",
    "primary_hover": "#6E7BF2",
    "accent": "#5E6AD2",
    "success": "#3FB97C",
    "warning": "#D99B38",
    "danger": "#E05D63",
}


def stylesheet(colors: dict[str, str]) -> str:
    return f"""
    * {{
        font-family: "Segoe UI Variable", "Segoe UI", "Segoe UI Emoji";
        font-size: 9.5pt;
        color: {colors["text"]};
    }}
    QMainWindow, QWidget#root {{
        background: {colors["window"]};
    }}
    QFrame#sidebar {{
        background: {colors["sidebar"]};
        border-right: 1px solid {colors["border"]};
    }}
    QLabel#brand {{
        font-size: 14pt;
        font-weight: 700;
        letter-spacing: -0.3px;
        color: {colors["text"]};
    }}
    QLabel#pageTitle {{
        font-size: 17pt;
        font-weight: 600;
        letter-spacing: -0.3px;
    }}
    QLabel#subtitle, QLabel[muted="true"] {{
        color: {colors["muted"]};
    }}
    QLabel#heroIcon {{
        font-size: 44pt;
        color: {colors["accent"]};
    }}
    QFrame#connectionPanel {{
        background: {colors["surface"]};
        border: 1px solid {colors["border"]};
        border-radius: 10px;
    }}
    QLabel#connectionIcon {{
        color: {colors["primary"]};
    }}
    QLabel#connectionLabel {{
        color: {colors["text"]};
        font-weight: 700;
        font-size: 11pt;
    }}
    QLabel#connectionState {{
        color: {colors["primary"]};
        background: {colors["surface_alt"]};
        border: 1px solid {colors["border"]};
        border-radius: 8px;
        padding: 8px 14px;
        font-weight: 600;
    }}
    QFrame#connectionSeparator {{
        color: {colors["border"]};
        background: {colors["border"]};
        max-height: 1px;
    }}
    QFrame#pageSummaryCard {{
        background: transparent;
        border: 0;
    }}
    QFrame#pageStat {{
        background: {colors["surface_alt"]};
        border: 1px solid {colors["border"]};
        border-radius: 8px;
    }}
    QLabel#pageStatValue {{
        color: {colors["text"]};
    }}
    QFrame#pageTableCard {{
        border: 1px solid {colors["border"]};
        border-radius: 10px;
    }}
    QFrame#selectionIntroCard {{
        background: {colors["surface"]};
        border: 1px solid {colors["border"]};
        border-radius: 10px;
    }}
    QFrame#markdownPreviewCard {{
        border: 1px solid {colors["border"]};
        border-radius: 10px;
    }}
    QFrame#markdownSection {{
        background: {colors["surface_alt"]};
        border: 1px solid {colors["border"]};
        border-radius: 12px;
    }}
    QPushButton#markdownSectionHeader {{
        text-align: left;
        border: 0;
        border-radius: 11px;
        padding: 10px 12px;
        background: transparent;
        font-weight: 700;
    }}
    QPushButton#markdownSectionHeader:hover {{
        background: {colors["surface"]};
        color: {colors["primary"]};
    }}
    QFrame#markdownOptionRow {{
        background: transparent;
        border: 0;
        border-bottom: 1px solid {colors["border"]};
    }}
    QPushButton#markdownTextButton {{
        border: 0;
        padding: 4px 6px;
        background: transparent;
        color: {colors["primary"]};
    }}
    QPushButton#markdownTextButton:hover {{
        background: {colors["surface_alt"]};
    }}
    QLabel#markdownPreviewStatus {{
        color: {colors["success"]};
        background: {colors["surface_alt"]};
        border: 1px solid {colors["border"]};
        border-radius: 10px;
        padding: 6px 10px;
        font-weight: 600;
    }}
    QFrame#consolidationControlsCard, QFrame#consolidationPreviewCard {{
        border-radius: 10px;
    }}
    QFrame#consolidationStep {{
        background: {colors["surface_alt"]};
        border: 1px solid {colors["border"]};
        border-radius: 8px;
    }}
    QLabel#consolidationStepNumber {{
        background: {colors["primary"]};
        color: white;
        border-radius: 13px;
        font-weight: 700;
    }}
    QFrame#consolidationSummary {{
        background: {colors["surface_alt"]};
        border: 1px solid {colors["border"]};
        border-radius: 8px;
    }}
    QFrame#syncStatCard {{
        background: {colors["surface_alt"]};
        border: 1px solid {colors["border"]};
        border-radius: 8px;
        padding: 8px;
    }}
    QLabel#syncScopeBadge {{
        background: {colors["surface_alt"]};
        color: {colors["primary"]};
        border: 1px solid {colors["border"]};
        padding: 4px 10px;
        border-radius: 6px;
        font-weight: 600;
    }}
    QFrame#consolidationMetric {{
        background: {colors["surface_alt"]};
        border: 1px solid {colors["border"]};
        border-radius: 10px;
    }}
    QLabel#consolidationMetricValue {{
        font-size: 16pt;
        font-weight: 700;
    }}
    QLabel#consolidationPreviewStatus {{
        color: {colors["primary"]};
        background: {colors["surface_alt"]};
        border: 1px solid {colors["border"]};
        border-radius: 10px;
        padding: 6px 10px;
        font-weight: 600;
    }}
    QLabel#consolidationPreviewStatus[stale="true"] {{
        color: {colors["warning"]};
    }}
    QLabel#consolidationEmpty {{
        color: {colors["muted"]};
        padding: 28px;
    }}
   QComboBox#connectionCombo {{
       border: 1px solid {colors["primary"]};
       border-radius: 14px;
       padding: 10px 42px 10px 14px;
       font-size: 11pt;
   }}
   QComboBox#connectionCombo::drop-down {{
       subcontrol-origin: padding;
       subcontrol-position: top right;
       width: 36px;
       border-left: 1px solid {colors["primary"]};
       border-top-right-radius: 14px;
       border-bottom-right-radius: 14px;
       background: transparent;
   }}
  QComboBox#connectionCombo::down-arrow {{
       image: none;
       width: 0;
       height: 0;
   }}
  QPushButton#connectionAction {{
       min-height: 56px;
       border-radius: 12px;
       padding: 10px 18px;
       font-size: 11pt;
       font-weight: 600;
   }}
   QPushButton#connectionAction:hover {{
       border-width: 2px;
   }}
   QPushButton#connectionAction[danger="true"] {{
       background: transparent;
       border: 2px solid {colors["danger"]};
       color: {colors["danger"]};
   }}
  QPushButton#connectionAction[danger="true"]:hover {{
      background: {colors["danger"]};
      color: white;
      border: 2px solid {colors["danger"]};
      border-radius: 12px;
  }}
   QLabel#metric {{
       font-size: 24pt;
       font-weight: 700;
       color: {colors["primary"]};
   }}
    QFrame#card, QGroupBox {{
        background: {colors["surface"]};
        border: 1px solid {colors["border"]};
        border-radius: 8px;
    }}
    QGroupBox {{
        margin-top: 12px;
        padding: 16px 12px 12px 12px;
        font-weight: 600;
    }}
    QGroupBox::title {{
        subcontrol-origin: margin;
        left: 12px;
        padding: 0 6px;
        color: {colors["muted"]};
    }}
    QPushButton {{
        background: {colors["surface_alt"]};
        border: 1px solid {colors["border"]};
        border-radius: 7px;
        padding: 6px 12px;
        font-weight: 500;
    }}
    QPushButton:hover {{
        border-color: {colors["border_strong"]};
        background: {colors["surface"]};
    }}
    QPushButton[primary="true"] {{
        background: {colors["primary"]};
        color: white;
        border-color: {colors["primary"]};
        font-weight: 600;
    }}
    QPushButton[primary="true"]:hover {{
        background: {colors["primary_hover"]};
        border-color: {colors["primary_hover"]};
    }}
    QPushButton[danger="true"] {{
        color: {colors["danger"]};
    }}
    QPushButton:disabled {{
        color: {colors["muted"]};
        background: {colors["surface"]};
        border-color: {colors["border"]};
    }}
    QPushButton#categoryPill {{
        border: 1px solid {colors["border"]};
        border-radius: 13px;
        padding: 4px 12px;
        background: {colors["surface"]};
        color: {colors["muted"]};
        font-size: 9pt;
        font-weight: 500;
    }}
    QPushButton#categoryPill:hover:!checked {{
        background: {colors["surface_alt"]};
        color: {colors["text"]};
        border-color: {colors["border_strong"]};
    }}
    QPushButton#categoryPill:checked {{
        background: {colors["surface_alt"]};
        color: {colors["text"]};
        border-color: {colors["primary"]};
        font-weight: 600;
    }}
    QPushButton#exportModeCard {{
        text-align: left;
        background: {colors["surface_alt"]};
        border: 1px solid {colors["border"]};
        border-radius: 8px;
        padding: 10px 12px;
        font-weight: 500;
        color: {colors["text"]};
    }}
    QPushButton#exportModeCard:hover {{
        border-color: {colors["border_strong"]};
        background: {colors["surface"]};
    }}
    QPushButton#exportModeCard:checked {{
        background: {colors["surface"]};
        border: 2px solid {colors["primary"]};
        font-weight: 600;
    }}
    QPushButton#sidebarAdvancedToggle {{
        text-align: left;
        border: 0;
        border-radius: 6px;
        padding: 6px 8px;
        background: transparent;
        color: {colors["muted"]};
        font-size: 8.5pt;
        font-weight: 600;
    }}
    QPushButton#sidebarAdvancedToggle:hover {{
        background: {colors["surface_alt"]};
        color: {colors["text"]};
    }}
    QPushButton#navButton {{
        text-align: left;
        border: 0;
        border-left: 2px solid transparent;
        border-radius: 9px;
        padding: 7px 10px;
        background: transparent;
        color: {colors["muted"]};
        font-weight: 500;
    }}
    QPushButton#navButton:hover {{
        background: {colors["surface_alt"]};
        color: {colors["text"]};
    }}
    QPushButton#navButton:checked {{
        background: {colors["surface_alt"]};
        color: {colors["text"]};
        border-left: 2px solid {colors["primary"]};
        font-weight: 600;
    }}
    QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QTextEdit {{
        background: {colors["surface_alt"]};
        border: 1px solid {colors["border"]};
        border-radius: 6px;
        padding: 6px 9px;
        selection-background-color: {colors["primary"]};
    }}
    QLineEdit:focus, QComboBox:focus, QSpinBox:focus, QTextEdit:focus {{
        border: 1px solid {colors["primary"]};
        background: {colors["surface"]};
    }}
    QTreeWidget, QTableWidget, QListWidget {{
        background: {colors["surface"]};
        alternate-background-color: {colors["surface_alt"]};
        border: 1px solid {colors["border"]};
        border-radius: 8px;
        outline: 0;
        gridline-color: {colors["border"]};
    }}
    QTreeWidget::item, QTableWidget::item {{
        padding: 5px 6px;
    }}
    QTreeWidget::item:hover, QTableWidget::item:hover {{
        background: {colors["surface_alt"]};
    }}
    QTreeWidget::item:selected, QTableWidget::item:selected {{
        background: {colors["surface_alt"]};
        color: {colors["text"]};
    }}
    QWidget#treeTitleCell {{
        background: {colors["surface"]};
    }}
    QHeaderView::section {{
        background: {colors["surface"]};
        color: {colors["muted"]};
        border: 0;
        border-bottom: 1px solid {colors["border"]};
        padding: 7px 8px;
        font-size: 8.5pt;
        font-weight: 600;
    }}
    QScrollBar:vertical {{
        background: transparent;
        width: 7px;
        margin: 2px 0;
    }}
    QScrollBar::handle:vertical {{
        background: {colors["border_strong"]};
        border-radius: 3px;
        min-height: 28px;
    }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
        height: 0;
    }}
    QScrollBar:horizontal {{
        background: transparent;
        height: 7px;
        margin: 0 2px;
    }}
    QScrollBar::handle:horizontal {{
        background: {colors["border_strong"]};
        border-radius: 3px;
        min-width: 28px;
    }}
    QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{
        width: 0;
    }}
    QProgressBar {{
        border: 0;
        background: {colors["surface_alt"]};
        border-radius: 4px;
        height: 8px;
        text-align: center;
        font-weight: 600;
        font-size: 8.5pt;
    }}
    QProgressBar::chunk {{
        background: {colors["primary"]};
        border-radius: 4px;
    }}
    QFrame#metricCard {{
        background: {colors["surface"]};
        border: 1px solid {colors["border"]};
        border-radius: 8px;
        padding: 10px;
    }}
    QFrame#metricCard:hover {{
        border-color: {colors["border_strong"]};
    }}
    QLabel#metricCardValue {{
        font-size: 17pt;
        font-weight: 600;
        letter-spacing: -0.3px;
        color: {colors["text"]};
    }}
    QLabel#metricCardTitle {{
        font-size: 8.5pt;
        font-weight: 600;
        color: {colors["muted"]};
    }}
    QLabel#statusBadge {{
        padding: 3px 8px;
        border-radius: 6px;
        font-size: 8.5pt;
        font-weight: 600;
    }}
    QLabel#statusBadgeSuccess {{
        background: {colors["surface_alt"]};
        color: {colors["success"]};
        border: 1px solid {colors["success"]};
        border-radius: 6px;
        padding: 3px 8px;
        font-weight: 600;
        font-size: 8.5pt;
    }}
    QLabel#statusBadgeWarning {{
        background: {colors["surface_alt"]};
        color: {colors["warning"]};
        border: 1px solid {colors["warning"]};
        border-radius: 6px;
        padding: 3px 8px;
        font-weight: 600;
        font-size: 8.5pt;
    }}
    QLabel#statusBadgeDanger {{
        background: {colors["surface_alt"]};
        color: {colors["danger"]};
        border: 1px solid {colors["danger"]};
        border-radius: 6px;
        padding: 3px 8px;
        font-weight: 600;
        font-size: 8.5pt;
    }}
    QLabel#statusBadgeInfo {{
        background: {colors["surface_alt"]};
        color: {colors["primary"]};
        border: 1px solid {colors["primary"]};
        border-radius: 6px;
        padding: 3px 8px;
        font-weight: 600;
        font-size: 8.5pt;
    }}
    QPushButton#presetButton {{
        background: {colors["surface_alt"]};
        border: 1px solid {colors["border"]};
        border-radius: 8px;
        padding: 6px 12px;
        font-weight: 600;
        font-size: 9.5pt;
    }}
    QPushButton#presetButton:hover {{
        border-color: {colors["primary"]};
        background: {colors["surface"]};
    }}
    QPushButton#presetButton[active="true"] {{
        background: {colors["primary"]};
        color: white;
        border-color: {colors["primary"]};
    }}
    QFrame#spaceCard {{
        background: {colors["surface"]};
        border: 1px solid {colors["border"]};
        border-radius: 12px;
        padding: 12px;
    }}
    QFrame#spaceCard:hover {{
        border-color: {colors["primary"]};
        background: {colors["surface_alt"]};
    }}
    QFrame#logFilterBar {{
        background: transparent;
        border: 0;
    }}
    QPushButton#logFilterBtn {{
        background: {colors["surface_alt"]};
        border: 1px solid {colors["border"]};
        border-radius: 6px;
        padding: 4px 8px;
        font-size: 8.5pt;
        font-weight: 600;
    }}
    QPushButton#logFilterBtn:hover {{
        border-color: {colors["primary"]};
    }}
    QPushButton#logFilterBtn[active="true"] {{
        background: {colors["primary"]};
        color: white;
        border-color: {colors["primary"]};
    }}
    QLabel#wizardBadge {{
        background: {colors["surface_alt"]};
        color: {colors["text"]};
        border: 1px solid {colors["border"]};
        border-radius: 10px;
        font-size: 8.5pt;
        font-weight: 700;
        padding: 2px 6px;
    }}
    QLabel#wizardBadge[active="true"] {{
        background: {colors["primary"]};
        color: white;
        border-color: {colors["primary"]};
    }}
    QTextEdit#logTerminal {{
        font-family: "Cascadia Code", "Consolas", "Courier New", monospace;
        font-size: 9pt;
        background: {colors["surface_alt"]};
        border: 1px solid {colors["border"]};
        border-radius: 8px;
        line-height: 1.4;
    }}
    QScrollArea {{
        border: 0;
        background: transparent;
    }}
    """


def apply_theme(app: QApplication, mode: str) -> None:
    if mode == "system":
        is_dark = app.palette().color(QPalette.ColorRole.Window).lightness() < 128
        colors = DARK if is_dark else LIGHT
    else:
        colors = DARK if mode == "dark" else LIGHT
    app.setStyle("Fusion")
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor(colors["window"]))
    palette.setColor(QPalette.ColorRole.Base, QColor(colors["surface"]))
    palette.setColor(QPalette.ColorRole.Text, QColor(colors["text"]))
    palette.setColor(QPalette.ColorRole.WindowText, QColor(colors["text"]))
    palette.setColor(QPalette.ColorRole.Button, QColor(colors["surface_alt"]))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor(colors["text"]))
    palette.setColor(QPalette.ColorRole.Highlight, QColor(colors["primary"]))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    app.setPalette(palette)
    app.setStyleSheet(stylesheet(colors))

