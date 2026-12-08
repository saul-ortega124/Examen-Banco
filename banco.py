import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import re
from datetime import datetime
from decimal import Decimal


# =========================================================
# EXCEPCIONES DEL BANCO (mensajes listos para el usuario)
# =========================================================
class ErrorBancario(Exception):
    pass


# =========================================================
# ACCESO A DATOS (único que conoce SQLite)
# El dinero se guarda en centavos (enteros) para no perder precisión
# =========================================================
class BaseDatos:

    def __init__(self, archivo="banco.db"):
        self.conexion = sqlite3.connect(archivo)
        self.conexion.execute("PRAGMA foreign_keys = ON")
        self.crear_tablas()

    def crear_tablas(self):
        self.conexion.executescript("""
            CREATE TABLE IF NOT EXISTS cuentas(
                numero TEXT PRIMARY KEY,
                titular TEXT NOT NULL,
                saldo INTEGER NOT NULL DEFAULT 0 CHECK (saldo >= 0),
                fecha_apertura TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS movimientos(
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                numero_cuenta TEXT NOT NULL REFERENCES cuentas(numero),
                tipo TEXT NOT NULL CHECK (tipo IN ('DEPOSITO','RETIRO')),
                importe INTEGER NOT NULL CHECK (importe > 0),
                fecha TEXT NOT NULL,
                saldo_resultante INTEGER NOT NULL
            );
        """)
        self.conexion.commit()

    def insertar_cuenta(self, numero, titular):
        fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with self.conexion:
            self.conexion.execute(
                "INSERT INTO cuentas (numero, titular, saldo, fecha_apertura) "
                "VALUES (?, ?, 0, ?)", (numero, titular, fecha))

    def ultimo_numero(self):
        fila = self.conexion.execute(
            "SELECT MAX(CAST(numero AS INTEGER)) FROM cuentas "
            "WHERE length(numero) <= 4").fetchone()  # ignora números largos de versiones anteriores
        return fila[0] or 0

    def obtener_cuenta(self, numero):
        return self.conexion.execute(
            "SELECT numero, titular, saldo FROM cuentas WHERE numero = ?",
            (numero,)).fetchone()

    def buscar_cuentas(self, texto):
        patron = f"%{texto}%"
        return self.conexion.execute(
            "SELECT numero, titular, saldo FROM cuentas "
            "WHERE numero LIKE ? OR titular LIKE ? ORDER BY titular",
            (patron, patron)).fetchall()

    def registrar_movimiento(self, numero, tipo, centavos):
        """Actualiza el saldo y guarda el movimiento en UNA sola transacción.
        Si algo falla se hace rollback: saldo e historial quedan intactos."""
        fecha = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        cur = self.conexion.cursor()
        try:
            cur.execute("BEGIN IMMEDIATE")
            fila = cur.execute("SELECT saldo FROM cuentas WHERE numero = ?",
                               (numero,)).fetchone()
            if fila is None:
                raise ErrorBancario("La cuenta indicada no existe.")
            nuevo = fila[0] + centavos if tipo == "DEPOSITO" else fila[0] - centavos
            if nuevo < 0:
                raise ErrorBancario(
                    f"Saldo insuficiente. Saldo disponible: ${fila[0] / 100:,.2f}")
            cur.execute("UPDATE cuentas SET saldo = ? WHERE numero = ?",
                        (nuevo, numero))
            cur.execute(
                "INSERT INTO movimientos (numero_cuenta, tipo, importe, fecha, "
                "saldo_resultante) VALUES (?, ?, ?, ?, ?)",
                (numero, tipo, centavos, fecha, nuevo))
            self.conexion.commit()
            return nuevo
        except Exception:
            self.conexion.rollback()
            raise

    def historial(self, numero):
        return self.conexion.execute(
            "SELECT fecha, tipo, importe, saldo_resultante FROM movimientos "
            "WHERE numero_cuenta = ? ORDER BY id DESC", (numero,)).fetchall()

    def cerrar(self):
        self.conexion.close()


