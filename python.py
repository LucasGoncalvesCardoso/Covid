# covid_gui.py - versão 100% corrigida (MySQL + PyQt5 + Gráficos)
import sys
import pandas as pd
from sqlalchemy import create_engine
from PyQt5 import QtWidgets, QtCore
import matplotlib.pyplot as plt

# ----------------------------
# CONFIGURAÇÃO
# ----------------------------
DB_CONFIG = {
    "host": "localhost",
    "port": 3306,
    "user": "root",
    "password": "xmnxmn123",
    "database": "covid_db"
}
TABLE_NAME = "caso_full_filtrado"

# cria engine sqlalchemy para mysql+pymysql
ENGINE = create_engine(
    f"mysql+pymysql://{DB_CONFIG['user']}:{DB_CONFIG['password']}@"
    f"{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"
)

# ----------------------------

# util: executar query e retornar DataFrame
def run_query(sql, params=None):
    df = pd.read_sql(sql, ENGINE, params=params)
    return df

# modelo para exibir DataFrame no QTableView
class PandasModel(QtCore.QAbstractTableModel):
    def __init__(self, df=pd.DataFrame(), parent=None):
        super().__init__(parent)
        self._df = df.copy()

    def headerData(self, section, orientation, role=QtCore.Qt.DisplayRole):
        if role != QtCore.Qt.DisplayRole:
            return None
        if orientation == QtCore.Qt.Horizontal:
            return str(self._df.columns[section])
        else:
            return str(self._df.index[section])

    def rowCount(self, parent=QtCore.QModelIndex()):
        return len(self._df.index)

    def columnCount(self, parent=QtCore.QModelIndex()):
        return len(self._df.columns)

    def data(self, index, role=QtCore.Qt.DisplayRole):
        if not index.isValid():
            return None
        if role == QtCore.Qt.DisplayRole:
            value = self._df.iloc[index.row(), index.column()]
            if pd.isna(value):
                return ""
            return str(value)
        return None

    def sort(self, column, order):
        colname = self._df.columns[column]
        self.layoutAboutToBeChanged.emit()
        self._df.sort_values(colname, ascending=(order == QtCore.Qt.AscendingOrder), inplace=True)
        self._df.reset_index(drop=True, inplace=True)
        self.layoutChanged.emit()

