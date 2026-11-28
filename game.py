# TODO:
#  - менять цвет кнопки "Сохранить" на красный, если произошли изменения на форме

from funcs import *
from models import Ticket, TicketSets, Result, Winning
from storage import (load_all_tickets, load_all_results, load_all_winnings,
                     save_all_tickets, save_all_results, save_all_winnings,
                     TICKETS_FILE, RESULTS_FILE, WINNINGS_FILE)
from widgets import Label, EditBox, Button, ComboList, EditSpin, Window, CardWidget, TEXT_COLOR

import sys, random, re
from math import exp, comb
from datetime import datetime as dt
from time import time
from typing import List, Optional, Dict, Tuple
from collections import Counter, defaultdict
from copy import deepcopy
import matplotlib.pyplot as plt
from matplotlib.dates import DateFormatter, date2num
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas

from PyQt6.QtWidgets import (QApplication, QHBoxLayout, QVBoxLayout, QMessageBox, QFrame, QTableWidget,
                             QWidget, QRadioButton, QScrollArea, QHeaderView, QTableWidgetItem, QInputDialog,
                             QListWidget, QTabWidget, QProgressBar, QAbstractItemView, QGroupBox)
from PyQt6.QtGui import QColor, QIcon
from PyQt6.QtCore import Qt, QTimer

VERSION = '2.09 (2026.11)'

CARD1_SIZE = 35
CARD2_SIZE = 54
WINNING_VARIANTS = [
    (2, 0), (3, 0), (4, 0), (1, 1), (0, 1), (2, 1), (3, 1),
    (5, 0), (4, 1), (6, 0), (5, 1), (6, 1), (7, 0), (7, 1)
]

COLORS = [
    QColor("#9ac87d"),  # 1 — светло-зелёный
    QColor("#00b0f0"),  # 2 — голубой #dcfdfd
    QColor("yellow"),  # 3 — светло-жёлтый #fff9c4
    QColor("#a0a0a0"),  # 4 — светло-серый
    QColor("#ffaaaa"),  # 5 — светло-красный
]
RESULT_COLOR = QColor("#FFC000")


class WelcomeWindow(Window):
    def __init__(self):
        super().__init__('Морковск!', height=270)
        self._init_ui()

    def _init_ui(self):
        buttons = {
            'Билеты': self.open_tickets_window,
            'Результаты': self.open_results_window,
            'Схемы призов': self.open_winning_window,
            'Статистика': self.open_stat_window,
            'О программе': self.on_click_about,
            'Закрыть всё': self.close_all
        }
        main_v_layout = QVBoxLayout()
        for name, func in buttons.items():
            button = Button(name, fixed_height=50)
            button.clicked.connect(func)
            main_v_layout.addWidget(button)
        self.setLayout(main_v_layout)

    @staticmethod
    def open_tickets_window():
        Window.open_or_activate(TicketWindow)

    @staticmethod
    def open_results_window():
        Window.open_or_activate(ResultWindow)

    @staticmethod
    def open_winning_window():
        Window.open_or_activate(WinningWindow)

    @staticmethod
    def open_stat_window():
        Window.open_or_activate(StatisticWindow)

    def on_click_about(self):
        name = [1060, 1072, 1076, 1077, 1080, 1095, 1077, 1074, 32, 1040, 1083, 1077, 1082, 1089, 1072, 1085, 1076,
                1088]
        fio = ''.join([chr(c) for c in name])
        html_text = f"""
        <h2><p>Автор: {fio}</p></h2>
        <p>Реализация игры в <b>Морковск!</b> (Ozon)</p>
        <p><b>Telegram:</b> @AlexUstas0</p>
        <p><b>email:</b> alex.ustas@internet.ru</p>
        <p><b>Версия:</b> {VERSION}</p>
        """
        QMessageBox.information(self, 'О программе', html_text)

    def close_all(self):
        open_windows = list(Window._open_windows)
        for name in open_windows:
            if name != 'WelcomeWindow':
                widget = Window._open_windows[name]
                widget.close()
        self.close()