# =========================================================
# REGLAS BANCARIAS (validaciones y operaciones)
# =========================================================
class Banco:

    def __init__(self, base_datos):
        self.bd = base_datos

    def validar_titular(self, nombre):
        nombre = " ".join(nombre.split())
        if not re.fullmatch(r"[^\W\d_]+(?:[ .'\-]+[^\W\d_]+)*\.?", nombre):
            raise ErrorBancario("El nombre solo puede contener letras y espacios.")
        if len(nombre.split(" ")) < 2:
            raise ErrorBancario(
                "Escriba el nombre completo del titular (nombre y apellido).")
        return nombre

    def validar_importe(self, texto):
        """Devuelve el importe en centavos. Acepta 1000, 350.50, $1,000.00"""
        texto = texto.strip().lstrip("$").strip()
        if not re.fullmatch(r"(\d+|\d{1,3}(,\d{3})+)(\.\d{1,2})?", texto):
            raise ErrorBancario(
                "Importe inválido. Use un número positivo con hasta dos decimales.")
        valor = Decimal(texto.replace(",", ""))
        if valor <= 0:
            raise ErrorBancario("El importe debe ser mayor que $0.00.")
        return int(valor * 100)

    def abrir_cuenta(self, titular):
        nombre = self.validar_titular(titular)
        for _ in range(20):
            numero = f"{self.bd.ultimo_numero() + 1:04d}"  # 0001, 0002, ...
            try:
                self.bd.insertar_cuenta(numero, nombre)
                return numero, nombre
            except sqlite3.IntegrityError:
                continue  # número ocupado: se intenta con el siguiente
        raise ErrorBancario("No se pudo generar un número de cuenta único.")

    def obtener_cuenta(self, numero):
        numero = numero.strip()
        if numero == "":
            raise ErrorBancario("Indique el número de cuenta.")
        cuenta = self.bd.obtener_cuenta(numero)
        if cuenta is None:
            raise ErrorBancario("La cuenta indicada no existe.")
        return cuenta

    def depositar(self, numero, importe):
        return self.bd.registrar_movimiento(
            self.obtener_cuenta(numero)[0], "DEPOSITO", self.validar_importe(importe))

    def retirar(self, numero, importe):
        return self.bd.registrar_movimiento(
            self.obtener_cuenta(numero)[0], "RETIRO", self.validar_importe(importe))


# =========================================================
# INTERFAZ
# =========================================================
def dinero(centavos):
    return f"${centavos / 100:,.2f}"


def fecha_visible(fecha_iso):
    return datetime.strptime(fecha_iso, "%Y-%m-%d %H:%M:%S").strftime("%d/%m/%Y %H:%M")