# Main Window
class MainWindow(QtWidgets.QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Relatórios COVID - MySQL")
        self.setMinimumSize(1200, 700)
        central = QtWidgets.QWidget()
        self.setCentralWidget(central)
        layout = QtWidgets.QVBoxLayout(central)

        # Top: botões
        btn_layout = QtWidgets.QHBoxLayout()
        self.btn_total_mortes = QtWidgets.QPushButton("1. Total de mortes por cidade")
        self.btn_pop_before_after = QtWidgets.QPushButton("2. População antes/depois")
        self.btn_top10 = QtWidgets.QPushButton("3. Top 10 cidades por mortes")
        self.btn_maior = QtWidgets.QPushButton("4. Maior cidade + mortes")
        self.btn_menor = QtWidgets.QPushButton("5. Menor cidade + mortes")
        for btn in [self.btn_total_mortes, self.btn_pop_before_after, self.btn_top10, self.btn_maior, self.btn_menor]:
            btn.setMinimumHeight(40)
            btn.setStyleSheet("font-weight:bold; font-size:11pt;")
            btn_layout.addWidget(btn)
        layout.addLayout(btn_layout)

        # Middle: tabela
        self.table = QtWidgets.QTableView()
        layout.addWidget(self.table)

        # Bottom: log
        self.log = QtWidgets.QTextEdit()
        self.log.setReadOnly(True)
        self.log.setMaximumHeight(120)
        layout.addWidget(self.log)

        # sinais
        self.btn_total_mortes.clicked.connect(self.show_total_mortes)
        self.btn_pop_before_after.clicked.connect(self.show_pop_before_after)
        self.btn_top10.clicked.connect(self.show_top10_and_plot)
        self.btn_maior.clicked.connect(self.show_maior_cidade)
        self.btn_menor.clicked.connect(self.show_menor_cidade)

        self.current_df = pd.DataFrame()
        self.log_message(f"Pronto — conectado: {DB_CONFIG['host']}:{DB_CONFIG['port']} (DB: {DB_CONFIG['database']})")

    def log_message(self, msg):
        self.log.append(msg)

    def show_df(self, df):
        self.current_df = df.copy()
        model = PandasModel(df)
        self.table.setModel(model)
        self.table.resizeColumnsToContents()
        self.log_message(f"Mostrando {len(df)} linhas.")

    # 1) Total de mortes por cidade
    def show_total_mortes(self):
        try:
            sql = f"""
                SELECT city, MAX(last_available_deaths) AS total_mortes
                FROM {TABLE_NAME}
                WHERE city IS NOT NULL AND TRIM(city) <> ''
                GROUP BY city
                ORDER BY total_mortes DESC;
            """
            df = run_query(sql)
            self.show_df(df)

            if not df.empty:
                plt.figure(figsize=(14,7))
                plt.bar(df['city'].head(20), df['total_mortes'].head(20))
                plt.xticks(rotation=45, ha='right')
                plt.ylabel("Total de Mortes")
                plt.xlabel("Cidade")
                plt.title("Top 20 cidades por mortes")
                plt.tight_layout()
                plt.show()
        except Exception as e:
            self.log_message("Erro: " + str(e))

    # 2) População antes/depois
    def show_pop_before_after(self):
        try:
            sql = f"""
                SELECT city,
                       MAX(estimated_population) AS populacao_atual,
                       MAX(estimated_population) - MAX(last_available_deaths) AS populacao_ajustada,
                       MAX(last_available_deaths) AS total_mortes
                FROM {TABLE_NAME}
                WHERE city IS NOT NULL AND TRIM(city) <> ''
                GROUP BY city
                ORDER BY city;
            """
            df = run_query(sql)
            self.show_df(df)

            if not df.empty:
                top = df.head(20)
                x = range(len(top['city']))

                plt.figure(figsize=(14,7))
                plt.bar(x, top['populacao_atual'], label="População Atual")
                plt.bar(x, top['populacao_ajustada'], label="População Ajustada")
                plt.bar(x, top['total_mortes'], label="Mortes")
                plt.xticks(x, top['city'], rotation=45, ha='right')
                plt.ylabel("População / Mortes")
                plt.xlabel("Cidade")
                plt.title("População antes e depois dos casos")
                plt.legend()
                plt.tight_layout()
                plt.show()
        except Exception as e:
            self.log_message("Erro: " + str(e))

    # 3) Top 10 cidades + gráfico
    def show_top10_and_plot(self):
        try:
            sql = f"""
                SELECT city, MAX(last_available_deaths) AS total_mortes
                FROM {TABLE_NAME}
                WHERE city IS NOT NULL AND TRIM(city) <> ''
                GROUP BY city
                ORDER BY total_mortes DESC
                LIMIT 10;
            """
            df = run_query(sql)
            self.show_df(df)

            if not df.empty:
                plt.figure(figsize=(12,7))
                plt.bar(df['city'], df['total_mortes'])
                plt.xticks(rotation=45, ha='right')
                plt.ylabel("Total de Mortes")
                plt.xlabel("Cidade")
                plt.title("Top 10 cidades por mortes")
                plt.tight_layout()
                plt.show()
        except Exception as e:
            self.log_message("Erro: " + str(e))

    # 4) Maior cidade + mortes
    def show_maior_cidade(self):
        try:
            sql = f"""
                SELECT city, MAX(estimated_population) AS estimated_population, MAX(last_available_deaths) AS total_mortes
                FROM {TABLE_NAME}
                WHERE city IS NOT NULL AND TRIM(city) <> ''
                GROUP BY city
                ORDER BY estimated_population DESC
                LIMIT 1;
            """
            df = run_query(sql)
            self.show_df(df)
        except Exception as e:
            self.log_message("Erro: " + str(e))

    # 5) Menor cidade + mortes
    def show_menor_cidade(self):
        try:
            sql = f"""
                SELECT city, estimated_population, total_mortes
                FROM (
                    SELECT city,
                           MAX(estimated_population) AS estimated_population,
                           MAX(last_available_deaths) AS total_mortes
                    FROM {TABLE_NAME}
                    WHERE estimated_population IS NOT NULL AND TRIM(city) <> ''
                    GROUP BY city
                ) AS t
                ORDER BY estimated_population ASC
                LIMIT 1;
            """
            df = run_query(sql)
            self.show_df(df)
        except Exception as e:
            self.log_message("Erro: " + str(e))


if __name__ == "__main__":
    app = QtWidgets.QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())