class TicketWindow(Window):
    def __init__(self):
        super().__init__('Билеты', width=800, height=600)
        self.tickets_data: Dict[str, TicketSets] = load_all_tickets()
        self.results_data: Dict[str, Result] = load_all_results()
        self.winning_data: Dict[str, Winning] = load_all_winnings()
        self.current_date: Optional[str] = None
        self.selected_ticket_index = 0
        self.current_set_index = 0
        self.first_time = True
        self.original_data = None
        self.excluded_nums = self.calc_top_nums()

        # Рабочее состояние: 0 = пусто, 1..5 = цвет (номер билета)
        self.first_card: List[int] = [0] * CARD1_SIZE
        self.second_card: List[int] = [0] * CARD2_SIZE

        self._init_ui()
        self._refresh_dates()

    def _init_ui(self):
        main_layout = QHBoxLayout()

        # === Левая панель ===
        left = QWidget()
        left_layout = QVBoxLayout()
        left.setLayout(left_layout)

        # 1. Дата
        date_row = QHBoxLayout()
        self.date_combo = ComboList(fixed_width=100, editable=True, date_mask=True)
        self.date_combo.currentTextChanged.connect(self._on_date_changed)

        btn_update_data = Button('', fixed_width=30, fixed_height=30)
        btn_update_data.setIcon(QIcon('images/refresh.png'))
        btn_update_data.clicked.connect(self.update_data)

        btn_delete_date = Button('', fixed_width=30, fixed_height=30)
        btn_delete_date.setIcon(QIcon('images/delete.png'))
        btn_delete_date.clicked.connect(self.on_remove_date)

        date_row.addWidget(Label("Дата:"))
        date_row.addWidget(self.date_combo)
        date_row.addWidget(btn_update_data)
        date_row.addWidget(btn_delete_date)
        left_layout.addLayout(date_row)

        # 2. Набор (Set)
        set_row = QHBoxLayout()
        set_row.addWidget(Label("Набор:"))
        self.combo_set = ComboList(fixed_width=100)
        self.combo_set.currentIndexChanged.connect(self._on_set_changed)

        btn_add_set = Button("", fixed_width=30, fixed_height=30)
        btn_add_set.setIcon(QIcon('images/add.png'))
        btn_add_set.clicked.connect(self.on_add_set)

        btn_delete_set = Button("", fixed_width=30, fixed_height=30)
        btn_delete_set.setIcon(QIcon('images/delete.png'))
        btn_delete_set.clicked.connect(self.on_remove_set)

        set_row.addWidget(self.combo_set)
        set_row.addWidget(btn_add_set)
        set_row.addWidget(btn_delete_set)
        left_layout.addLayout(set_row)

        # 3. Схема призов
        win_row = QHBoxLayout()
        win_row.addWidget(Label("Схема призов:"))
        self.win_combo = ComboList(fixed_width=105)
        self.win_combo.addItems(self.winning_data.keys())
        self.win_combo.currentTextChanged.connect(self._on_win_set_changed)
        win_row.addWidget(self.win_combo)
        left_layout.addLayout(win_row)

        left_layout.addSpacing(12)

        # 4. Радиокнопки выбора билета
        self.color_buttons: List[QRadioButton] = []
        for i, color in enumerate(COLORS):
            rb = QRadioButton(f'Билет {i + 1} (0/7 + 0)')
            rb.setAutoExclusive(True)
            rb.setStyleSheet(
                f'background-color: {color.name()}; padding: 6px; '
                f'color: {TEXT_COLOR}; border: 1px solid #888; font-size: 16px; font-weight: bold; '
            )
            rb.clicked.connect(lambda _, idx=i: self._set_color(idx))  # type: ignore
            self.color_buttons.append(rb)
            left_layout.addWidget(rb)
        self.color_buttons[0].setChecked(True)

        left_layout.addSpacing(12)

        # 5. Кнопки управления
        self.btn_generate = Button("Генерировать")
        self.btn_generate.clicked.connect(self.on_generate)

        self.btn_generate_all = Button("Генерировать все")
        self.btn_generate_all.clicked.connect(self.on_generate_all)

        self.btn_save_set = Button("Сохранить")
        self.btn_save_set.clicked.connect(self.on_save)

        self.btn_back = Button("Назад")
        self.btn_back.clicked.connect(self.open_main_window)

        left_layout.addWidget(self.btn_generate)
        left_layout.addWidget(self.btn_generate_all)
        left_layout.addWidget(self.btn_save_set)
        left_layout.addWidget(self.btn_back)

        # === Правая панель ===
        right = QWidget()
        right_layout = QVBoxLayout()
        right.setLayout(right_layout)

        # Карточка 1
        self.card1 = CardWidget(rows=4, cols=9, active=CARD1_SIZE)
        self.card1.cell_clicked.connect(self.on_card1_click)  # type: ignore
        right_layout.addWidget(self.card1)

        right_layout.addStretch()

        # Стоимость
        cost_row = QHBoxLayout()
        cost_row.addWidget(Label('Цена билета'))
        self.cost_spin = EditSpin(fixed_width=60)
        self.cost_spin.textChanged.connect(self._on_cost_changed)
        cost_row.addWidget(self.cost_spin)
        cost_row.addSpacing(20)
        self.total_cost_label = Label('Общая стоимость = 0')
        cost_row.addWidget(self.total_cost_label)
        cost_row.addStretch()
        right_layout.addLayout(cost_row)

        right_layout.addStretch()

        # Карточка 2
        self.card2 = CardWidget(rows=6, cols=9, active=CARD2_SIZE)
        self.card2.cell_clicked.connect(self.on_card2_click)  # type: ignore
        right_layout.addWidget(self.card2)

        main_layout.addWidget(left, stretch=1)
        main_layout.addWidget(right, stretch=4)
        self.setLayout(main_layout)

    # ── Логика переключения даты и набора ──

    def _refresh_dates(self):
        dates = sorted(self.tickets_data.keys(), reverse=True, key=lambda d: dt.strptime(d, DATE_FORMAT))
        self.date_combo.blockSignals(True)
        self.date_combo.clear()
        self.date_combo.addItems(dates)
        if dates and not self.first_time:
            self.date_combo.setCurrentIndex(0)
            self.current_date = dates[0]
        else:
            self.current_date = None
            self.date_combo.setCurrentText('')
            self.first_time = False
        self.date_combo.blockSignals(False)
        self._load_current_context()

    def _on_date_changed(self, text: str):
        new_date = text.strip() if text else None
        old_date = self.current_date
        self.current_set_index = 0
        self.current_date = new_date
        self.excluded_nums = self.calc_top_nums()
        self.check_changes(old_date)
        self._load_current_context()

    def on_remove_date(self):
        if not self.current_date or self.current_date not in self.tickets_data:
            return
        reply = QMessageBox.question(self, 'Удаление билетов',
                                     f'Вы действительно хотите удалить все билеты\nза {self.current_date}?',
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return
        del self.tickets_data[self.current_date]
        save_all_tickets(self.tickets_data)

        self.date_combo.blockSignals(True)
        self.date_combo.clear()
        self.date_combo.addItems(
            sorted(self.tickets_data.keys(), reverse=True, key=lambda d: dt.strptime(d, DATE_FORMAT)))
        self.date_combo.blockSignals(False)
        self.current_date = None
        self.date_combo.setCurrentText('')

    def _load_current_context(self):
        """Загружает данные для выбранной даты, набора, стоимости и выигрышей"""
        self.combo_set.blockSignals(True)
        self.cost_spin.blockSignals(True)
        self.combo_set.clear()

        if self.combo_set.count() == 0:
            self.combo_set.addItem(f"Набор 1")

        if not self.current_date or self.current_date not in self.tickets_data:
            # Пустая дата
            self._clear_cards()
            self._update_radio_buttons()
            self._update_cost()
            self.combo_set.blockSignals(False)
            self.cost_spin.blockSignals(False)
            return

        data = self.tickets_data[self.current_date]

        # Устанавливаем схему выигрыша
        win_set_name = data.win_set
        if win_set_name not in self.winning_data:
            self.winning_data[win_set_name] = Winning(name=win_set_name, sets={})
            self.win_combo.addItem(win_set_name)
        self.win_combo.setCurrentText(win_set_name)

        # Заполняем комбобокс наборами
        if data.sets:
            for i in range(1, len(data.sets)):
                self.combo_set.addItem(f"Набор {i + 1}")

        if len(data.sets) > 0:
            self.combo_set.setCurrentIndex(0)
            self._apply_set_data(0)
        else:
            self._clear_cards()

        self.combo_set.blockSignals(False)
        self.cost_spin.blockSignals(False)
        self._update_radio_buttons()
        self._update_cost()

        # Делаем снапшот
        if self.current_date and self.current_date in self.tickets_data:
            self.original_data = deepcopy(self.tickets_data[self.current_date])
        else:
            self.original_data = None

    def _on_set_changed(self, index: int):
        if self.current_date and self.current_date in self.tickets_data:
            self.current_set_index = index
            self._apply_set_data(index)
            self._update_radio_buttons()

    def _on_win_set_changed(self):
        if self.current_date and self.current_date in self.tickets_data:
            self.tickets_data[self.current_date].win_set = self.win_combo.currentText()

    def _on_cost_changed(self):
        if self.current_date and self.current_date in self.tickets_data:
            self.tickets_data[self.current_date].cost = self.cost_spin.value()
        self._update_total_cost_text()

    def _apply_set_data(self, set_idx: int):
        data = self.tickets_data[self.current_date]
        tickets = data.get_current_tickets(set_idx)

        # Очищаем локальные массивы
        self.first_card = [0] * CARD1_SIZE
        self.second_card = [0] * CARD2_SIZE

        # Заполняем из билетов этого набора
        for t in tickets:
            for idx in t.first_card_selected:
                if 0 <= idx < CARD1_SIZE:
                    self.first_card[idx] = t.ticket
            if t.second_card_selected is not None:
                self.second_card[t.second_card_selected] = t.ticket

        self._render_cards()

    # ── Действия с наборами ──

    def on_add_set(self):
        if not self.current_date:
            QMessageBox.warning(self, "Ошибка", "Сначала выберите или введите дату!")
            return

        if self.current_date not in self.tickets_data:
            self.tickets_data[self.current_date] = TicketSets(date=self.current_date,
                                                              win_set=self.win_combo.currentText(),
                                                              cost=self.cost_spin.value())

        # Проверка, что последний набор полностью заполнен
        sets = self.tickets_data[self.current_date].sets
        tickets = 0
        n_sets = 1
        if sets:
            data = sets[-1]
            n_sets = len(sets)
            tickets = sum([1 for t in data if t.is_valid()])
        if tickets < 5:
            if not sets:
                del self.tickets_data[self.current_date]
            tickets = choose_plural(tickets, ('билет', 'билета', 'билетов'))
            QMessageBox.warning(self, "Ошибка",
                                "Сначала заполните полностью все 5 билетов в последнем наборе!"
                                f"\nСейчас в наборе {n_sets} полностью заполнено всего {tickets}.")
            return

        self.tickets_data[self.current_date].add_empty_set()

        # Перезагружаем контекст, чтобы обновить комбо и выбрать новый набор
        self._load_current_context()
        last_idx = len(sets) - 1
        self.combo_set.setCurrentIndex(last_idx)
        self.current_set_index = last_idx
        self._update_total_cost_text()

    def on_remove_set(self):
        if not self.current_date or self.current_date not in self.tickets_data:
            return

        data = self.tickets_data[self.current_date]
        count = len(data.sets)

        if count == 0:
            return

        if count == 1:
            # Если один набор - просто очищаем его и оставляем пустым
            data.sets[0] = []
            self._clear_cards()
            self._update_radio_buttons()
            self._update_total_cost_text()
            self.original_data = deepcopy(data)
            return

        # Удаляем текущий набор
        data.remove_set(self.current_set_index)
        tmp = deepcopy(self.original_data)  # сохраняем состояние до удаления

        # Обновляем UI
        new_index = min(self.current_set_index, len(data.sets) - 1)
        self._load_current_context()  # Полная перезагрузка комбо
        self.combo_set.setCurrentIndex(new_index)
        self.current_set_index = new_index
        self._update_total_cost_text()
        self.original_data = tmp  # фиксируем отсутствие удаления в оригинале

    # ── Вспомогательные методы UI ──

    def calc_top_nums(self) -> Optional[List[List[int]]]:
        """Вычисление чисел, которые исключаются из подбора при генерации во второй карточке\n
        Первые 5 чисел подсвечиваются красным во второй карточке, с большой долей прогнозной вероятности они не выпадут
        в текущем тираже\n Следующие 15 чисел подсвечиваются оранжевым, могут выпасть с меньшей вероятностью,
        чем остальные невыбранные"""
        if len(self.results_data) == 0:
            return None
        dates = sorted(self.results_data.keys(), reverse=True, key=lambda d: dt.strptime(d, DATE_FORMAT))
        cur_date = self.current_date if is_valid_date(self.current_date) else dt.now().strftime(DATE_FORMAT)
        dates = list(filter(lambda d: dt.strptime(d, DATE_FORMAT) < dt.strptime(cur_date, DATE_FORMAT), dates))
        nums = [self.results_data[d].second_card_selected for d in dates
                if self.results_data[d].second_card_selected is not None][:30]
        if not nums:
            return None
        nums_dict = defaultdict(int)
        for i, num in enumerate(nums):
            weight = 1 if i < 3 else round(1 - (i - 2) * 0.05, 2) if i < 20 else 0.1
            nums_dict[num] += weight
        top_nums = list(dict(sorted(nums_dict.items(), reverse=True, key=lambda x: x[1])))
        top_nums = [top_nums[:5], top_nums[5:20]]
        return top_nums

    def _highlight_excluded_nums(self):
        """Подсвечивает числа второй карточки: топ-5 — красным, следующие 15 — оранжевым"""
        if not self.excluded_nums:
            return
        for idx in self.excluded_nums[0]:
            if 0 <= idx < CARD2_SIZE:
                change_style(self.card2.buttons[idx], 'color', 'red')
        for idx in self.excluded_nums[1]:
            if 0 <= idx < CARD2_SIZE:
                change_style(self.card2.buttons[idx], 'color', 'orange')

    def _highlight_already_selected_nums(self):
        """Подсвечивает числа второй карточки зеленым, если число уже выбрано в другом наборе"""
        if (not self.current_date or
                self.current_date not in self.tickets_data or
                len(self.tickets_data[self.current_date].sets) < 2):
            return
        for idx in range(len(self.tickets_data[self.current_date].sets)):
            if idx != self.current_set_index:
                for num in [t.second_card_selected for t in self.tickets_data[self.current_date].sets[idx]]:
                    if num is not None and 0 <= num < CARD2_SIZE:
                        change_style(self.card2.buttons[num], 'color', 'green')

    def _set_color(self, idx: int):
        self.selected_ticket_index = idx
        self._update_radio_buttons()

    def _clear_cards(self):
        self.first_card = [0] * CARD1_SIZE
        self.second_card = [0] * CARD2_SIZE
        self._render_cards()

    def _render_cards(self):
        for i in range(CARD1_SIZE):
            v = self.first_card[i]
            self.card1.set_cell_color(i, COLORS[v - 1] if v > 0 else None)
        for i in range(CARD2_SIZE):
            v = self.second_card[i]
            self.card2.set_cell_color(i, COLORS[v - 1] if v > 0 else None)
        self._highlight_excluded_nums()
        self._highlight_already_selected_nums()

    def _update_radio_buttons(self):
        """Обновляет текст на радиокнопках в формате: Билет N (X/7 + Y) и показывает цветом валидность"""
        for ticket_idx in range(5):
            ticket = ticket_idx + 1
            c1 = sum(1 for v in self.first_card if v == ticket)
            c2 = sum(1 for v in self.second_card if v == ticket)
            text = f"Билет {ticket_idx + 1} ({c1}/7 + {c2})"
            self.color_buttons[ticket_idx].setText(text)
            color = 'green' if c1 + c2 == 8 else 'red'
            change_style(self.color_buttons[ticket_idx], 'color', color)

    def _update_cost(self):
        """Обновляет данные по стоимости"""
        if self.current_date and self.current_date in self.tickets_data:
            self.cost_spin.setValue(self.tickets_data[self.current_date].cost)
        else:
            self.cost_spin.setValue(0)
        self._update_total_cost_text()

    def _update_total_cost_text(self):
        cost = self.calculate_total_cost()
        self.total_cost_label.setText(f'Общая стоимость = {cost}🥕')

    def calculate_total_cost(self) -> int:
        if not self.current_date or self.current_date not in self.tickets_data:
            return 0
        cost = self.cost_spin.value()
        tickets = 0
        for s in self.tickets_data[self.current_date].sets:
            tickets += sum([1 for t in s if t.is_valid()])
        return cost * tickets

    def update_data(self):
        self.results_data: Dict[str, Result] = load_all_results()
        self.winning_data: Dict[str, Winning] = load_all_winnings()
        self.excluded_nums = self.calc_top_nums()
        self._render_cards()

        self.win_combo.blockSignals(True)
        win_set = self.win_combo.currentText()
        self.win_combo.clear()
        self.win_combo.addItems(self.winning_data.keys())
        self.win_combo.setCurrentText(win_set)
        self.win_combo.blockSignals(False)

    # ── Клик по первой карточке ──

    def on_card1_click(self, idx: int):
        if not (0 <= idx < CARD1_SIZE):
            return
        ticket = self.selected_ticket_index + 1

        if self.first_card[idx] == ticket:
            self.first_card[idx] = 0
        else:
            count = sum(1 for v in self.first_card if v == ticket)
            if count >= 7:
                QMessageBox.information(self, "Внимание", "Все ячейки уже выбраны!")
                return
            self.first_card[idx] = ticket

        self._render_cards()
        self._update_radio_buttons()
        self._sync_to_data()
        self._update_total_cost_text()

    # ── Клик по второй карточке ──

    def on_card2_click(self, idx: int):
        if not (0 <= idx < CARD2_SIZE):
            return
        ticket = self.selected_ticket_index + 1

        if self.second_card[idx] == ticket:
            self.second_card[idx] = 0
        else:
            for i in range(CARD2_SIZE):
                if self.second_card[i] == ticket:
                    self.second_card[i] = 0
            self.second_card[idx] = ticket

        self._render_cards()
        self._update_radio_buttons()
        self._sync_to_data()
        self._update_total_cost_text()

    def _check_validity(self) -> bool:
        if not self.current_date:
            QMessageBox.warning(self, "Ошибка", "Укажите дату!")
            return False
        if not is_valid_date(self.current_date):
            QMessageBox.warning(self, "Ошибка", "Некорректная дата! Используйте dd.mm.yy")
            return False
        return True

    # ── Генерация ──

    def _generator(self, ticket: int):
        # Очистить только текущий цвет
        self.first_card = [0 if v == ticket else v for v in self.first_card]
        self.second_card = [0 if v == ticket else v for v in self.second_card]

        free1 = [i for i, v in enumerate(self.first_card) if v == 0]
        free2 = [i for i, v in enumerate(self.second_card) if v == 0]

        if len(free1) < 7:
            QMessageBox.warning(self, "Ошибка", "Недостаточно свободных ячеек в первой карточке!")
            self._render_cards()
            self._update_radio_buttons()
            return
        if len(free2) < 1:
            QMessageBox.warning(self, "Ошибка", "Недостаточно свободных ячеек во второй карточке!")
            self._render_cards()
            self._update_radio_buttons()
            return

        # --- Отбор свободных ячеек для первой карточки ---
        # Ищем комбинацию, в которой пересечение с любым из 3-х предыдущих результатов не более двух раз
        count = 0
        dates = sorted(self.results_data.keys(), reverse=True, key=lambda d: dt.strptime(d, DATE_FORMAT))
        cur_date = self.current_date if is_valid_date(self.current_date) else dt.now().strftime(DATE_FORMAT)
        dates = list(filter(lambda d: dt.strptime(d, DATE_FORMAT) < dt.strptime(cur_date, DATE_FORMAT), dates))
        nums = [set(self.results_data[d].first_card_selected) for d in dates
                if self.results_data[d].first_card_selected][:3]
        rnd = random.sample(free1, 7)
        if len(free1) > 7 and nums:
            while any(map(lambda n: len(n & set(rnd)) > 2, nums)) and count < 100:
                rnd = random.sample(free1, 7)
                count += 1
        for idx in rnd:
            self.first_card[idx] = ticket

        # --- Отбор свободных ячеек для второй карточки ---
        # Убираем числа, выбранные в других наборах
        for idx in range(len(self.tickets_data[self.current_date].sets)):
            if idx != self.current_set_index:
                second_card_selected = [t.second_card_selected for t in self.tickets_data[self.current_date].sets[idx]]
                if len(free2) > len(second_card_selected):
                    free2 = [f for f in free2 if f not in second_card_selected]

        # Убираем числа, ранее выпавшие в результатах
        if len(free2) > len(self.excluded_nums[0]):
            free2 = [f for f in free2 if f not in self.excluded_nums[0]]
            if len(free2) > len(self.excluded_nums[1]):
                free2 = [f for f in free2 if f not in self.excluded_nums[1]]

        self.second_card[random.choice(free2)] = ticket

        self._render_cards()
        self._update_radio_buttons()
        self._sync_to_data()
        self._update_total_cost_text()

    def on_generate(self):
        if not self._check_validity():
            return
        self._sync_to_data()
        self._generator(self.selected_ticket_index + 1)

    def on_generate_all(self):
        if not self._check_validity():
            return
        self._clear_cards()
        self._sync_to_data()
        for i in range(1, 6):
            self._generator(i)

    def _sync_to_data(self):
        """Записывает текущее состояние карточек в self.tickets_data"""
        if not self.current_date:
            return

        if self.current_date not in self.tickets_data:
            self.tickets_data[self.current_date] = TicketSets(date=self.current_date,
                                                              win_set=self.win_combo.currentText(),
                                                              cost=self.cost_spin.value())

        data = self.tickets_data[self.current_date]

        if not data.sets:
            data.add_empty_set()
            self.current_set_index = 0

        tickets: List[Ticket] = []
        for ticket in range(1, 6):
            first_idx = [i for i, v in enumerate(self.first_card) if v == ticket]
            second_idx = next((i for i, v in enumerate(self.second_card) if v == ticket), None)
            if first_idx or second_idx is not None:
                tickets.append(Ticket(ticket=ticket,
                                      first_card_selected=first_idx,
                                      second_card_selected=second_idx))

        data.sets[self.current_set_index] = tickets

    # ── Сохранение ──

    def on_save(self, date: str = None):
        if not self._check_validity():
            return

        save_date = date or self.current_date
        data = self.tickets_data[save_date]

        if not data.is_valid():
            errors = []
            if not is_valid_date(data.date):
                errors.append("Некорректная дата.")
            for i, s in enumerate(data.sets[:-1]):
                if not data.is_set_full(s):
                    errors.append(f"Набор {i + 1} заполнен не полностью (нужно 5 валидных билетов).")
            if not any(t.is_valid() for t in data.sets[-1]):
                errors.append("В последнем наборе не все билеты заполнены 7+1.")
            if not data.cost:
                errors.append('Укажите цену билетов.')
            if not data.win_set:
                errors.append('Укажите схему призов.')
            QMessageBox.warning(self, "Ошибка валидации билетов", '\n'.join(errors))
            return

        save_all_tickets(self.tickets_data)

        self.date_combo.blockSignals(True)
        self.date_combo.clear()
        self.date_combo.addItems(sorted(self.tickets_data.keys(), reverse=True,
                                        key=lambda d: dt.strptime(d, DATE_FORMAT)))
        self.date_combo.setCurrentText(self.current_date)
        self.date_combo.blockSignals(False)

        self.combo_set.setCurrentIndex(self.current_set_index)

        # Обновляем снапшот только если сохранили именно текущую дату
        if save_date == self.current_date and self.current_date in self.tickets_data:
            self.original_data = deepcopy(self.tickets_data[self.current_date])

        QMessageBox.information(self, 'Успешно', f'Билеты сохранены в {TICKETS_FILE}')

    def check_changes(self, old_date: str):
        """Проверка на несохраненные изменения"""
        if not old_date or old_date not in self.tickets_data:
            return

        if self.tickets_data[old_date] != self.original_data:
            reply = QMessageBox.question(self, 'Билеты: данные изменены',
                                         f'Есть изменения в данных!\nСохранить изменения перед продолжением?',
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply == QMessageBox.StandardButton.Yes:
                self.on_save(old_date)

    def closeEvent(self, event):
        self.check_changes(self.current_date)
        super().closeEvent(event)

    @staticmethod
    def open_main_window():
        Window.open_or_activate(WelcomeWindow)


class ResultWindow(Window):
    def __init__(self):
        super().__init__('Результаты', width=800, height=600)
        self.results_data: Dict[str, Result] = load_all_results()
        self.ticket_data: Dict[str, TicketSets] = load_all_tickets()
        self.winning_data: Dict[str, Winning] = load_all_winnings()
        self.current_date: Optional[str] = None

        # Состояние результата: выбранные ячейки
        self.result_first: set = set()
        self.result_second: Optional[int] = None

        self._init_ui()

    def _init_ui(self):
        main_layout = QHBoxLayout()

        # === Левая панель ===
        left = QWidget()
        left_layout = QVBoxLayout()
        left.setLayout(left_layout)

        # Дата
        date_row = QHBoxLayout()
        self.date_combo = ComboList(fixed_width=105, editable=True, date_mask=True)
        dates = sorted(self.results_data.keys(), reverse=True, key=lambda d: dt.strptime(d, DATE_FORMAT))
        self.date_combo.addItems(dates)
        self.date_combo.setCurrentText('')
        self.date_combo.currentTextChanged.connect(self._on_date_changed)

        btn_update_data = Button('', fixed_width=30, fixed_height=30)
        btn_update_data.setIcon(QIcon('images/refresh.png'))
        btn_update_data.clicked.connect(self.update_data)

        btn_delete_date = Button('', fixed_width=30, fixed_height=30)
        btn_delete_date.setIcon(QIcon('images/delete.png'))
        btn_delete_date.clicked.connect(self.on_remove_date)

        date_row.addWidget(Label("Дата:"))
        date_row.addWidget(self.date_combo)
        date_row.addWidget(btn_update_data)
        date_row.addWidget(btn_delete_date)
        left_layout.addLayout(date_row)

        # Схема призов
        win_row = QHBoxLayout()
        win_row.addWidget(Label("Схема призов:"))
        self.win_combo = ComboList(fixed_width=105)
        self.win_combo.addItems(self.winning_data.keys())
        self.win_combo.currentTextChanged.connect(self._on_win_set_changed)
        win_row.addWidget(self.win_combo)
        left_layout.addLayout(win_row)

        # Цена пересчета баллов за морковки
        cost_row = QHBoxLayout()
        cost_row.addWidget(Label('Цена за балл:'))
        self.cost_spin = EditSpin(fixed_width=60)
        cost_row.addWidget(self.cost_spin)
        left_layout.addLayout(cost_row)

        left_layout.addSpacing(12)

        # Зона с кнопками-совпадениями (прокручиваемая)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFixedWidth(250)
        scroll_content = QWidget()
        self.buttons_layout = QVBoxLayout(scroll_content)
        self.buttons_layout.addStretch()
        scroll.setWidget(scroll_content)
        left_layout.addWidget(scroll, stretch=1)

        # Кнопки
        self.btn_save = Button("Сохранить")
        self.btn_save.clicked.connect(self.on_save)
        left_layout.addWidget(self.btn_save)

        self.btn_back = Button("Назад")
        self.btn_back.clicked.connect(self.open_main_window)
        left_layout.addWidget(self.btn_back)

        # === Правая панель ===
        right = QWidget()
        right_layout = QVBoxLayout()
        right.setLayout(right_layout)

        self.card1 = CardWidget(rows=4, cols=9, active=CARD1_SIZE)
        self.card1.cell_clicked.connect(self.on_card1_click)  # type: ignore
        right_layout.addWidget(self.card1)

        right_layout.addStretch()

        self.selected_label = Label('')
        right_layout.addWidget(self.selected_label)

        self.result_label = Label('')
        right_layout.addWidget(self.result_label)

        right_layout.addStretch()

        self.card2 = CardWidget(rows=6, cols=9, active=CARD2_SIZE)
        self.card2.cell_clicked.connect(self.on_card2_click)  # type: ignore
        right_layout.addWidget(self.card2)

        main_layout.addWidget(left, stretch=1)
        main_layout.addWidget(right, stretch=4)
        self.setLayout(main_layout)

    # ── Обновление данных ──

    def update_data(self):
        self.ticket_data: Dict[str, TicketSets] = load_all_tickets()
        self.winning_data: Dict[str, Winning] = load_all_winnings()

        self.win_combo.blockSignals(True)
        self.win_combo.clear()
        self.win_combo.addItems(self.winning_data.keys())
        if self.current_date and self.current_date in self.ticket_data:
            self.win_combo.setCurrentText(self.ticket_data[self.current_date].win_set)
        self.win_combo.blockSignals(False)

        self._clear_outlines()
        self._rebuild_buttons()

    # ── Переключение даты ──

    def _on_date_changed(self, text: str):
        new_date = text.strip() if text else None
        old_date = self.current_date
        self.current_date = new_date
        self.check_changes(old_date)
        self._load_result()
        if new_date and new_date in self.results_data:
            self.win_combo.setCurrentText(self.results_data[new_date].win_set)
            self.cost_spin.setValue(self.results_data[new_date].cost_per_point)
        if new_date and new_date in self.ticket_data:
            self.win_combo.setCurrentText(self.ticket_data[new_date].win_set)
            self.win_combo.setEnabled(False)
        else:
            self.win_combo.setEnabled(True)
        self._update_labels()

    def on_remove_date(self):
        if not self.current_date or self.current_date not in self.results_data:
            return
        reply = QMessageBox.question(self, 'Удаление результата',
                                     f'Вы действительно хотите удалить результат\nза {self.current_date}?',
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return
        del self.results_data[self.current_date]
        save_all_results(self.results_data)

        self.date_combo.blockSignals(True)
        self.date_combo.clear()
        self.date_combo.addItems(
            sorted(self.results_data.keys(), reverse=True, key=lambda d: dt.strptime(d, DATE_FORMAT)))
        self.date_combo.blockSignals(False)
        self.current_date = None
        self.date_combo.setCurrentText('')
        self.cost_spin.setValue(0)

    def _on_win_set_changed(self):
        self._rebuild_buttons()

    def _load_result(self):
        self.result_first = set()
        self.result_second = None
        self._clear_cards()
        self._clear_outlines()
        self._clear_buttons()

        if not self.current_date or self.current_date not in self.results_data:
            return

        result = self.results_data[self.current_date]
        self.result_first = set(result.first_card_selected)
        self.result_second = result.second_card_selected
        self._render_cards()
        self._rebuild_buttons()

    # ── Рендеринг карточек ──

    def _clear_cards(self):
        for i in range(CARD1_SIZE):
            self.card1.set_cell_color(i, None)
        for i in range(CARD2_SIZE):
            self.card2.set_cell_color(i, None)

    def _render_cards(self):
        for idx in self.result_first:
            if 0 <= idx < CARD1_SIZE:
                self.card1.set_cell_color(idx, RESULT_COLOR)
        if self.result_second is not None and 0 <= self.result_second < CARD2_SIZE:
            self.card2.set_cell_color(self.result_second, RESULT_COLOR)

    # ── Очистка обводок и кнопок ──

    def _clear_outlines(self):
        self.card1.clear_all_borders()
        self.card2.clear_all_borders()

    def _clear_buttons(self):
        """Удаляет все кнопки-совпадения, оставляя stretch"""
        while self.buttons_layout.count() > 1:
            item = self.buttons_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.deleteLater()

    # ── Клик по карточкам результата ──

    def on_card1_click(self, idx: int):
        if not (0 <= idx < CARD1_SIZE):
            return

        self._clear_outlines()

        if idx in self.result_first:
            self.result_first.remove(idx)
            self.card1.set_cell_color(idx, None)
        else:
            if len(self.result_first) >= 7:
                QMessageBox.information(self, "Внимание", "Все ячейки уже выбраны!")
                return
            self.result_first.add(idx)
            self.card1.set_cell_color(idx, RESULT_COLOR)

        self._rebuild_buttons()

    def on_card2_click(self, idx: int):
        if not (0 <= idx < CARD2_SIZE):
            return

        self._clear_outlines()

        if self.result_second == idx:
            self.result_second = None
            self.card2.set_cell_color(idx, None)
        else:
            if self.result_second is not None:
                self.card2.set_cell_color(self.result_second, None)
            self.result_second = idx
            self.card2.set_cell_color(idx, RESULT_COLOR)

        self._rebuild_buttons()

    # ── Построение кнопок-совпадений ──

    def _rebuild_buttons(self):
        self._clear_buttons()
        self._update_labels()

        if not self.current_date or self.current_date not in self.ticket_data:
            return

        ts = self.ticket_data[self.current_date]
        win_scheme = self.winning_data[self.win_combo.currentText()]

        # Индексы ключей в схеме выигрышей: чем больше индекс — тем ценнее
        win_keys = list(win_scheme.sets.keys())
        win_index = {key: i for i, key in enumerate(win_keys)}

        # 1. Собираем выигрышные билеты с индексом выигрыша
        winners = []  # (win_idx, set_idx, ticket, x, y, win_result)
        result = Result('', '', 0, list(self.result_first), self.result_second)
        for set_idx, ticket_set in enumerate(ts.sets):
            for ticket in ticket_set:
                x, y = result.winning_combination(ticket)
                if x >= 2 or y >= 1:
                    win_result = win_scheme.sets[(x, y)]
                    idx = win_index[(x, y)]
                    winners.append((idx, set_idx, ticket, x, y, win_result))

        # 2. Сортируем: по убыванию индекса (ценнее — выше), при равенстве — исходный порядок
        winners.sort(key=lambda w: w[0], reverse=True)

        # 3. Создаём кнопки
        for _, set_idx, ticket, x, y, win_result in winners:
            color = COLORS[ticket.ticket - 1]
            text = (f"Набор {set_idx + 1}/билет {ticket.ticket}: "
                    f"{x}+{y}={win_result[0]:,d}{win_result[1]}")
            btn = Button(text)
            btn.setStyleSheet(
                f"font-size: 14px; font-weight: bold; color: {TEXT_COLOR}; "
                f"border: 1px solid #888; border-radius: 4px; "
                f"background-color: {color.name()}; padding: 6px;"
            )
            btn.clicked.connect(lambda _, t=ticket: self._show_ticket_outline(t))
            self.buttons_layout.insertWidget(self.buttons_layout.count() - 1, btn)

    def _show_ticket_outline(self, ticket: Ticket):
        self._clear_outlines()
        color = COLORS[ticket.ticket - 1].name()
        for idx in ticket.first_card_selected:
            if 0 <= idx < CARD1_SIZE:
                self.card1.set_cell_border(idx, color)
        if ticket.second_card_selected is not None and 0 <= ticket.second_card_selected < CARD2_SIZE:
            self.card2.set_cell_border(ticket.second_card_selected, color)

    # ── Текст выбора и результатов ──

    def _update_labels(self):
        if not self.current_date:
            self.selected_label.setText('')
            self.result_label.setText('')
            return

        self.selected_label.setText(f'Выбрано: {len(self.result_first)}/7 + {int(self.result_second is not None)}')
        color = 'red' if len(self.result_first) < 7 or self.result_second is None else 'green'
        change_style(self.selected_label, 'color', color)

        if self.current_date not in self.ticket_data:
            self.result_label.setText('')
            return

        win_data = self.winning_data[self.win_combo.currentText()]
        ticket_data = self.ticket_data[self.current_date]
        res_data = Result(date=self.current_date,
                          win_set=self.win_combo.currentText(),
                          cost_per_point=self.cost_spin.value(),
                          first_card_selected=sorted(self.result_first),
                          second_card_selected=self.result_second)
        won_m, won_b, _, spent = res_data.calculate_winnings_for_tickets(win_data, ticket_data)

        won_text = f'{won_m:,d}🥕, ' if won_m else ''
        won_text += f'{won_b:,d}💵' if won_b else ''
        if won_m or won_b:
            self.result_label.setText(f'Потрачено: {spent:,d}🥕, выиграно {won_text.strip(", ")}')
        else:
            self.result_label.setText(f'Потрачено: {spent:,d}🥕')

    # ── Сохранение ──

    def on_save(self, date: str = None):
        """Проверка данных на валидность и сохранение результата"""
        error_text = []
        cost_per_point = self.cost_spin.value()
        if not self.current_date:
            error_text = ["Укажите дату!"]
        if self.current_date and not is_valid_date(self.current_date):
            error_text.append("Некорректная дата! Используйте dd.mm.yy")
        if cost_per_point == 0:
            error_text.append("Укажите цену за балл!")
        if not self.win_combo.currentText():
            error_text.append('Укажите схему призов!')
        if len(self.result_first) < 7:
            error_text.append('В первой карточке должно быть выделено 7 ячеек!')
        if self.result_second is None:
            error_text.append('Укажите ячейку во второй карточке!')
        if error_text:
            QMessageBox.warning(self, "Ошибка валидации результата", '\n'.join(error_text))
            return

        save_date = date or self.current_date
        result = Result(
            date=save_date,
            win_set=self.win_combo.currentText(),
            cost_per_point=cost_per_point,
            first_card_selected=sorted(self.result_first),
            second_card_selected=self.result_second
        )
        self.results_data[save_date] = result
        save_all_results(self.results_data)

        self.date_combo.blockSignals(True)
        self.date_combo.clear()
        self.date_combo.addItems(
            sorted(self.results_data.keys(), reverse=True, key=lambda d: dt.strptime(d, DATE_FORMAT)))
        self.date_combo.setCurrentText(self.current_date)
        self.date_combo.blockSignals(False)

        QMessageBox.information(self, "Успешно", f"Результат сохранён в {RESULTS_FILE}")

    def check_changes(self, old_date: str):
        """Проверка на несохраненные изменения"""
        reply = None
        win_set = self.win_combo.currentText()
        first_result = sorted(list(self.result_first))
        second_result = self.result_second
        result = Result(old_date, win_set, self.cost_spin.value(), first_result, second_result)
        if old_date and old_date in self.results_data:
            if self.results_data[old_date] != result:
                reply = QMessageBox.question(self, 'Результат: данные изменены',
                                             f'Есть изменения в данных!\nСохранить изменения перед продолжением?',
                                             QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        elif result.is_valid():
            reply = QMessageBox.question(self, 'Новый результат не сохранен',
                                         f'Новый результат может быть потерян!\nСохранить результат перед продолжением?',
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self.on_save(old_date)

    def closeEvent(self, event):
        self.check_changes(self.current_date)
        super().closeEvent(event)

    @staticmethod
    def open_main_window(self):
        Window.open_or_activate(WelcomeWindow)


class WinningWindow(Window):
    def __init__(self):
        super().__init__('Схемы призов', width=750, height=550)
        self.winning_data: Dict[str, Winning] = load_all_winnings()
        self.tickets_data: Dict[str, TicketSets] = load_all_tickets()
        self.results_data: Dict[str, Result] = load_all_results()
        self.original_data = None
        self.trigger_to_save = False  # при любом изменении становится True

        self._init_ui()

    def _init_ui(self):
        main_layout = QVBoxLayout()

        # === Верхняя часть: две панели рядом ===
        panels_layout = QHBoxLayout()

        # --- Левая панель: список схем ---
        left_panel = QWidget()
        left_layout = QVBoxLayout()
        left_panel.setLayout(left_layout)

        # --- Схема призов - кнопки ---
        left_btn_layout = QHBoxLayout()
        left_btn_layout.addWidget(Label("Схемы призов"))

        btn_add_winning = Button('', fixed_width=30, fixed_height=30)
        btn_add_winning.setIcon(QIcon('images/add.png'))
        btn_add_winning.clicked.connect(self.on_add_winning)

        btn_copy_winning = Button('', fixed_width=30, fixed_height=30)
        btn_copy_winning.setIcon(QIcon('images/copy.png'))
        btn_copy_winning.clicked.connect(self.on_copy_winning)

        btn_rename_winning = Button('', fixed_width=30, fixed_height=30)
        btn_rename_winning.setIcon(QIcon('images/rename.png'))
        btn_rename_winning.clicked.connect(self.on_rename_winning)

        btn_del_winning = Button('', fixed_width=30, fixed_height=30)
        btn_del_winning.setIcon(QIcon('images/delete.png'))
        btn_del_winning.clicked.connect(self.on_remove_winning)

        left_btn_layout.addWidget(btn_add_winning)
        left_btn_layout.addWidget(btn_copy_winning)
        left_btn_layout.addWidget(btn_rename_winning)
        left_btn_layout.addWidget(btn_del_winning)
        left_layout.addLayout(left_btn_layout)

        self.list_winnings = QListWidget()
        self.list_winnings.setStyleSheet(f'color: {TEXT_COLOR}; font-size: 16px')
        self.list_winnings.currentRowChanged.connect(self._on_selection_changed)  # type: ignore
        left_layout.addWidget(self.list_winnings)

        panels_layout.addWidget(left_panel, stretch=1)

        # --- Правая панель: редактирование ---
        right_panel = QWidget()
        right_layout = QVBoxLayout()
        right_panel.setLayout(right_layout)

        # Кнопки сверху
        btn_row = QHBoxLayout()

        btn_check_unics = Button("Проверить", fixed_width=120)
        btn_check_unics.clicked.connect(self.on_check_unics)
        btn_row.addWidget(btn_check_unics)

        self.btn_save_set = Button("Сохранить", fixed_width=120)
        self.btn_save_set.clicked.connect(self.on_save_winning)
        btn_row.addWidget(self.btn_save_set)

        btn_back = Button("Назад", fixed_width=120)
        btn_back.clicked.connect(self.open_main_window)
        btn_row.addWidget(btn_back)

        right_layout.addLayout(btn_row)

        # Таблица вариантов
        self.table_sets = QTableWidget()
        self.table_sets.setStyleSheet(f'color: {TEXT_COLOR}; font-size: 16px')
        self.table_sets.setColumnCount(3)
        self.table_sets.setHorizontalHeaderLabels(["Вариант", "Номинал", "Тип"])
        self.table_sets.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Fixed)
        self.table_sets.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        self.table_sets.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeMode.Fixed)
        self.table_sets.setColumnWidth(0, 200)
        self.table_sets.setColumnWidth(2, 80)
        self.table_sets.itemChanged.connect(self._on_nominal_changed)  # type: ignore
        self.table_sets.itemClicked.connect(self._on_type_cell_clicked)  # type: ignore
        right_layout.addWidget(self.table_sets)

        panels_layout.addWidget(right_panel, stretch=2)
        main_layout.addLayout(panels_layout, stretch=1)

        self.setLayout(main_layout)
        self._refresh_list()

    # --- Логика ---

    @staticmethod
    def _generate_variant_text(x: int, y: int) -> str:
        return '🟡' * x + '🟣' * y

    def _refresh_list(self):
        self.list_winnings.blockSignals(True)
        self.list_winnings.clear()
        self.list_winnings.addItems(self.winning_data.keys())
        self.list_winnings.blockSignals(False)

    def _on_selection_changed(self, row: int):
        if row < 0 or row >= len(self.winning_data):
            self._clear_edit_form()
            return
        name = self.list_winnings.item(row).text()
        obj = self.winning_data[name]
        self._populate_sets_table(obj)

    def _clear_edit_form(self):
        self.table_sets.setRowCount(0)

    def _populate_sets_table(self, obj: 'Winning'):
        self.table_sets.blockSignals(True)
        self.table_sets.setRowCount(0)

        for (x, y), value in obj.sets.items():
            row = self.table_sets.rowCount()
            self.table_sets.insertRow(row)

            # Колонка 0: Вариант (нередактируемый)
            variant_text = self._generate_variant_text(x, y)
            variant_item = QTableWidgetItem(variant_text)
            variant_item.setFlags(variant_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            variant_item.setData(Qt.ItemDataRole.UserRole, (x, y))
            self.table_sets.setItem(row, 0, variant_item)

            # Колонка 1: Номинал — value[0] (число), 0 = пусто
            nominal = value[0] if isinstance(value, list) and len(value) >= 1 else 0
            nominal_str = str(nominal) if nominal else ""
            self.table_sets.setItem(row, 1, QTableWidgetItem(nominal_str))

            # Колонка 2: Тип — value[1] ('м.' / 'б.')
            prize_type = value[1] if isinstance(value, list) and len(value) >= 2 else 'м.'
            type_item = QTableWidgetItem()
            type_item.setFlags(type_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            if prize_type == 'б.':
                type_item.setText('💵')
                type_item.setData(Qt.ItemDataRole.UserRole, 'б.')
            else:
                type_item.setText('🥕')
                type_item.setData(Qt.ItemDataRole.UserRole, 'м.')
            self.table_sets.setItem(row, 2, type_item)

        self.table_sets.blockSignals(False)

    def _on_nominal_changed(self, item: QTableWidgetItem):
        if item.column() != 1:
            return

        row = self.list_winnings.currentRow()
        if row < 0:
            return
        scheme_name = self.list_winnings.item(row).text()

        row_idx = item.row()
        variant_item = self.table_sets.item(row_idx, 0)
        if not variant_item:
            return
        coords = variant_item.data(Qt.ItemDataRole.UserRole)
        if not coords:
            return
        x, y = coords

        text = item.text().strip()
        scheme = self.winning_data.get(scheme_name)
        try:
            nominal = int(text) if text else 0
        except ValueError:
            # Восстанавливаем прежнее значение, если ввели не число
            if scheme and (x, y) in scheme.sets:
                old_val = scheme.sets[(x, y)][0]
                self.table_sets.blockSignals(True)
                item.setText(str(old_val) if old_val else "")
                self.table_sets.blockSignals(False)
            return

        if scheme and (x, y) in scheme.sets:
            scheme.sets[(x, y)][0] = nominal
        self.trigger_to_save = True

    def _on_type_cell_clicked(self, item: QTableWidgetItem):
        if item.column() != 2:
            return

        row = self.list_winnings.currentRow()
        if row < 0:
            return
        scheme_name = self.list_winnings.item(row).text()

        row_idx = item.row()
        variant_item = self.table_sets.item(row_idx, 0)
        if not variant_item:
            return
        coords = variant_item.data(Qt.ItemDataRole.UserRole)
        if not coords:
            return
        x, y = coords

        current = item.data(Qt.ItemDataRole.UserRole)
        if current == 'м.':
            new_type = 'б.'
            item.setText('💵')
        else:
            new_type = 'м.'
            item.setText('🥕')
        item.setData(Qt.ItemDataRole.UserRole, new_type)

        # Сохраняем напрямую в winning_data
        scheme = self.winning_data.get(scheme_name)
        if scheme and (x, y) in scheme.sets:
            scheme.sets[(x, y)][1] = new_type
        self.trigger_to_save = True

    def on_add_winning(self):
        base_name = dt.now().strftime('%d-%m-%y')
        name = base_name
        i = 2
        while name in self.winning_data:
            name = f"{base_name}_{i:02d}"
            i += 1
        name, ok = QInputDialog.getText(self, "Новая схема", "Введите название схемы:", text=name)
        name = name.strip()
        if not ok or not name:
            return
        if name in self.winning_data:
            QMessageBox.warning(self, "Ошибка", "Схема с таким именем уже существует.")
            return
        # Создаём схему с 14 готовыми вариантами: номинал пустой, тип — б.
        sets = {key: [0, 'б.'] for key in WINNING_VARIANTS}
        self.winning_data[name] = Winning(name=name, sets=sets)
        self._refresh_list()
        row = list(self.winning_data.keys()).index(name)
        self.list_winnings.setCurrentRow(row)
        self.trigger_to_save = True

    def on_copy_winning(self):
        row = self.list_winnings.currentRow()
        if row < 0:
            QMessageBox.warning(self, "Копирование", "Сначала выберите схему для копирования.")
            return
        original_name = self.list_winnings.item(row).text()
        base_name = original_name
        # Подбираем уникальное имя: "Схема 40-2_copy", "Схема 40-2_copy2", ...
        copy_name = f"{base_name}_(01)"
        i = 2
        while copy_name in self.winning_data:
            copy_name = f"{base_name}_({i:02d})"
            i += 1

        name, ok = QInputDialog.getText(self, "Копирование схемы", "Введите название новой схемы:", text=copy_name)
        if not ok or not name.strip():
            return
        name = name.strip()
        if name in self.winning_data:
            QMessageBox.warning(self, "Ошибка", "Схема с таким именем уже существует.")
            return

        # Глубокая копия данных
        original = self.winning_data[original_name]
        copied_sets = {k: list(v) for k, v in original.sets.items()}
        self.winning_data[name] = Winning(name=name, sets=copied_sets)
        self._refresh_list()
        new_row = list(self.winning_data.keys()).index(name)
        self.list_winnings.setCurrentRow(new_row)
        self.trigger_to_save = True

    def on_rename_winning(self):
        row = self.list_winnings.currentRow()
        if row < 0:
            return
        name = self.list_winnings.item(row).text()

        # Проверка наличия схемы в результатах
        if any(map(lambda date: self.results_data[date].win_set == name, self.results_data)):
            reply = QMessageBox.question(self, "Наличие схемы в результатах",
                                         f"Вы действительно хотите переименовать схему «{name}»?\n"
                                         "Данная схема есть в результатах!",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply != QMessageBox.StandardButton.Yes:
                return

        new_name, ok = QInputDialog.getText(self, "Переименование схемы",
                                            "Введите название для переименования:",
                                            text=name)
        new_name = new_name.strip()
        if not ok or not new_name:
            return
        if new_name in self.winning_data:
            QMessageBox.warning(self, "Ошибка", "Схема с таким именем уже существует.")
            return

        # Переименование схем в билетах
        for ticket in self.tickets_data:
            if self.tickets_data[ticket].win_set == name:
                self.tickets_data[ticket].win_set = new_name
        save_all_tickets(self.tickets_data)

        # Переименование схем в результатах
        for result in self.results_data:
            if self.results_data[result].win_set == name:
                self.results_data[result].win_set = new_name
        save_all_results(self.results_data)

        original = self.winning_data[name]
        copied_sets = {k: list(v) for k, v in original.sets.items()}
        self.winning_data[new_name] = Winning(name=new_name, sets=copied_sets)
        del self.winning_data[name]
        self._refresh_list()
        new_row = list(self.winning_data.keys()).index(new_name)
        self.list_winnings.setCurrentRow(new_row)

        self.trigger_to_save = True

    def on_remove_winning(self):
        row = self.list_winnings.currentRow()
        if row < 0:
            return
        name = self.list_winnings.item(row).text()

        # Проверка наличия схемы в результатах
        if any(map(lambda date: self.results_data[date].win_set == name, self.results_data)):
            QMessageBox.warning(self, "Невозможно удалить", "Сначала нужно удалить данные в результатах!")
            return

        # Проверка наличия схемы в билетах
        if any(map(lambda date: self.tickets_data[date].win_set == name, self.tickets_data)):
            QMessageBox.warning(self, "Невозможно удалить", "Сначала нужно удалить данные в билетах!")
            return

        reply = QMessageBox.question(self, "Удаление схемы",
                                     f"Вы действительно хотите удалить схему «{name}»?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return
        del self.winning_data[name]
        self._refresh_list()
        self._clear_edit_form()
        self.trigger_to_save = True

    def on_check_unics(self):
        schemes = list(self.winning_data.keys())
        doubles = []
        for i in range(len(schemes) - 1):
            for j in range(i + 1, len(schemes)):
                if self.winning_data[schemes[i]].sets == self.winning_data[schemes[j]].sets:
                    doubles.append(f'{schemes[i]} и {schemes[j]}')
        if doubles:
            QMessageBox.warning(self, "Проверка на дубликаты",
                                f"Обнаружены дубликаты схем:\n" + '\n'.join(doubles))
        else:
            QMessageBox.information(self, 'Проверка на дубликаты', 'Дубликаты схем не обнаружены!')

    def on_save_winning(self) -> bool:
        # Проверка незаполненных номиналов
        for scheme in self.winning_data:
            if any(map(lambda s: s[0] == 0, self.winning_data[scheme].sets.values())):
                QMessageBox.warning(self, "Незаполненные данные",
                                    f"В схеме {scheme} есть варианты с нулевым номиналом!\n"
                                    "Все данные должны быть заполнены!")
                return False

        save_all_winnings(self.winning_data)
        QMessageBox.information(self, "Успешно", f"Схемы призов сохранёны в {WINNINGS_FILE}")
        self.trigger_to_save = False
        return True

    def closeEvent(self, event):
        if not self.trigger_to_save:
            super().closeEvent(event)
            return
        reply = QMessageBox.question(self, 'Схемы призов: данные изменены',
                                     f'Есть изменения в данных!\nСохранить изменения перед выходом?',
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No |
                                     QMessageBox.StandardButton.Cancel)
        if reply == QMessageBox.StandardButton.Yes:
            if self.on_save_winning():
                super().closeEvent(event)
            else:
                event.ignore()
        elif reply == QMessageBox.StandardButton.No:
            self.trigger_to_save = True
            super().closeEvent(event)
        else:
            event.ignore()

    @staticmethod
    def open_main_window(self):
        Window.open_or_activate(WelcomeWindow)


class StatisticsData:
    """
    Подготовка данных статистики по периоду.
    Инкапсулирует фильтрацию по датам и расчёт метрик.
    """

    def __init__(
            self,
            results_data: Dict[str, Result],
            ticket_data: Dict[str, TicketSets],
            winning_data: Dict[str, Winning],
    ):
        self.results_data = results_data
        self.ticket_data = ticket_data
        self.winning_data = winning_data

    @staticmethod
    def parse_date(date_str: str) -> Optional[dt.date]:
        if is_valid_date(date_str):
            return dt.strptime(date_str, DATE_FORMAT).date()
        return None

    def sorted_dates(self, data: Dict[str, object]) -> List[str]:
        return sorted(data.keys(), key=lambda d: self.parse_date(d))

    def prepare(
            self,
            start_date: Optional[dt.date],
            end_date: Optional[dt.date],
    ) -> Tuple[List[dt.date], List[int], List[int], List[int], List[int]]:
        """
        Возвращает:
          - dates_sorted (date)
          - wins_m (морковки)
          - wins_b (баллы)
          - wins_b_in_m (баллы в пересчете на морковки)
          - spent (затраты)
        """
        if start_date is None or end_date is None:
            return [], [], [], [], []

        all_dates = self.sorted_dates(self.results_data)

        filtered: List[str] = []
        for d_str in all_dates:
            d_date = self.parse_date(d_str)
            if d_date is not None and start_date <= d_date <= end_date:
                filtered.append(d_str)

        dates_sorted: List[dt.date] = []
        wins_m: List[int] = []
        wins_b: List[int] = []
        wins_b_in_m: List[int] = []
        spent_list: List[int] = []

        for date_str in filtered:
            d_date = self.parse_date(date_str)

            result = self.results_data.get(date_str)
            ticket = self.ticket_data.get(date_str)
            win_scheme = self.winning_data.get(ticket.win_set) if ticket else None
            if not result or not ticket or not win_scheme:
                continue

            m_val, b_val, bm_val, spent = result.calculate_winnings_for_tickets(win_scheme, ticket)

            dates_sorted.append(d_date)
            wins_m.append(m_val)
            wins_b.append(b_val)
            wins_b_in_m.append(bm_val)
            spent_list.append(spent)

        return dates_sorted, wins_m, wins_b, wins_b_in_m, spent_list

    def prepare_numbers_frequency(
            self,
            start_date: Optional[dt.date],
            end_date: Optional[dt.date],
    ) -> Tuple[List[int], List[int]]:
        """
        Возвращает два списка:
          - freq_card1: частота для чисел 0..34
          - freq_card2: частота для чисел 0..53
        По всем выигрышам в периоде [start_date, end_date].
        """
        if start_date is None or end_date is None:
            return [0] * CARD1_SIZE, [0] * CARD2_SIZE

        freq_card1 = Counter()
        freq_card2 = Counter()

        all_dates = self.sorted_dates(self.results_data)

        for d_str in all_dates:
            d_date = self.parse_date(d_str)
            if d_date is None:
                continue

            if start_date <= d_date <= end_date:
                result = self.results_data.get(d_str)
                if result:
                    for n in result.first_card_selected:
                        freq_card1[n] += 1
                    freq_card2[result.second_card_selected] += 1

        list_first_card = [freq_card1.get(n, 0) for n in range(CARD1_SIZE)]
        list_second_card = [freq_card2.get(n, 0) for n in range(CARD2_SIZE)]
        return list_first_card, list_second_card

    def prepare_probabilities(
            self,
            start_date: Optional[dt.date],
            end_date: Optional[dt.date],
            decay_lambda: float = 0.03
    ) -> Tuple[List[float], List[float]]:
        """
        Возвращает прогнозные вероятности в процентах для чисел:
          - prob_card1: вероятности для чисел 0..34
          - prob_card2: вероятности для чисел 0..53
        Логика: чем ближе розыгрыш к end_date, тем меньший вес он имеет.

        Параметры:
          decay_lambda — скорость затухания.
        Рекомендуемые значения: 0.03–0.15.
        """
        if start_date is None or end_date is None:
            return [0.0] * CARD1_SIZE, [0.0] * CARD2_SIZE

        count_card1 = Counter()
        count_card2 = Counter()
        total_weight = 0.0

        all_dates = self.sorted_dates(self.results_data)
        end_ordinal = end_date.toordinal()

        for d_str in all_dates:
            d_date = self.parse_date(d_str)
            if d_date is None:
                continue

            if start_date <= d_date <= end_date:
                result = self.results_data.get(d_str)
                if result:
                    days_ago = end_ordinal - d_date.toordinal()
                    weight = exp(-decay_lambda * days_ago)
                    total_weight += weight

                    for n1 in result.first_card_selected:
                        if 0 <= n1 <= CARD1_SIZE - 1:
                            count_card1[n1] += weight

                    n2 = result.second_card_selected
                    if 0 <= n2 <= CARD2_SIZE - 1:
                        count_card2[n2] += weight

        if total_weight == 0:
            return [0.0] * CARD1_SIZE, [0.0] * CARD2_SIZE

        list_first_card = [(1 - count_card1.get(n, 0) / total_weight) * 100 for n in range(CARD1_SIZE)]
        list_second_card = [(1 - count_card2.get(n, 0) / total_weight) * 100 for n in range(CARD2_SIZE)]
        return list_first_card, list_second_card

    @staticmethod
    def calculate_probabilities() -> List[Tuple[int, int, float, float]]:
        """
        Возвращает список кортежей: (x, y, probability, odds)\n
        x: совпадения на 1-й карточке (0..7)\n
        y: 1 — совпадение на 2-й, 0 — несовпадение\n
        probability: P(x,y)\n
        odds: 1 / P(x,y) — «1 выигрыш на N билетов»
        """
        N1, K1 = CARD1_SIZE, 7
        N2, K2 = CARD2_SIZE, 1

        results = []
        for x, y in WINNING_VARIANTS:
            p1 = comb(K1, x) * comb(N1 - K1, K1 - x) / comb(N1, K1)
            if y == 1:
                p2 = K2 / N2
            else:
                p2 = (N2 - K2) / N2
            p = p1 * p2
            odds = 1.0 / p if p > 0 else float('inf')
            results.append((x, y, p, odds))

        return results


class StatisticWindow(Window):
    FRAME_STYLE = "QFrame {border: 2px solid black; background-color: white;}"

    def __init__(self):
        super().__init__("Статистика", width=900, height=650)

        self.results_data: Dict[str, Result] = load_all_results()
        self.ticket_data: Dict[str, TicketSets] = load_all_tickets()
        self.winning_data: Dict[str, Winning] = load_all_winnings()
        self.runs_history: List[Dict] = []  # данные по прогонам для отрисовки графиков

        self._stats = StatisticsData(self.results_data, self.ticket_data, self.winning_data)

        # вероятности выигрышей по схемам призов
        self.winning_probabilities: List[Tuple[int, int, float, float]] = StatisticsData.calculate_probabilities()
        self._prob_timer = QTimer()
        self._prob_index = 0
        self._prob_label: List[Label] = []  # текст по всем вероятностям

        self.start_date: Optional[dt.date] = None
        self.end_date: Optional[dt.date] = None

        # Кэш данных для обработчиков движения мыши
        self._cached_dates: List[dt.date] = []
        self._cached_wins_m: List[int] = []
        self._cached_wins_b: List[int] = []
        self._cached_wins_mb: List[int] = []
        self._cached_spent: List[float] = []
        self._stat_label: List[Label] = [Label('') for _ in range(7)]  # текст по всей статистике

        self.figure_winnings = plt.Figure(figsize=(12, 6), dpi=100)
        self.canvas_winnings = FigureCanvas(self.figure_winnings)

        self.figure_efficiency = plt.Figure(figsize=(12, 6), dpi=100)
        self.canvas_efficiency = FigureCanvas(self.figure_efficiency)

        self.figure_frequency_card1 = plt.Figure(figsize=(12, 6), dpi=100)
        self.canvas_frequency_card1 = FigureCanvas(self.figure_frequency_card1)

        self.figure_frequency_card2 = plt.Figure(figsize=(12, 6), dpi=100)
        self.canvas_frequency_card2 = FigureCanvas(self.figure_frequency_card2)

        self.figure_prob_card1 = plt.Figure(figsize=(12, 6), dpi=100)
        self.canvas_prob_card1 = FigureCanvas(self.figure_prob_card1)

        self.figure_prob_card2 = plt.Figure(figsize=(12, 6), dpi=100)
        self.canvas_prob_card2 = FigureCanvas(self.figure_prob_card2)

        self.figure_runs = plt.Figure(figsize=(12, 6), dpi=100)
        self.canvas_runs = FigureCanvas(self.figure_runs)

        self._init_ui()

    # --- UI ---

    def _init_ui(self):
        main_layout = QVBoxLayout()

        # Вкладки
        tab_widgets = {
            "Выигрыши": self._build_winnings_tab(),
            "Эффективность": self._build_efficiency_tab(),
            "Частота выпадения чисел": self._build_frequency_tab(),
            "Вероятность выпадения чисел": self._build_prob_tab(),
            "Прогоны": self._build_runs_tab(),
            "Вероятности": self._build_win_probs_tab(),
            "Статистика": self._build_general_stats_tab()
        }
        self.tabs = QTabWidget()
        for name, widget in tab_widgets.items():
            self.tabs.addTab(widget, name)
        self.tabs.setStyleSheet(f"color: {TEXT_COLOR}; font-size: 14px; font-weight: bold")
        self.tabs.currentChanged.connect(self._on_tab_changed)  # type: ignore
        main_layout.addWidget(self.tabs, stretch=1)

        # Нижняя строка
        bottom_row = QHBoxLayout()

        bottom_row.addWidget(Label("Период: с"))
        self.edit_start_date = EditBox(fixed_width=80, date_mask=True)
        self.edit_start_date.textChanged.connect(self._on_start_date_changed)
        bottom_row.addWidget(self.edit_start_date)

        bottom_row.addWidget(Label("по"))
        self.edit_end_date = EditBox(fixed_width=80, date_mask=True)
        self.edit_end_date.textChanged.connect(self._on_end_date_changed)
        bottom_row.addWidget(self.edit_end_date)

        btn_init_dates = Button("", fixed_width=30, fixed_height=30)
        btn_init_dates.setIcon(QIcon("images/arrow-up.png"))
        btn_init_dates.clicked.connect(self.on_init_dates)
        bottom_row.addWidget(btn_init_dates)

        btn_update_data = Button('', fixed_width=30, fixed_height=30)
        btn_update_data.setIcon(QIcon('images/refresh.png'))
        btn_update_data.clicked.connect(self.update_data)
        bottom_row.addWidget(btn_update_data)

        bottom_row.addSpacing(12)

        btn_refresh = Button("Обновить данные по датам", fixed_width=280)
        btn_refresh.clicked.connect(self.refresh_all)
        bottom_row.addWidget(btn_refresh)

        bottom_row.addStretch()

        btn_back = Button("Назад", fixed_width=180)
        btn_back.clicked.connect(self.open_main_window)
        bottom_row.addWidget(btn_back)

        main_layout.addLayout(bottom_row)
        self.setLayout(main_layout)

        self.on_init_dates()

    def _on_tab_changed(self, index: int):
        if index == 5:
            self._animate_probabilities()
        else:
            [lbl.setVisible(False) for lbl in self._prob_label]

    def _animate_probabilities(self) -> None:
        """Последовательно показывает лейблы с шагом 0.1 секунды."""
        self._prob_index = 0
        self._prob_timer.setInterval(100)
        self._prob_timer.timeout.connect(self._step_prob_label)  # type: ignore
        self._prob_timer.start()

    def _step_prob_label(self) -> None:
        if self._prob_index >= len(self.winning_probabilities):
            self._prob_timer.stop()
            self._prob_timer.timeout.disconnect()  # type: ignore
            return
        self._prob_label[self._prob_index].setVisible(True)
        self._prob_index += 1

    def _build_winnings_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        self.canvas_winnings.mpl_connect("motion_notify_event", self.on_motion_in_winnings)
        layout.addWidget(self._wrap_in_frame(self.canvas_winnings), stretch=1)

        self.lbl_hover_winnings = Label("Наведите на график, чтобы увидеть детали")
        layout.addWidget(self.lbl_hover_winnings)

        return tab

    def _build_efficiency_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        self.canvas_efficiency.mpl_connect("motion_notify_event", self.on_motion_in_efficiency)
        layout.addWidget(self._wrap_in_frame(self.canvas_efficiency), stretch=1)

        self.lbl_hover_efficiency = Label("Эффективность = (морковки + баллы × k) / затраты, "
                                          "где k - коэффициент пересчета баллов в морковки")
        layout.addWidget(self.lbl_hover_efficiency)

        return tab

    def _build_frequency_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        # Верхняя часть: график 1–35
        top_frame = self._wrap_in_frame(self.canvas_frequency_card1)
        top_container = QVBoxLayout()
        top_container.addWidget(top_frame, stretch=1)
        layout.addLayout(top_container, stretch=1)

        # Разделитель
        layout.addSpacing(12)

        # Нижняя часть: график 1–54
        bottom_frame = self._wrap_in_frame(self.canvas_frequency_card2)
        bottom_container = QVBoxLayout()
        bottom_container.addWidget(bottom_frame, stretch=1)
        layout.addLayout(bottom_container, stretch=1)

        return tab

    def _build_prob_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        top_frame = self._wrap_in_frame(self.canvas_prob_card1)
        bottom_frame = self._wrap_in_frame(self.canvas_prob_card2)

        layout.addWidget(top_frame)
        layout.addSpacing(12)
        layout.addWidget(bottom_frame)

        return tab

    def _build_runs_tab(self) -> QWidget:
        tab = QWidget()
        layout = QHBoxLayout(tab)
        left_layout = QVBoxLayout()

        # Схема призов
        win_list = list(self.winning_data.keys())
        win_row = QHBoxLayout()
        win_row.addWidget(Label("Схема призов"))
        self.win_combo = ComboList(fixed_width=105)
        if win_list:
            self.win_combo.addItems(win_list)
            self.win_combo.setCurrentText(win_list[-1])
        win_row.addWidget(self.win_combo)

        # Цена билета
        cost_row = QHBoxLayout()
        cost_row.addWidget(Label('Цена билета'))
        self.cost_spin = EditSpin(fixed_width=60)
        cost_row.addWidget(self.cost_spin)

        # Цена за балл
        cost_point_row = QHBoxLayout()
        cost_point_row.addWidget(Label('Цена за балл'))
        self.cost_point_spin = EditSpin(fixed_width=60)
        cost_point_row.addWidget(self.cost_point_spin)

        # Количество билетов
        q_row = QHBoxLayout()
        q_row.addWidget(Label('Количество билетов'))
        self.q_spin = EditSpin(fixed_width=60)
        q_row.addWidget(self.q_spin)

        # Прогоны
        runs_row = QHBoxLayout()
        runs_row.addWidget(Label('Прогоны'))
        self.runs_spin = EditSpin(fixed_width=100, maximum=1_000_000, step=100)
        runs_row.addWidget(self.runs_spin)

        # Кнопка запуска
        run_btn = Button('Запустить')
        run_btn.clicked.connect(self._on_run_button_clicked)

        # Прогресс бар
        self.progress_bar = QProgressBar()
        self.progress_bar.setVisible(False)
        self.progress_bar.setMaximum(100)

        # Таблица результатов прогонов
        self.runs_table = QTableWidget()
        self.runs_table.cellClicked.connect(self._on_runs_table_clicked)  # type: ignore
        self.runs_table.setColumnCount(8)
        headers = ["Схема", "Цена", "Цена/балл", "Билетов", "Прогонов", "Эфф-ть", "win %", "Время"]
        self.runs_table.setHorizontalHeaderLabels(headers)
        self.runs_table.setStyleSheet(f'color: {TEXT_COLOR}; font-size: 12px')
        self.runs_table.setColumnWidth(0, 60)
        self.runs_table.setColumnWidth(1, 40)
        self.runs_table.setColumnWidth(2, 60)
        self.runs_table.setColumnWidth(3, 60)
        self.runs_table.setColumnWidth(4, 65)
        self.runs_table.setColumnWidth(5, 50)
        self.runs_table.setColumnWidth(6, 50)
        self.runs_table.setColumnWidth(7, 50)
        self.runs_table.setFixedSize(460, 360)
        self.runs_table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.runs_table.verticalHeader().hide()

        left_layout.addLayout(win_row)
        left_layout.addLayout(cost_row)
        left_layout.addLayout(cost_point_row)
        left_layout.addLayout(q_row)
        left_layout.addLayout(runs_row)
        left_layout.addWidget(run_btn)
        left_layout.addWidget(self.progress_bar)
        left_layout.addStretch()
        left_layout.addWidget(self.runs_table)

        layout.addLayout(left_layout)
        layout.addWidget(self._wrap_in_frame(self.canvas_runs), stretch=1)

        return tab

    def _build_win_probs_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        group_box = QGroupBox("Шансы выиграть по вариантам")
        group_win_probs_layout = QVBoxLayout()
        group_win_probs_layout.setSpacing(6)

        for x, y, _, odds in self.winning_probabilities:
            coincidence_text = choose_plural(x, ('совпадение', 'совпадения', 'совпадений'))
            odds_text = f'{odds:.1f}' if odds < 100 else f'{int(odds):,d}'
            text = f'{coincidence_text} в первой карточке' if x else ''
            text += ' и ' if x and y else ''
            text += 'совпадение во второй' if y else ''
            text += f' — 1 шанс из {odds_text} билетов'
            lbl = Label(text)
            lbl.setVisible(False)
            self._prob_label.append(lbl)
            group_win_probs_layout.addWidget(lbl)

        group_box.setLayout(group_win_probs_layout)
        layout.addWidget(group_box)
        return tab

    def _build_general_stats_tab(self) -> QWidget:
        tab = QWidget()
        layout = QVBoxLayout(tab)

        group_box = QGroupBox("Статистика за период")
        group_win_general_stats_layout = QVBoxLayout()
        group_win_general_stats_layout.setSpacing(6)

        # Данные для статистики
        for l in self._stat_label:
            group_win_general_stats_layout.addWidget(l)

        group_box.setLayout(group_win_general_stats_layout)
        layout.addWidget(group_box)
        layout.addStretch()
        return tab

    def _wrap_in_frame(self, canvas: FigureCanvas) -> QFrame:
        frame = QFrame()
        frame.setFrameShape(QFrame.Shape.StyledPanel)
        frame.setStyleSheet(self.FRAME_STYLE)
        frame_layout = QVBoxLayout(frame)
        frame_layout.setContentsMargins(0, 0, 0, 0)
        frame_layout.addWidget(canvas)
        return frame

    # --- Обработчики ввода дат ---

    def _on_start_date_changed(self):
        self.start_date = StatisticsData.parse_date(self.edit_start_date.text())

    def _on_end_date_changed(self):
        self.end_date = StatisticsData.parse_date(self.edit_end_date.text())

    def get_init_dates(self):
        if not self.results_data:
            self.edit_start_date.setText('')
            self.edit_end_date.setText('')
            return

        dates = sorted(self.results_data.keys(), key=lambda d: StatisticsData.parse_date(d))
        self.edit_start_date.setText(dates[0])
        self.edit_end_date.setText(dates[-1])

    def on_init_dates(self):
        self.get_init_dates()
        self.refresh_all()

    def update_data(self):
        self.results_data = load_all_results()
        self.ticket_data = load_all_tickets()
        self.winning_data = load_all_winnings()
        self._stats = StatisticsData(self.results_data, self.ticket_data, self.winning_data)
        self.on_init_dates()

    # --- Обработчики движения мыши ---

    @staticmethod
    def _find_closest_index(event, xvals: List[float]) -> Optional[int]:
        if event.inaxes is None or not xvals:
            return None
        return min(range(len(xvals)), key=lambda i: abs(xvals[i] - event.xdata))

    def on_motion_in_winnings(self, event):
        if self.lbl_hover_winnings is None:
            return

        if not self._cached_dates:
            self.lbl_hover_winnings.setText("Нет данных для отображения")
            return

        xvals = [date2num(d) for d in self._cached_dates]
        idx = self._find_closest_index(event, xvals)
        if idx is None:
            self.lbl_hover_winnings.setText("Наведите на график, чтобы увидеть детали")
            return

        date_str = self._cached_dates[idx].strftime(DATE_FORMAT)
        m_val = self._cached_wins_m[idx]
        b_val = self._cached_wins_b[idx]
        s = self._cached_spent[idx]

        text = f"Дата: {date_str} | Потрачено: {s} 🥕"
        if m_val:
            text += f" | Морковки: {m_val} 🥕"
        if b_val:
            text += f" | Баллы: {b_val} 💵"
        self.lbl_hover_winnings.setText(text)

    def on_motion_in_efficiency(self, event):
        if self.lbl_hover_efficiency is None:
            return

        if not self._cached_dates:
            self.lbl_hover_efficiency.setText("Нет данных для отображения")
            return

        xvals = [date2num(d) for d in self._cached_dates]
        idx = self._find_closest_index(event, xvals)
        if idx is None:
            self.lbl_hover_efficiency.setText("Эффективность = (морковки + баллы × k) / затраты, "
                                              "где k - коэффициент пересчета баллов в морковки")
            return

        date_str = self._cached_dates[idx].strftime(DATE_FORMAT)
        m_val = self._cached_wins_m[idx]
        b_val = self._cached_wins_b[idx]
        mb_val = self._cached_wins_mb[idx]
        k_val = mb_val // b_val if b_val > 0 else 0
        s = self._cached_spent[idx]
        total_m = sum(self._cached_wins_m)
        total_mb = sum(self._cached_wins_mb)
        total_s = sum(self._cached_spent)

        eff = (m_val + mb_val) / s if s > 0 else 0
        total_eff = (total_m + total_mb) / total_s if total_s > 0 else 0.0

        text_m = f"{m_val}🥕" if m_val else ""
        text_b = f"{b_val}💵 × {k_val}" if b_val else ""
        if not text_m and not text_b:
            text_num = "0"
        else:
            text_num = f"({text_m} + {text_b})" if text_m and text_b else text_m or text_b
        total_text = f' | Общая эффективность = {total_m + total_mb} / {total_s} = {total_eff:.2f}'

        self.lbl_hover_efficiency.setText(
            f"Дата: {date_str} | Эффективность = {text_num} / {s}🥕 = {eff:.2f}{total_text}")

    # --- Перерисовка прогонов по клику на "Запуск" или на таблицу ---

    def _on_run_button_clicked(self):
        data = self._calculate_data_for_runs()
        if data is None:
            return

        self.runs_history.insert(0, data)
        self._draw_runs_chart(data)

        row_idx = 0
        self.runs_table.insertRow(row_idx)
        self.runs_table.setItem(row_idx, 0, QTableWidgetItem(data["win_scheme_name"]))
        self.runs_table.setItem(row_idx, 1, QTableWidgetItem(str(data["cost_per_ticket"])))
        self.runs_table.setItem(row_idx, 2, QTableWidgetItem(str(data["cost_per_point"])))
        self.runs_table.setItem(row_idx, 3, QTableWidgetItem(str(data["n_tickets"])))
        self.runs_table.setItem(row_idx, 4, QTableWidgetItem(str(data["n_runs"])))
        self.runs_table.setItem(row_idx, 5, QTableWidgetItem(f"{data['efficiency']:.3f}"))
        self.runs_table.setItem(row_idx, 6, QTableWidgetItem(f"{data['overall_win_points']:.2f}%"))
        self.runs_table.setItem(row_idx, 7, QTableWidgetItem(data['time']))

    def _on_runs_table_clicked(self, row: int, column: int):
        if row < 0 or row >= len(self.runs_history):
            return
        data = self.runs_history[row]
        self._draw_runs_chart(data)

    # --- Вычисления ---

    def _calculate_data_for_runs(self) -> Optional[Dict]:
        win_scheme_name = self.win_combo.currentText()
        if not win_scheme_name or win_scheme_name not in self.winning_data:
            QMessageBox.warning(self, "Ошибка", "Выберите корректную схему призов!")
            return None

        win_scheme = self.winning_data[win_scheme_name]
        cost_per_ticket = self.cost_spin.value()
        cost_per_point = self.cost_point_spin.value()
        n_tickets = self.q_spin.value()
        n_runs = self.runs_spin.value()

        if n_tickets <= 0 or n_runs <= 0 or cost_per_ticket <= 0 or cost_per_point <= 0:
            QMessageBox.warning(self, "Ошибка", "Количество билетов, прогонов и цены должны быть > 0!")
            return None

        start_time = time()
        total_tickets_all_runs = n_tickets * n_runs
        show_progress = total_tickets_all_runs > 49_999

        self.progress_bar.setVisible(show_progress)
        if show_progress:
            self.progress_bar.setValue(0)
            QApplication.processEvents()

        # --- По каждому варианту (x,y) будем хранить список процентов по прогонам ---
        variant_percentages: Dict[Tuple[int, int], List[float]] = {v: [] for v in WINNING_VARIANTS}

        total_spent_all_runs = 0
        total_won_m_all_runs = 0
        total_won_b_all_runs = 0
        total_winning_tickets = 0

        processed = 0  # текущее показание прогресс-бара

        # --- Прогоны ---
        for run_idx in range(n_runs):
            # --- Генерируем один случайный "результат" розыгрыша ---
            random_first = random.sample(range(CARD1_SIZE), 7)
            random_second = random.randint(0, CARD2_SIZE - 1)
            dummy_result = Result(date="_dummy_", win_set=win_scheme_name, cost_per_point=cost_per_point,
                                  first_card_selected=random_first, second_card_selected=random_second)

            # Генерируем n_tickets билетов: у каждого 7 чисел из 0..34 + 1 число 0..53
            tickets = []
            for _ in range(n_tickets):
                t_first = random.sample(range(CARD1_SIZE), 7)
                t_second = random.randint(0, CARD2_SIZE - 1)
                tickets.append(Ticket(ticket=0, first_card_selected=t_first, second_card_selected=t_second))

            # Считаем выигрыши для этого набора билетов по одному результату
            won_m, _, won_b_in_m, spent = dummy_result.calculate_winnings_for_tickets(win_scheme,
                                                                                      TicketSets(date="_dummy_",
                                                                                                 cost=cost_per_ticket,
                                                                                                 win_set=win_scheme_name,
                                                                                                 sets=[tickets]))

            total_spent_all_runs += spent
            total_won_m_all_runs += won_m
            total_won_b_all_runs += won_b_in_m

            # Для каждого варианта считаем процент выигрышных билетов от общего числа
            variant_counts: Dict[Tuple[int, int], int] = {v: 0 for v in WINNING_VARIANTS}
            for t in tickets:
                key = dummy_result.winning_combination(t)
                if key in variant_counts:
                    variant_counts[key] += 1

            total_winning_tickets += sum(variant_counts.values())

            for v in WINNING_VARIANTS:
                pct = (variant_counts[v] / n_tickets) * 100.0 if n_tickets > 0 else 0.0
                variant_percentages[v].append(pct)

            # Обновление прогресс-бара
            if show_progress:
                run_percent = min(100, int((run_idx + 1) / n_runs * 100))
                if processed < run_percent:
                    self.progress_bar.setValue(run_percent)
                    processed = run_percent
                    QApplication.processEvents()

        if show_progress:
            self.progress_bar.setValue(100)
            QApplication.processEvents()
            self.progress_bar.setVisible(False)

        # Считаем статистику по вариантам
        variants_data = []
        for v in WINNING_VARIANTS:
            vals = variant_percentages[v]
            if not vals:
                continue
            mn = min(vals)
            mx = max(vals)
            avg = sum(vals) / len(vals)
            variants_data.append((v, mn, mx, avg))

        # Эффективность и общий процент выигрыша
        total_revenue_points = total_won_m_all_runs + total_won_b_all_runs
        efficiency = total_revenue_points / total_spent_all_runs if total_spent_all_runs > 0 else 0.0
        overall_win_points = (
            (total_winning_tickets / total_tickets_all_runs) * 100 if total_tickets_all_runs else 0.0
        )

        # Расчет времени исполнения
        end_time = time() - start_time
        time_str = 'с'
        if end_time > 60:
            end_time /= 60
            time_str = 'м'
        time_str = f"{end_time:.2f}{time_str}"

        return {
            "win_scheme_name": win_scheme_name,
            "cost_per_ticket": cost_per_ticket,
            "cost_per_point": cost_per_point,
            "n_tickets": n_tickets,
            "n_runs": n_runs,
            "efficiency": efficiency,
            "overall_win_points": overall_win_points,
            "variants_data": variants_data,  # данные для графика
            "time": time_str
        }

    # --- Перерисовка графиков ---

    def refresh_all(self):
        if self.start_date is None or self.end_date is None:
            QMessageBox.warning(self, "Даты не указаны", "Укажите корректные даты!")
            return
        if self.start_date >= self.end_date:
            QMessageBox.warning(self, "Неверные даты", "Начальная дата периода должна быть меньше конечной!")
            return

        # Обновляем кэш один раз
        (
            self._cached_dates,
            self._cached_wins_m,
            self._cached_wins_b,
            self._cached_wins_mb,
            self._cached_spent,
        ) = self._stats.prepare(self.start_date, self.end_date)

        self._draw_winnings_chart()
        self._draw_efficiency_chart()
        self._draw_frequency_charts()
        self._draw_prob_charts()
        self._draw_general_statistic()

    def _draw_winnings_chart(self):
        self.figure_winnings.clear()

        if not self._cached_dates:
            self._draw_empty(self.figure_winnings, "Нет данных для отображения")
            self.canvas_winnings.draw()
            return

        ax1 = self.figure_winnings.add_subplot(111)

        color_m = "#2e7d32"
        ax1.plot(
            self._cached_dates,
            self._cached_wins_m,
            color=color_m,
            marker="o",
            linewidth=2,
            markersize=8,
            label="Морковки",
            zorder=3,
        )
        ax1.fill_between(self._cached_dates, self._cached_wins_m, alpha=0.1, color=color_m, zorder=2)
        ax1.set_xlabel("Дата розыгрыша", fontsize=12, fontweight="bold")
        ax1.set_ylabel("Морковки", fontsize=12, color=color_m, fontweight="bold")
        ax1.tick_params(axis="y", labelcolor=color_m)
        ax1.set_ylim(0)

        ax2 = ax1.twinx()
        color_b = "#1565c0"
        x_pos = [date2num(d) for d in self._cached_dates]
        ax2.bar(
            x_pos,
            self._cached_wins_b,
            width=0.4,
            color=color_b,
            alpha=0.7,
            label="Баллы",
            zorder=1,
            edgecolor=color_b,
            linewidth=1.5,
        )
        ax2.set_ylabel("Баллы", fontsize=12, color=color_b, fontweight="bold")
        ax2.tick_params(axis="y", labelcolor=color_b)
        max_b = max(self._cached_wins_b, default=0)
        ax2.set_ylim(0, max_b * 1.2 if max_b > 0 else 100)

        ax1.xaxis.set_major_formatter(DateFormatter(DATE_FORMAT))
        for label in ax1.get_xticklabels():
            label.set_rotation(30)
        ax1.grid(True, alpha=0.3, linestyle="--")

        for d, b_val in zip(self._cached_dates, self._cached_wins_b):
            if b_val > 0:
                ax2.annotate(
                    str(b_val),
                    (date2num(d), b_val),
                    textcoords="offset points",
                    xytext=(0, 5),
                    ha="center",
                    fontsize=9,
                    color=color_b,
                )

        lines1, labels1 = ax1.get_legend_handles_labels()
        lines2, labels2 = ax2.get_legend_handles_labels()
        ax1.legend(lines1 + lines2, labels1 + labels2, loc="upper left", fontsize=10)
        ax1.set_title("Выигрыши по розыгрышам", fontsize=14, fontweight="bold", pad=15)

        self.figure_winnings.tight_layout()
        self.canvas_winnings.draw()

    def _draw_efficiency_chart(self):
        self.figure_efficiency.clear()

        if not self._cached_dates:
            self._draw_empty(self.figure_efficiency, "Нет данных для отображения")
            self.canvas_efficiency.draw()
            return

        efficiency = [
            (m + b) / s if s > 0 else 0
            for m, b, s in zip(self._cached_wins_m, self._cached_wins_mb, self._cached_spent)
        ]
        top = min((max([1.5] + efficiency), 5)) * 1.2  # установка верхнего предела от 1.8 до 6

        ax = self.figure_efficiency.add_subplot(111)

        color_eff = "#6a1b9a"
        ax.plot(
            self._cached_dates,
            efficiency,
            color=color_eff,
            marker="s",
            linewidth=2,
            markersize=6,
            label="Эффективность",
            zorder=3,
        )
        ax.fill_between(self._cached_dates, efficiency, alpha=0.1, color=color_eff, zorder=2)
        ax.axhline(y=1.0, color="red", linestyle="--", linewidth=1.5, label="Безубыточность (1.0)", zorder=2)

        ax.set_xlabel("Дата розыгрыша", fontsize=12, fontweight="bold")
        ax.set_ylabel("Эффективность", fontsize=12, color=color_eff, fontweight="bold")
        ax.tick_params(axis="y", labelcolor=color_eff)
        ax.set_ylim(0, top)

        ax.xaxis.set_major_formatter(DateFormatter(DATE_FORMAT))
        for label in ax.get_xticklabels():
            label.set_rotation(30)
        ax.grid(True, alpha=0.3, linestyle="--")
        ax.legend(loc="upper left", fontsize=10)
        ax.set_title("Эффективность выигрышей", fontsize=14, fontweight="bold", pad=15)

        self.figure_efficiency.tight_layout()
        self.canvas_efficiency.draw()

    def _draw_frequency_charts(self):
        self.figure_frequency_card1.clear()
        self.figure_frequency_card2.clear()

        if not self._cached_dates:
            self._draw_empty(self.figure_frequency_card1, "Нет данных для отображения")
            self._draw_empty(self.figure_frequency_card2, "Нет данных для отображения")
            self.canvas_frequency_card1.draw()
            self.canvas_frequency_card2.draw()
            return

        freq_first_card, freq_second_card = self._stats.prepare_numbers_frequency(self.start_date, self.end_date)

        # График 1: 1–35
        ax1 = self.figure_frequency_card1.add_subplot(111)
        x1 = list(range(1, 36))
        color1 = "#2e7d32"
        ax1.bar(x1, freq_first_card, color=color1, edgecolor=color1, linewidth=0.8)
        ax1.set_xlabel("Число", fontsize=12, fontweight="bold")
        ax1.set_ylabel("Количество выпадений", fontsize=12, fontweight="bold")
        ax1.set_xticks(x1)
        ax1.set_xticklabels([str(n) for n in x1], fontsize=8, rotation=90)
        ax1.set_title("Частота выпадения чисел в первой карточке", fontsize=14, fontweight="bold", pad=15)
        ax1.grid(True, axis="y", alpha=0.3, linestyle="--")

        max_freq = max(freq_first_card, default=0)
        for n, freq in enumerate(freq_first_card, start=1):
            if freq > 0:
                if freq > max_freq / 3 and max_freq > 0:
                    y_pos = max_freq * 0.1
                    color = 'white'
                else:
                    y_pos = freq
                    color = color1
                ax1.annotate(str(freq), (n, y_pos), textcoords="offset points", va='bottom',
                             xytext=(0, 5), ha="center", fontsize=10, color=color)

        self.figure_frequency_card1.tight_layout()
        self.canvas_frequency_card1.draw()

        # График 2: 1–54
        ax2 = self.figure_frequency_card2.add_subplot(111)
        x2 = list(range(1, 55))
        color2 = "#1565c0"
        ax2.bar(x2, freq_second_card, color=color2, edgecolor=color2, linewidth=0.8)
        ax2.set_xlabel("Число", fontsize=12, fontweight="bold")
        ax2.set_ylabel("Количество выпадений", fontsize=12, fontweight="bold")
        ax2.set_xticks(x2)
        ax2.set_xticklabels([str(n) for n in x2], fontsize=7, rotation=90)
        ax2.set_title("Частота выпадения чисел во второй карточке", fontsize=14, fontweight="bold", pad=15)
        ax2.grid(True, axis="y", alpha=0.3, linestyle="--")

        max_freq = max(freq_second_card, default=0)
        for n, freq in enumerate(freq_second_card, start=1):
            if freq > 0:
                y_pos = max_freq * 0.1
                ax2.annotate(str(freq), (n, y_pos), textcoords="offset points", va='bottom',
                             xytext=(0, 5), ha="center", fontsize=10, color='white')

        self.figure_frequency_card2.tight_layout()
        self.canvas_frequency_card2.draw()

    def _draw_prob_charts(self):
        self.figure_prob_card1.clear()
        self.figure_prob_card2.clear()

        if not self._cached_dates:
            self._draw_empty(self.figure_prob_card1, "Нет данных для отображения")
            self._draw_empty(self.figure_prob_card2, "Нет данных для отображения")
            self.canvas_prob_card1.draw()
            self.canvas_prob_card2.draw()
            return

        prob_first_card, prob_second_card = self._stats.prepare_probabilities(self.start_date, self.end_date)

        # График 1: 1–35
        ax1 = self.figure_prob_card1.add_subplot(111)

        prob1 = sorted(enumerate(prob_first_card, start=1), key=lambda p: p[1], reverse=True)
        x_pos = list(range(1, len(prob1) + 1))
        heights = [p[1] for p in prob1]  # высоты столбцов (вероятности)
        labels = [str(p[0]) for p in prob1]  # подписи: реальные номера чисел
        color1 = "#2e7d32"

        ax1.bar(x_pos, heights, color=color1, edgecolor=color1, linewidth=0.8)
        ax1.set_xlabel("Числа", fontsize=12, fontweight="bold")
        ax1.set_ylabel("Прогнозная вероятность (%)", fontsize=12, fontweight="bold")
        ax1.set_xticks(x_pos)
        ax1.set_xticklabels(labels, fontsize=8, rotation=90)
        ax1.set_title("Вероятность выпадения чисел в первой карточке, отсортировано по убыванию",
                      fontsize=14, fontweight="bold", pad=15)
        ax1.grid(True, axis="y", alpha=0.3, linestyle="--")

        max_prob1 = max(heights, default=0)
        for n, prob in enumerate(heights, start=1):
            if prob > 0:
                if prob > max_prob1 / 3 and max_prob1 > 0:
                    y_pos = max_prob1 * 0.1
                    color = 'white'
                else:
                    y_pos = prob
                    color = color1
                ax1.annotate(f'{prob:.2f}%', (n, y_pos), va='bottom', textcoords="offset points",
                             xytext=(0, 5), ha="center", fontsize=9, rotation=90, color=color)

        self.figure_prob_card1.tight_layout()
        self.canvas_prob_card1.draw()

        # График 2: 1–54
        ax2 = self.figure_prob_card2.add_subplot(111)

        prob2 = sorted(enumerate(prob_second_card, start=1), key=lambda p: p[1], reverse=True)
        x_pos = list(range(1, len(prob2) + 1))
        heights = [p[1] for p in prob2]  # высоты столбцов (вероятности)
        labels = [str(p[0]) for p in prob2]  # подписи: реальные номера чисел
        color2 = "#1565c0"

        ax2.bar(x_pos, heights, color=color2, edgecolor=color2, linewidth=0.8)
        ax2.set_xlabel("Числа", fontsize=12, fontweight="bold")
        ax2.set_ylabel("Прогнозная вероятность (%)", fontsize=12, fontweight="bold")
        ax2.set_xticks(x_pos)
        ax2.set_xticklabels(labels, fontsize=7, rotation=90)
        ax2.set_title("Вероятность выпадения чисел во второй карточке, отсортировано по убыванию",
                      fontsize=14, fontweight="bold", pad=15)
        ax2.grid(True, axis="y", alpha=0.3, linestyle="--")

        max_prob2 = max(heights, default=0)
        for n, prob in enumerate(heights, start=1):
            if prob > 0:
                if prob > max_prob2 / 3 and max_prob2 > 0:
                    y_pos = max_prob2 * 0.1
                    color = 'white'
                else:
                    y_pos = prob
                    color = color2
                ax2.annotate(f'{prob:.2f}%', (n, y_pos), va='bottom', textcoords="offset points",
                             xytext=(0, 5), ha="center", fontsize=8, rotation=90, color=color)

        self.figure_prob_card2.tight_layout()
        self.canvas_prob_card2.draw()

    def _draw_runs_chart(self, data: Optional[Dict] = None):
        """
        Рисует график. Если data не передан — запускает расчёт заново.
        Используется:
          - по кнопке «Запустить» (data=None)
          - при клике на строку таблицы (data=self.runs_history[row])
        """
        if data is None:
            data = self._calculate_data_for_runs()
            if data is None:
                return

        self.figure_runs.clear()
        ax = self.figure_runs.add_subplot(111)

        variants_data = data["variants_data"]
        n_runs = data["n_runs"]

        x_positions = list(range(len(variants_data)))
        mins = [d[1] for d in variants_data]
        maxs = [d[2] for d in variants_data]
        avgs = [d[3] for d in variants_data]
        labels = [f"{x}+{y}" for (x, y), _, _, _ in variants_data]

        color_bar = "#2e7d32"
        color_err = "#d32f2f"

        ax.bar(x_positions, avgs, width=0.6, color=color_bar, edgecolor=color_bar)

        for i, (mn, mx) in enumerate(zip(mins, maxs)):
            ax.plot([i, i], [mn, mx], color=color_err, linewidth=2)
            ax.scatter([i, i], [mn, mx], color=color_err, s=15)

        ax.set_xticks(x_positions)
        ax.set_xticklabels(labels, ha="center")
        ax.set_ylabel("Процент выигрышных билетов (%)", fontsize=12, fontweight="bold")
        ax.set_xlabel("Вариант (совпадений в 1-й карточке + во 2-й карточке)", fontsize=12, fontweight="bold")
        ax.set_title(f"Распределение выигрышей по вариантам ({n_runs:,d} прогонов)", fontsize=14,
                     fontweight="bold", pad=15)
        ax.grid(True, axis="y", alpha=0.3, linestyle="--")

        for var, avg in enumerate(avgs):
            if avg > 0:
                percent = f'{avg:.4f}%' if avg < 0.01 else (f'{avg:.3f}%' if avg < 1 else f'{avg:.2f}%')
                ax.annotate(percent, (var, avg), textcoords="offset points", xytext=(0, 5),
                            ha="center", fontsize=8, color='black')

        self.figure_runs.tight_layout()
        self.canvas_runs.draw()

    def _draw_general_statistic(self):
        dates = [d.strftime(DATE_FORMAT) for d in self._cached_dates]
        total_m = sum(self._cached_wins_m)
        total_b = sum(self._cached_wins_b)
        total_mb = sum(self._cached_wins_mb)
        total_s = sum(self._cached_spent)
        total_eff = (total_m + total_mb) / total_s if total_s else 0.0

        days = sum([1 for d in self.results_data if self.start_date <= StatisticsData.parse_date(d) <= self.end_date])
        text = f'Розыгрышей: {days}'
        self._stat_label[0].setText(text)

        text = f'Участие в розыгрышах: {len(set(self.ticket_data) & set(dates))}'
        self._stat_label[1].setText(text)

        tickets = tickets_win = 0
        for date_str in dates:
            if date_str in self.ticket_data:
                ticket_sets = self.ticket_data[date_str].sets
                tickets += sum([1 for s in ticket_sets for t in s if t.is_valid()])
                if date_str in self.results_data:
                    result = self.results_data[date_str]
                    for s in ticket_sets:
                        for ticket in s:
                            if ticket.is_valid():
                                x, y = result.winning_combination(ticket)
                                if x >= 2 or y >= 1:
                                    tickets_win += 1
        percent = tickets_win / tickets * 100 if tickets else 0
        text = f'Участвовало билетов: {tickets}'
        self._stat_label[2].setText(text)

        text = f'Билетов с выигрышем: {tickets_win} ({round(percent, 2):.2f}%)'
        self._stat_label[3].setText(text)

        text = f'Потрачено: {total_s:,d} 🥕'
        self._stat_label[4].setText(text)

        text = f'Выиграно: {total_m:,d} 🥕 + {total_b:,d} 💵 = в сумме {total_m + total_mb:,d} 🥕'
        self._stat_label[5].setText(text)

        text = f'Эффективность: {total_eff:.2f}'
        self._stat_label[6].setText(text)

    @staticmethod
    def _draw_empty(figure, text: str):
        ax = figure.add_subplot(111)
        ax.text(
            0.5,
            0.5,
            text,
            transform=ax.transAxes,
            ha="center",
            va="center",
            fontsize=24,
            color="#888",
        )
        ax.axis("off")

    @staticmethod
    def open_main_window():
        Window.open_or_activate(WelcomeWindow)


def change_style(widget, parameter: str, value: str):
    style = widget.styleSheet()
    pattern = r'(?<!-)\b' + re.escape(parameter) + r'\b(\s*:\s*)[^;]+'
    if re.search(pattern, style):
        widget.setStyleSheet(re.sub(pattern, parameter + r'\1' + value, style))


# Unhandled exception interceptor
def excepthook(exc_type, exc_value, tb):
    import traceback
    traceback.print_exception(exc_type, exc_value, tb)
    QApplication.quit()


if __name__ == '__main__':
    app = QApplication(sys.argv)
    # app.setStyle('Fusion')
    window = WelcomeWindow()
    window.show()
    sys.excepthook = excepthook
    sys.exit(app.exec())
