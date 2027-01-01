from __future__ import annotations

from typing import Any

from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QProgressBar,
    QSizePolicy,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

from ..components import ResponsiveOutputControls, button, card, page_header


def build_review_page(window: Any) -> QWidget:
    page, layout = page_header(
        "Extração e pasta de saída",
        "Defina onde os arquivos serão salvos, confira o resumo do projeto e acompanhe a execução em tempo real.",
        "⚙",
    )

    columns = QHBoxLayout()
    columns.setSpacing(14)

    # Left Column: Output folder (prominent) + Compact editable summary
    left_col = QVBoxLayout()
    left_col.setSpacing(12)

    output_card, output_layout = card()
    output_card.setObjectName("reviewStepCard")
    output_card.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
    output_layout.setContentsMargins(16, 14, 16, 14)
    output_layout.setSpacing(10)

    output_title = QLabel("1. Pasta de destino")
    output_title.setStyleSheet("font-size: 11pt; font-weight: 700;")
    output_layout.addWidget(output_title)

    output_hint = QLabel(
        "Escolha a pasta onde ficarão os arquivos avulsos, o manifesto e os pacotes consolidados."
    )
    output_hint.setObjectName("subtitle")
    output_hint.setWordWrap(True)
    output_layout.addWidget(output_hint)

    window.output_dir = QLineEdit()
    window.output_dir.setAccessibleName("Pasta onde os arquivos serão salvos")
    window.output_dir.setPlaceholderText("Escolha uma pasta no computador")
    window.output_dir.textChanged.connect(window._update_output_preview)
    window.output_controls = ResponsiveOutputControls(
        window.output_dir,
        [
            button("Escolher pasta", window.choose_output, primary=True),
            button("Abrir pasta", window.open_output),
        ],
    )
    output_layout.addWidget(window.output_controls)

    window.output_path_status = QLabel()
    window.output_path_status.setObjectName("subtitle")
    window.output_path_status.setWordWrap(True)
    output_layout.addWidget(window.output_path_status)

    window.output_subfolder = QCheckBox("Criar uma subpasta com o nome do projeto")
    window.output_subfolder.setChecked(True)
    window.output_subfolder.toggled.connect(window._update_output_preview)
    output_layout.addWidget(window.output_subfolder)

    structure_title = QLabel("Estrutura de pastas que será criada")
    structure_title.setStyleSheet("font-weight: 600; font-size: 9pt;")
    output_layout.addWidget(structure_title)

    window.output_structure = QLabel()
    window.output_structure.setObjectName("outputStructure")
    window.output_structure.setWordWrap(True)
    output_layout.addWidget(window.output_structure)
    left_col.addWidget(output_card)

    # Compact editable summary card
    choices_card, choices_layout = card()
    choices_card.setObjectName("reviewStepCard")
    choices_layout.setContentsMargins(16, 14, 16, 14)
    choices_layout.setSpacing(8)

    choices_title = QLabel("2. Resumo das configurações")
    choices_title.setStyleSheet("font-size: 11pt; font-weight: 700;")
    choices_layout.addWidget(choices_title)

    window.review_values = {}
    window.review_summary = QLabel()
    window.review_summary.setVisible(False)

    def review_row(label: str, key: str, target: str) -> None:
        row = QFrame()
        row.setObjectName("reviewItem")
        row_layout = QHBoxLayout(row)
        row_layout.setContentsMargins(8, 6, 8, 6)
        row_layout.setSpacing(10)
        text = QVBoxLayout()
        text.setSpacing(1)
        title_label = QLabel(label)
        title_label.setStyleSheet("font-weight: 600; font-size: 9pt;")
        value = QLabel("Pendente")
        value.setObjectName("reviewItemValue")
        value.setWordWrap(True)
        text.addWidget(title_label)
        text.addWidget(value)
        row_layout.addLayout(text, 1)
        row_layout.addWidget(
            button("Editar", lambda _checked=False, page_key=target: window._show_page(page_key))
        )
        window.review_values[key] = value
        # Keep compatibility aliases used by MainWindow._refresh_review
        window.review_values[f"operation_{key}"] = value
        choices_layout.addWidget(row)

    review_row("Fonte", "source", "sources")
    review_row("Modo de acesso", "connection", "connection")
    review_row("Seleção", "selection", "selection")
    review_row("Formato Markdown", "format", "markdown")
    review_row("Consolidação", "consolidation", "consolidation")
    # Compatibility placeholder for operation_output updated by _refresh_review
    hidden_output_value = QLabel("—")
    hidden_output_value.setVisible(False)
    window.review_values["operation_output"] = hidden_output_value
    choices_layout.addWidget(hidden_output_value)
    choices_layout.addWidget(window.review_summary)
    choices_layout.addStretch()
    left_col.addWidget(choices_card, 1)

    columns.addLayout(left_col, 1)

    # Right Column: Execution controls + Live progress & log
    exec_card, exec_layout = card()
    exec_card.setObjectName("reviewStepCard")
    exec_layout.setContentsMargins(16, 14, 16, 14)
    exec_layout.setSpacing(10)

    exec_title = QLabel("3. Execução e acompanhamento")
    exec_title.setStyleSheet("font-size: 11pt; font-weight: 700;")
    exec_layout.addWidget(exec_title)

    operation_label = QLabel("O que deseja executar?")
    operation_label.setStyleSheet("font-weight: 600; font-size: 9pt;")
    exec_layout.addWidget(operation_label)

    window.execution_mode = QComboBox()
    window.execution_mode.setAccessibleName("Tipo de operação")
    window.execution_mode.addItem("Extrair e consolidar", "complete")
    window.execution_mode.addItem("Somente extrair páginas", "extract")
    window.execution_mode.addItem("Somente consolidar arquivos já extraídos", "consolidate")
    window.execution_mode.currentIndexChanged.connect(window._update_execution_mode_help)
    exec_layout.addWidget(window.execution_mode)

    window.execution_mode_help = QLabel()
    window.execution_mode_help.setObjectName("subtitle")
    window.execution_mode_help.setWordWrap(True)
    exec_layout.addWidget(window.execution_mode_help)

    action_row = QHBoxLayout()
    action_row.setSpacing(8)
    action_row.addWidget(
        button("Executar operação escolhida", window.execute_selected_operation, primary=True)
    )
    window.cancel_button = button("Cancelar", window.cancel_operation, danger=True)
    window.cancel_button.setEnabled(False)
    action_row.addWidget(window.cancel_button)
    action_row.addStretch()
    exec_layout.addLayout(action_row)

    window.progress = QProgressBar()
    window.progress.setRange(0, 100)
    exec_layout.addWidget(window.progress)

    window.progress_label = QLabel("Pronto para executar.")
    window.progress_label.setObjectName("subtitle")
    exec_layout.addWidget(window.progress_label)

    log_header = QHBoxLayout()
    log_title = QLabel("Log em tempo real")
    log_title.setStyleSheet("font-weight: 600; font-size: 9pt;")
    log_header.addWidget(log_title)
    log_header.addStretch()
    log_header.addWidget(button("Limpar", lambda: window.log_text.clear()))
    exec_layout.addLayout(log_header)

    window.log_text = QTextEdit()
    window.log_text.setObjectName("logTerminal")
    window.log_text.setReadOnly(True)
    window.log_text.setPlaceholderText(
        "Clique em 'Executar operação escolhida' para acompanhar cada página baixada e cada pacote consolidado aqui."
    )
    exec_layout.addWidget(window.log_text, 1)

    columns.addWidget(exec_card, 1)
    layout.addLayout(columns, 1)

    footer = QHBoxLayout()
    footer.addWidget(button("← Voltar para Consolidação", lambda: window._show_page("consolidation")))
    footer.addStretch()
    footer.addWidget(button("Ir para Central de Sincronização →", lambda: window._show_page("sync")))
    layout.addLayout(footer)

    window._update_output_preview()
    window._update_execution_mode_help()
    return page
