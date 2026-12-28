"""A window to practise on, made with Qt: python practice_qt.py STATE.json. Everything that is done in it is written to that file."""
import sys

try:
    from PyQt6 import QtCore, QtGui, QtWidgets as Q
    QAction = QtGui.QAction
except ImportError:
    from PyQt5 import QtCore, QtGui, QtWidgets as Q
    QAction = Q.QAction

from practice_words import COUNTRIES, PRODUCTS, write


class Practice(Q.QMainWindow):
    def __init__(self, to: str):
        super().__init__()
        self.to, self.log = to, []
        self.setWindowTitle("Practice order (Qt)")
        self.resize(720, 680)
        bar = self.menuBar()
        f, e, v = bar.addMenu("&File"), bar.addMenu("&Edit"), bar.addMenu("&View")
        self.item(f, "&Save", "Ctrl+S")
        x = f.addMenu("&Export As")
        self.item(x, "&PDF…"), self.item(x, "Plain &Text…"), self.item(f, "&Print…", "Ctrl+P")
        self.item(e, "&Undo", "Ctrl+Z").setEnabled(False)
        self.item(e, "&Preferences")
        self.ruler = self.item(v, "Show &Ruler")
        self.ruler.setCheckable(True)
        tabs = self.tabs = Q.QTabWidget()
        self.setCentralWidget(tabs)
        page = Q.QWidget()
        g = Q.QFormLayout(page)
        tabs.addTab(page, "Order")
        self.name, self.mail, self.secret, self.notes = Q.QLineEdit(), Q.QLineEdit(placeholderText="you@example.com"), Q.QLineEdit("hunter2", echoMode=Q.QLineEdit.EchoMode.Password), Q.QPlainTextEdit()
        self.country, self.gift, self.amount, self.size = Q.QComboBox(), Q.QCheckBox("Gift wrap"), Q.QSlider(QtCore.Qt.Orientation.Horizontal), Q.QSpinBox(singleStep=5, maximum=100)
        self.country.addItems(COUNTRIES)
        self.amount.setRange(1, 20)
        self.notes.setMaximumHeight(70)
        g.addRow("&Name", self.name), g.addRow(self.mail), g.addRow("Pass&word", self.secret), g.addRow("N&otes", self.notes), g.addRow("&Country", self.country), g.addRow("&Amount", self.amount), g.addRow("Si&ze", self.size), g.addRow(self.gift)
        self.fast, self.slow = Q.QRadioButton("Express"), Q.QRadioButton("Standard")
        self.fast.setChecked(True)
        ways = Q.QHBoxLayout()
        ways.addWidget(self.fast), ways.addWidget(self.slow)
        g.addRow(ways)
        self.list = Q.QListWidget()
        self.list.addItems(PRODUCTS)
        self.list.setMaximumHeight(110)
        g.addRow(self.list)
        row = Q.QHBoxLayout()
        for text, f in (("Place order", self.order), ("Delete all", self.ask), ("Refund", None)):
            b = Q.QPushButton(text)
            b.setEnabled(f is not None)
            if f:
                b.clicked.connect(f)
            row.addWidget(b)
        icon = Q.QToolButton(toolTip="Refresh prices", icon=self.style().standardIcon(Q.QStyle.StandardPixmap.SP_BrowserReload))
        icon.clicked.connect(lambda: self.did("refresh"))
        row.addWidget(icon)
        g.addRow(row)
        self.status = Q.QLabel("Nothing ordered yet")
        g.addRow(self.status)
        t = self.table = Q.QTableWidget(300, 2)
        t.setHorizontalHeaderLabels(["Article", "Price"])
        t.setSelectionBehavior(Q.QAbstractItemView.SelectionBehavior.SelectRows)
        for i in range(300):
            t.setItem(i, 0, Q.QTableWidgetItem(f"Item {i + 1}")), t.setItem(i, 1, Q.QTableWidgetItem(f"{(i + 1) * 3}.50"))
        tabs.addTab(t, "Stock")
        for s in (self.name.textChanged, self.mail.textChanged, self.secret.textChanged, self.notes.textChanged, self.country.currentIndexChanged, self.gift.toggled, self.fast.toggled, self.amount.valueChanged, self.size.valueChanged,
                  self.list.itemSelectionChanged, t.itemSelectionChanged, tabs.currentChanged, t.verticalScrollBar().valueChanged, self.ruler.toggled):
            s.connect(self.save)
        self.show()
        self.name.setFocus()
        self.save()

    def item(self, m, name, keys=""):
        a = QAction(name, self)
        if keys:
            a.setShortcut(QtGui.QKeySequence(keys))
        a.triggered.connect(lambda *_: self.did("menu " + name.replace("&", "")))
        m.addAction(a)
        return a

    def did(self, what):
        self.log.append(what)
        self.save()

    def order(self, *_):
        self.status.setText(f"Ordered for {self.name.text() or 'nobody'}")
        self.did("order")

    def ask(self, *_):
        B = Q.QMessageBox.StandardButton
        d = Q.QMessageBox(Q.QMessageBox.Icon.Question, "Please confirm", "Delete all orders?", B.Ok | B.Cancel, self)
        d.setInformativeText("This can not be undone.")
        d.finished.connect(lambda r: self.did("deleted" if d.standardButton(d.clickedButton()) == B.Ok else "kept"))
        d.open()

    def save(self, *_):
        i, rows = (self.list.selectedItems() or [None])[0], self.table.selectionModel().selectedRows()
        write(self.to, dict(name=self.name.text(), mail=self.mail.text(), password=self.secret.text(), notes=self.notes.toPlainText(), country=self.country.currentText(), gift=self.gift.isChecked(), way="Express" if self.fast.isChecked() else "Standard",
                            amount=self.amount.value(), size=self.size.value(), product=i.text() if i else None, article=f"Item {rows[0].row() + 1}" if rows else None, tab=self.tabs.currentIndex(), ruler=self.ruler.isChecked(),
                            scroll=self.table.verticalScrollBar().value(), log=self.log))


if __name__ == "__main__":
    app = Q.QApplication(["practice-qt"])
    keep = Practice(sys.argv[1])
    sys.exit(app.exec() if hasattr(app, "exec") else app.exec_())
