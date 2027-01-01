from __future__ import annotations

from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QComboBox,
    QFormLayout,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QSplitter,
    QTableWidget,
    QVBoxLayout,
    QWidget,
)

from ..components import button, card, page_header


def build_consolidation_page(window: Any) -> QWidget:
    page, layout = page_header(
        "Consolidação de pacotes",
        "Escolha uma predefinição ou personalize como seus documentos serão agrupados para o NotebookLM.",
        "📦",
    )

    splitter = QSplitter(Qt.Orientation.Horizontal)

    # Left column: Simple presets -> Grouping -> Collapsible advanced settings
    controls_scroll = QScrollArea()
    controls_scroll.setWidgetResizable(True)
    controls_scroll.setMinimumWidth(0)
    controls_scroll.setSizePolicy(
        QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding
    )
    controls_widget = QWidget()
    controls_layout = QVBoxLayout(controls_widget)
    controls_layout.setContentsMargins(0, 0, 10, 0)
    controls_layout.setSpacing(12)

    controls_card, controls_card_layout = card()
    controls_card.setObjectName("consolidationControlsCard")
    controls_card_layout.setContentsMargins(16, 16, 16, 16)
    controls_card_layout.setSpacing(14)

    # 1. Quick Presets
    preset_section = QVBoxLayout()
    preset_section.setSpacing(6)
    preset_title = QLabel("1. Escolha rápida")
    preset_title.setStyleSheet("font-size: 10.5pt; font-weight: 700;")
    preset_section.addWidget(preset_title)

    preset_hint = QLabel(
        "Aplica automaticamente o agrupamento e os limites ideais para cada destino."
    )
    preset_hint.setObjectName("subtitle")
    preset_hint.setWordWrap(True)
    preset_section.addWidget(preset_hint)

    preset_row = QHBoxLayout()
    preset_row.setSpacing(8)
    for preset_title_text, preset_key, tooltip in [
        (
            "NotebookLM (Recomendado)",
            "notebooklm",
            "Agrupa por espaço com margem segura abaixo de 500 mil palavras por fonte.",
        ),
        (
            "Arquivo Único",
            "single_file",
            "Junta todas as páginas selecionadas em um único arquivo Markdown.",
        ),
        (
            "Por Módulo",
            "by_module",
            "Separa um arquivo consolidado para cada módulo principal.",
        ),
    ]:
        preset_btn = button(
            preset_title_text,
            lambda _checked=False, k=preset_key: window.apply_consolidation_preset(k),
        )
        preset_btn.setObjectName("presetButton")
        preset_btn.setToolTip(tooltip)
        preset_row.addWidget(preset_btn)
    preset_row.addStretch()
    preset_section.addLayout(preset_row)
    controls_card_layout.addLayout(preset_section)

    # 2. Grouping & Naming (clean, always visible)
    window.con_group = QComboBox()
    for label, value in [
        ("Tudo em uma sequência", "single"),
        ("Separar por fonte", "source"),
        ("Separar por espaço", "space"),
        ("Separar por módulo — profundidade escolhida", "module"),
        ("Separar por módulo e submódulo", "module_submodule"),
        ("Separar por fonte e módulo (recomendado)", "source_module"),
        ("Separar por fonte, módulo e submódulo", "source_module_submodule"),
        ("Grupos definidos manualmente", "manual"),
    ]:
        window.con_group.addItem(label, value)

    window.con_pages = QSpinBox()
    window.con_pages.setRange(1, 10_000)
    window.con_chars = QSpinBox()
    window.con_chars.setRange(1_000, 100_000_000)
    window.con_depth = QSpinBox()
    window.con_depth.setRange(1, 10)
    window.con_depth.setToolTip(
        "1 = primeiro módulo abaixo da raiz; 2 = módulo e submódulo; e assim por diante."
    )
    window.con_depth_choice = QComboBox()
    for level in range(1, 11):
        detail = "módulo principal" if level == 1 else f"módulo + {level - 1} subnível(is)"
        window.con_depth_choice.addItem(f"Nível {level} — {detail}", level)
    window.con_depth_choice.currentIndexChanged.connect(window._depth_choice_changed)
    window.con_depth_example = QLabel()
    window.con_depth_example.setObjectName("subtitle")
    window.con_depth_example.setWordWrap(True)
    window.con_prefix = QLineEdit()
    window.con_prefix.setPlaceholderText("Opcional (ex.: docs)")
    window.con_hierarchy = QCheckBox("Repetir títulos das pastas antes de cada página")

    grouping_frame = QFrame()
    grouping_frame.setObjectName("consolidationStep")
    grouping_layout = QVBoxLayout(grouping_frame)
    grouping_layout.setContentsMargins(14, 12, 14, 12)
    grouping_layout.setSpacing(8)

    grouping_title = QLabel("2. Como separar os arquivos")
    grouping_title.setStyleSheet("font-size: 10.5pt; font-weight: 700;")
    grouping_layout.addWidget(grouping_title)

    grouping_form = QFormLayout()
    grouping_form.setSpacing(8)
    grouping_form.addRow("Agrupamento", window.con_group)
    grouping_form.addRow("Prefixo do arquivo", window.con_prefix)
    grouping_layout.addLayout(grouping_form)

    window.con_group_help = QLabel()
    window.con_group_help.setObjectName("subtitle")
    window.con_group_help.setWordWrap(True)
    grouping_layout.addWidget(window.con_group_help)

    window.con_filename_preview = QLabel("Exemplo de arquivo: pacote-01.md")
    window.con_filename_preview.setObjectName("subtitle")
    grouping_layout.addWidget(window.con_filename_preview)
    controls_card_layout.addWidget(grouping_frame)

    # 3. Collapsible Advanced Limits & Depth
    advanced_frame = QFrame()
    advanced_frame.setObjectName("consolidationStep")
    advanced_layout = QVBoxLayout(advanced_frame)
    advanced_layout.setContentsMargins(14, 10, 14, 10)
    advanced_layout.setSpacing(8)

    advanced_toggle = QPushButton("Ajustes avançados (limites e profundidade) ▸")
    advanced_toggle.setObjectName("markdownSectionHeader")
    advanced_toggle.setCheckable(True)
    advanced_toggle.setChecked(False)
    advanced_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
    advanced_layout.addWidget(advanced_toggle)

    advanced_body = QWidget()
    advanced_body_layout = QVBoxLayout(advanced_body)
    advanced_body_layout.setContentsMargins(0, 4, 0, 2)
    advanced_body_layout.setSpacing(8)

    limits_form = QFormLayout()
    limits_form.setSpacing(8)
    limits_form.addRow("Máximo de páginas", window.con_pages)
    limits_form.addRow("Máximo de caracteres", window.con_chars)
    limits_form.addRow("Profundidade dos módulos", window.con_depth_choice)
    advanced_body_layout.addLayout(limits_form)
    advanced_body_layout.addWidget(window.con_depth_example)
    advanced_body_layout.addWidget(window.con_hierarchy)
    advanced_body.setVisible(False)
    advanced_layout.addWidget(advanced_body)

    def _toggle_advanced(checked: bool) -> None:
        advanced_body.setVisible(checked)
        advanced_toggle.setText(
            "Ajustes avançados (limites e profundidade) ▾"
            if checked
            else "Ajustes avançados (limites e profundidade) ▸"
        )

    advanced_toggle.toggled.connect(_toggle_advanced)
    controls_card_layout.addWidget(advanced_frame)

    # Compact rule summary
    summary = QFrame()
    summary.setObjectName("consolidationSummary")
    summary_layout = QVBoxLayout(summary)
    summary_layout.setContentsMargins(12, 10, 12, 10)
    summary_layout.setSpacing(4)
    summary_title = QLabel("Resumo ativo")
    summary_title.setStyleSheet("font-weight: 600; font-size: 9pt;")
    summary_layout.addWidget(summary_title)
    window.con_summary = QLabel()
    window.con_summary.setObjectName("subtitle")
    window.con_summary.setWordWrap(True)
    summary_layout.addWidget(window.con_summary)
    controls_card_layout.addWidget(summary)

    # Primary actions
    actions = QHBoxLayout()
    actions.setSpacing(8)
    window.preview_consolidation_button = button(
        "Atualizar prévia", window.preview_consolidation
    )
    window.generate_consolidation_button = button(
        "Gerar pacotes", window.run_consolidation, primary=True
    )
    actions.addWidget(window.preview_consolidation_button)
    actions.addWidget(window.generate_consolidation_button)
    if hasattr(window, "open_drive_publish_dialog"):
        actions.addWidget(
            button("Publicar no Google Drive", window.open_drive_publish_dialog)
        )
    actions.addStretch()
    controls_card_layout.addLayout(actions)

    controls_layout.addWidget(controls_card)
    controls_layout.addStretch()
    controls_scroll.setWidget(controls_widget)
    splitter.addWidget(controls_scroll)

    # Right column: Live Distribution Preview
    preview_card, preview_layout = card()
    preview_card.setObjectName("consolidationPreviewCard")
    preview_card.setMinimumWidth(0)
    preview_card.setSizePolicy(
        QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding
    )
    preview_layout.setContentsMargins(16, 16, 16, 16)
    preview_layout.setSpacing(12)

    preview_header = QHBoxLayout()
    preview_title_block = QVBoxLayout()
    preview_title_block.setSpacing(2)
    preview_title = QLabel("Prévia dos pacotes")
    preview_title.setStyleSheet("font-size: 12pt; font-weight: 700;")
    preview_subtitle = QLabel("Veja quantos arquivos serão gerados antes de consolidar.")
    preview_subtitle.setObjectName("subtitle")
    preview_title_block.addWidget(preview_title)
    preview_title_block.addWidget(preview_subtitle)
    preview_header.addLayout(preview_title_block, 1)
    window.con_preview_status = QLabel("Prévia pendente")
    window.con_preview_status.setObjectName("consolidationPreviewStatus")
    preview_header.addWidget(window.con_preview_status, 0, Qt.AlignmentFlag.AlignTop)
    preview_layout.addLayout(preview_header)

    window.con_stat_labels = {}
    stats = QGridLayout()
    stats.setSpacing(8)
    for column, (key, title, suffix) in enumerate(
        [
            ("packages", "Pacotes", "arquivos"),
            ("pages", "Páginas", "total"),
            ("characters", "Caracteres", "estimado"),
            ("average", "Média", "págs/pacote"),
        ]
    ):
        metric = QFrame()
        metric.setObjectName("consolidationMetric")
        metric_layout = QVBoxLayout(metric)
        metric_layout.setContentsMargins(10, 8, 10, 8)
        metric_layout.setSpacing(2)
        title_label = QLabel(title)
        title_label.setObjectName("subtitle")
        value_label = QLabel("—")
        value_label.setObjectName("consolidationMetricValue")
        value_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        suffix_label = QLabel(suffix)
        suffix_label.setObjectName("subtitle")
        suffix_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        metric_layout.addWidget(title_label)
        metric_layout.addWidget(value_label)
        metric_layout.addWidget(suffix_label)
        window.con_stat_labels[key] = value_label
        stats.addWidget(metric, 0, column)
    preview_layout.addLayout(stats)

    window.con_distribution_title = QLabel("Distribuição por grupo")
    window.con_distribution_title.setStyleSheet("font-weight: 600; font-size: 9.5pt;")
    preview_layout.addWidget(window.con_distribution_title)

    window.con_depth_preview = QLabel()
    window.con_depth_preview.setObjectName("subtitle")
    window.con_depth_preview.setWordWrap(True)
    preview_layout.addWidget(window.con_depth_preview)

    window.package_table = QTableWidget(0, 5)
    window.package_table.setObjectName("consolidationTable")
    window.package_table.setMinimumWidth(0)
    window.package_table.setSizePolicy(
        QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Expanding
    )
    window.package_table.setHorizontalHeaderLabels(
        ["#", "Grupo", "Pacotes", "Páginas", "Caracteres"]
    )
    window.package_table.setAlternatingRowColors(True)
    window.package_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    window.package_table.verticalHeader().setVisible(False)
    window.package_table.horizontalHeader().setSectionResizeMode(
        0, QHeaderView.ResizeMode.ResizeToContents
    )
    window.package_table.horizontalHeader().setSectionResizeMode(
        1, QHeaderView.ResizeMode.Stretch
    )
    for column in (2, 3, 4):
        window.package_table.horizontalHeader().setSectionResizeMode(
            column, QHeaderView.ResizeMode.ResizeToContents
        )
    preview_layout.addWidget(window.package_table, 1)
    window.package_table.hide()

    window.con_preview_empty = QLabel(
        "Clique em “Atualizar prévia” para visualizar como os arquivos serão divididos."
    )
    window.con_preview_empty.setObjectName("consolidationEmpty")
    window.con_preview_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
    window.con_preview_empty.setWordWrap(True)
    preview_layout.addWidget(window.con_preview_empty, 1)

    splitter.addWidget(preview_card)
    splitter.setSizes([580, 660])
    layout.addWidget(splitter, 1)

    window.con_group.currentIndexChanged.connect(window._update_consolidation_summary)
    window.con_pages.valueChanged.connect(window._update_consolidation_summary)
    window.con_chars.valueChanged.connect(window._update_consolidation_summary)
    window.con_depth.valueChanged.connect(window._update_consolidation_summary)
    window.con_hierarchy.toggled.connect(window._update_consolidation_summary)
    window.con_prefix.textChanged.connect(window._update_consolidation_summary)
    return page