class BancoApp:

    def __init__(self, ventana):
        self.ventana = ventana
        self.ventana.title("Sistema Bancario")
        self.ventana.geometry("1000x620")
        self.ventana.config(bg="#E3F2FD")

        self.bd = BaseDatos()
        self.banco = Banco(self.bd)

        # -----------------------------
        # TÍTULO
        # -----------------------------
        titulo = tk.Label(
            self.ventana,
            text="SISTEMA BANCARIO",
            font=("Arial", 20, "bold"),
            bg="#E1F5FE",
            fg="#000000"
        )
        titulo.pack(pady=15)

        # -----------------------------
        # FRAME DE DATOS
        # -----------------------------
        frame_datos = tk.Frame(self.ventana, bg="#BBDEFB")
        frame_datos.pack(pady=10)

        # Titular
        tk.Label(frame_datos, text="Titular:", bg="#BBDEFB",
                 font=("Arial", 11)).grid(row=0, column=0, padx=10, pady=8, sticky="e")
        self.txt_titular = tk.Entry(frame_datos, width=35)
        self.txt_titular.grid(row=0, column=1, padx=10)

        # Número de cuenta
        tk.Label(frame_datos, text="No. de cuenta:", bg="#BBDEFB",
                 font=("Arial", 11)).grid(row=0, column=2, padx=10, pady=8, sticky="e")
        self.txt_numero = tk.Entry(frame_datos, width=35)
        self.txt_numero.grid(row=0, column=3, padx=10)

        # Importe
        tk.Label(frame_datos, text="Importe ($):", bg="#BBDEFB",
                 font=("Arial", 11)).grid(row=1, column=0, padx=10, pady=8, sticky="e")
        self.txt_importe = tk.Entry(frame_datos, width=35)
        self.txt_importe.grid(row=1, column=1, padx=10)

        # Saldo
        tk.Label(frame_datos, text="Saldo:", bg="#BBDEFB",
                 font=("Arial", 11)).grid(row=1, column=2, padx=10, pady=8, sticky="e")
        self.lbl_saldo = tk.Label(frame_datos, text="—", bg="#BBDEFB",
                                  font=("Arial", 14, "bold"))
        self.lbl_saldo.grid(row=1, column=3, padx=10, sticky="w")

        # -----------------------------
        # FRAME DE BOTONES
        # -----------------------------
        frame_botones = tk.Frame(self.ventana, bg="#BBDEFB")
        frame_botones.pack(pady=15)

        tk.Button(frame_botones, text="Abrir cuenta", width=12, bg="#70AD47",
                  fg="white", command=self.abrir_cuenta).grid(row=0, column=0, padx=5)

        tk.Button(frame_botones, text="Buscar", width=12, bg="#ED7D31",
                  fg="white", command=self.consultar).grid(row=0, column=1, padx=5)

        tk.Button(frame_botones, text="Depositar", width=12, bg="#5B9BD5",
                  fg="white", command=self.depositar).grid(row=0, column=2, padx=5)

        tk.Button(frame_botones, text="Retirar", width=12, bg="#C00000",
                  fg="white", command=self.retirar).grid(row=0, column=3, padx=5)

        tk.Button(frame_botones, text="Limpiar", width=12, bg="#A5A5A5",
                  fg="white", command=self.limpiar).grid(row=0, column=4, padx=5)

        tk.Button(frame_botones, text="Salir", width=12, bg="#7030A0",
                  fg="white", command=self.salir).grid(row=0, column=5, padx=5)

        # -----------------------------
        # DATAGRID - HISTORIAL
        # -----------------------------
        frame_tabla = tk.Frame(self.ventana)
        frame_tabla.pack(pady=10, padx=20, fill="both", expand=True)

        self.tabla = ttk.Treeview(
            frame_tabla,
            columns=("fecha", "tipo", "importe", "saldo"),
            show="headings"
        )

        self.tabla.heading("fecha", text="Fecha y hora")
        self.tabla.heading("tipo", text="Operación")
        self.tabla.heading("importe", text="Importe")
        self.tabla.heading("saldo", text="Saldo resultante")

        self.tabla.column("fecha", width=200)
        self.tabla.column("tipo", width=150)
        self.tabla.column("importe", width=150, anchor="e")
        self.tabla.column("saldo", width=150, anchor="e")

        scroll = ttk.Scrollbar(frame_tabla, orient="vertical",
                               command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")

        self.tabla.pack(fill="both", expand=True)

    # =====================================================
    # ABRIR CUENTA
    # =====================================================
    def abrir_cuenta(self):

        try:
            numero, titular = self.banco.abrir_cuenta(self.txt_titular.get())
        except ErrorBancario as e:
            messagebox.showwarning("Advertencia", str(e))
            return

        messagebox.showinfo(
            "Cuenta abierta",
            f"Titular: {titular}\nNúmero de cuenta: {numero}\nSaldo inicial: $0.00")

        self.txt_titular.delete(0, tk.END)
        self.txt_numero.delete(0, tk.END)
        self.txt_numero.insert(0, numero)
        self.consultar()

    # =====================================================
    # BUSCAR / CONSULTAR CUENTA
    # =====================================================
    def consultar(self):

        try:
            numero, titular, saldo = self.banco.obtener_cuenta(self.txt_numero.get())
        except ErrorBancario as e:
            self.lbl_saldo.config(text="—")
            self.llenar_historial([])
            messagebox.showwarning("Buscar", str(e))
            return

        self.txt_titular.delete(0, tk.END)
        self.txt_titular.insert(0, titular)
        self.lbl_saldo.config(text=dinero(saldo))
        self.llenar_historial(self.bd.historial(numero))

    # =====================================================
    # DEPOSITAR Y RETIRAR
    # =====================================================
    def depositar(self):
        self.operar(self.banco.depositar, "Depósito")

    def retirar(self):
        self.operar(self.banco.retirar, "Retiro")

    def operar(self, accion, nombre):

        try:
            accion(self.txt_numero.get(), self.txt_importe.get())
        except ErrorBancario as e:
            messagebox.showwarning("Operación rechazada", str(e))
            return

        messagebox.showinfo(nombre, f"{nombre} realizado correctamente")
        self.txt_importe.delete(0, tk.END)
        self.consultar()

    # =====================================================
    # HISTORIAL
    # =====================================================
    def llenar_historial(self, movimientos):

        for fila in self.tabla.get_children():
            self.tabla.delete(fila)

        for fecha, tipo, importe, saldo in movimientos:
            self.tabla.insert("", tk.END, values=(
                fecha_visible(fecha),
                "Depósito" if tipo == "DEPOSITO" else "Retiro",
                dinero(importe), dinero(saldo)))

    # =====================================================
    # LIMPIAR
    # =====================================================
    def limpiar(self):

        self.txt_titular.delete(0, tk.END)
        self.txt_numero.delete(0, tk.END)
        self.txt_importe.delete(0, tk.END)
        self.lbl_saldo.config(text="—")
        self.llenar_historial([])

    # =====================================================
    # SALIR
    # =====================================================
    def salir(self):

        respuesta = messagebox.askyesno("Salir", "¿Desea salir del programa?")

        if respuesta:
            self.bd.cerrar()
            self.ventana.destroy()


# PROGRAMA PRINCIPAL
if __name__ == "__main__":
    ventana = tk.Tk()
    aplicacion = BancoApp(ventana)
    ventana.mainloop()
