import sys
from PySide6.QtWidgets import (
    QApplication,
    QWidget,
    QHBoxLayout,
    QVBoxLayout,
    QListWidget,
    QListWidgetItem,
    QLabel,
    QPushButton,
    QLineEdit,
    QSpinBox,
    QMessageBox,
    QComboBox,
    QFileDialog,
)
from PySide6.QtCore import Qt

import db
import pdfs


def euro(cents: int) -> str:
    return f"{cents/100:.2f} €"


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Ordinazioni Ristorante (Sala) - 1 PC")
        self.resize(1180, 680)

        self.order_id = None

        # --- Top controls ---
        self.tavolo_input = QLineEdit()
        self.tavolo_input.setPlaceholderText("Tavolo (es. 5, A1, Takeaway)")

        self.btn_nuovo = QPushButton("Nuovo ordine")
        self.btn_invia = QPushButton("Segna come inviato")
        self.btn_chiudi = QPushButton("Chiudi ordine")

        # --- Left: menu ---
        self.menu_list = QListWidget()
        self.qta = QSpinBox()
        self.qta.setMinimum(1)
        self.qta.setMaximum(99)
        self.qta.setValue(1)

        self.bill_combo = QComboBox()
        self.bill_combo.addItems(["Conto 1", "Conto 2", "Conto 3", "Conto 4"])

        self.btn_add = QPushButton("Aggiungi")

        # --- Center: cart ---
        self.cart_list = QListWidget()
        self.total_label = QLabel("Totale: 0.00 €")
        self.state_label = QLabel("Stato: -")

        self.btn_move = QPushButton("Sposta riga su conto selezionato")
        self.btn_del = QPushButton("Elimina riga selezionata")

        self.btn_pdf_totale = QPushButton("PDF conto totale")
        self.btn_pdf_conto = QPushButton("PDF conto selezionato")

        # --- Right: orders history ---
        self.orders_list = QListWidget()
        self.btn_load_order = QPushButton("Carica ordine selezionato")

        # --- Layout ---
        top_controls = QHBoxLayout()
        top_controls.addWidget(self.tavolo_input)
        top_controls.addWidget(self.btn_nuovo)
        top_controls.addWidget(self.btn_invia)
        top_controls.addWidget(self.btn_chiudi)

        left = QVBoxLayout()
        left.addWidget(QLabel("Menu"))
        left.addWidget(self.menu_list)
        left.addWidget(QLabel("Quantità"))
        left.addWidget(self.qta)
        left.addWidget(QLabel("Assegna a conto"))
        left.addWidget(self.bill_combo)
        left.addWidget(self.btn_add)

        center = QVBoxLayout()
        center.addWidget(QLabel("Righe ordine"))
        center.addWidget(self.cart_list)
        center.addWidget(self.total_label)
        center.addWidget(self.state_label)
        center.addWidget(self.btn_move)
        center.addWidget(self.btn_del)
        center.addWidget(self.btn_pdf_totale)
        center.addWidget(self.btn_pdf_conto)

        right = QVBoxLayout()
        right.addWidget(QLabel("Storico ordini (ultimi 50)"))
        right.addWidget(self.orders_list)
        right.addWidget(self.btn_load_order)

        body = QHBoxLayout()
        body.addLayout(left, 3)
        body.addLayout(center, 4)
        body.addLayout(right, 3)

        main = QVBoxLayout()
        main.addLayout(top_controls)
        main.addLayout(body)
        self.setLayout(main)

        # --- Signals ---
        self.btn_nuovo.clicked.connect(self.new_order)
        self.btn_add.clicked.connect(self.add_to_cart)
        self.btn_invia.clicked.connect(self.send_order)
        self.btn_chiudi.clicked.connect(self.close_order)
        self.btn_pdf_totale.clicked.connect(self.export_pdf_total)
        self.btn_pdf_conto.clicked.connect(self.export_pdf_selected)
        self.btn_move.clicked.connect(self.move_selected_row)
        self.btn_del.clicked.connect(self.delete_selected_row)
        self.btn_load_order.clicked.connect(self.load_selected_order)

        # init
        self.refresh_menu()
        self.refresh_orders()
        self.refresh_cart()

    def refresh_menu(self):
        self.menu_list.clear()
        for r in db.list_menu():
            text = f"[{r['categoria']}] {r['nome']} - {euro(r['prezzo_centesimi'])}"
            it = QListWidgetItem(text)
            it.setData(Qt.UserRole, dict(r))
            self.menu_list.addItem(it)

    def refresh_cart(self):
        self.cart_list.clear()
        if not self.order_id:
            self.total_label.setText("Totale: 0.00 €")
            self.state_label.setText("Stato: -")
            return

        rows = db.get_order_rows(self.order_id)
        for r in rows:
            conto = r["bill_no"]
            importo = r["qta"] * r["prezzo_centesimi"]
            it = QListWidgetItem(
                f"(Conto {conto})  {r['qta']} x {r['nome']}  = {euro(importo)}"
            )
            it.setData(Qt.UserRole, dict(r))
            self.cart_list.addItem(it)

        tot = db.recalc_total(self.order_id)
        order = db.get_order(self.order_id)
        stato = order["stato"] if order else "-"
        self.total_label.setText(f"Totale: {euro(tot)}")
        self.state_label.setText(f"Stato: {stato}")

    def refresh_orders(self):
        self.orders_list.clear()
        for o in db.list_orders():
            it = QListWidgetItem(
                f"#{o['id']} | Tavolo: {o['tavolo']} | {o['stato']} | {euro(o['totale_centesimi'])} | {o['created_at']}"
            )
            it.setData(Qt.UserRole, dict(o))
            self.orders_list.addItem(it)

    def new_order(self):
        tavolo = self.tavolo_input.text().strip()
        if not tavolo:
            QMessageBox.warning(self, "Manca il tavolo", "Inserisci un tavolo o 'Takeaway'.")
            return
        self.order_id = db.create_order(tavolo)
        self.refresh_cart()
        self.refresh_orders()

    def add_to_cart(self):
        if not self.order_id:
            QMessageBox.information(self, "Nessun ordine", "Crea prima un nuovo ordine.")
            return
        item = self.menu_list.currentItem()
        if not item:
            QMessageBox.information(self, "Seleziona un prodotto", "Seleziona un prodotto dal menu.")
            return
        row = item.data(Qt.UserRole)
        bill_no = self.bill_combo.currentIndex() + 1
        db.add_row(self.order_id, row, int(self.qta.value()), bill_no)
        self.refresh_cart()

    def send_order(self):
        if not self.order_id:
            return
        db.set_order_state(self.order_id, "inviato")
        QMessageBox.information(self, "OK", "Ordine segnato come 'inviato'.")
        self.refresh_cart()
        self.refresh_orders()

    def close_order(self):
        if not self.order_id:
            return
        db.set_order_state(self.order_id, "chiuso")
        QMessageBox.information(self, "OK", "Ordine chiuso.")
        self.order_id = None
        self.refresh_cart()
        self.refresh_orders()

    def load_selected_order(self):
        it = self.orders_list.currentItem()
        if not it:
            return
        o = it.data(Qt.UserRole)
        self.order_id = o["id"]
        self.tavolo_input.setText(o["tavolo"])
        self.refresh_cart()

    def delete_selected_row(self):
        it = self.cart_list.currentItem()
        if not it:
            return
        r = it.data(Qt.UserRole)
        row_id = r["id"]
        db.delete_row(row_id)
        self.refresh_cart()

    def move_selected_row(self):
        it = self.cart_list.currentItem()
        if not it:
            return
        r = it.data(Qt.UserRole)
        row_id = r["id"]
        bill_no = self.bill_combo.currentIndex() + 1
        db.move_row_to_bill(row_id, bill_no)
        self.refresh_cart()

    def export_pdf_total(self):
        if not self.order_id:
            return
        order = db.get_order(self.order_id)
        tavolo = order["tavolo"] if order else (self.tavolo_input.text().strip() or "—")
        rows = db.get_order_rows(self.order_id)
        tot = db.recalc_total(self.order_id)

        path, _ = QFileDialog.getSaveFileName(
            self,
            "Salva PDF",
            f"conto_ordine_{self.order_id}.pdf",
            "PDF (*.pdf)",
        )
        if not path:
            return
        pdfs.export_bill_pdf(path, tavolo, self.order_id, rows, tot, "CONTO TOTALE")
        QMessageBox.information(self, "PDF creato", f"Salvato: {path}")

    def export_pdf_selected(self):
        if not self.order_id:
            return
        order = db.get_order(self.order_id)
        tavolo = order["tavolo"] if order else (self.tavolo_input.text().strip() or "—")
        bill_no = self.bill_combo.currentIndex() + 1
        rows = db.get_order_rows(self.order_id, bill_no=bill_no)
        tot = db.calc_total_by_bill(self.order_id, bill_no)

        path, _ = QFileDialog.getSaveFileName(
            self,
            "Salva PDF",
            f"conto{bill_no}_ordine_{self.order_id}.pdf",
            "PDF (*.pdf)",
        )
        if not path:
            return
        pdfs.export_bill_pdf(path, tavolo, self.order_id, rows, tot, f"CONTO {bill_no}")
        QMessageBox.information(self, "PDF creato", f"Salvato: {path}")


if __name__ == "__main__":
    db.init_db()
    db.seed_demo_data()
    app = QApplication(sys.argv)
    w = MainWindow()
    w.show()
    sys.exit(app.exec())
