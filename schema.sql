-- Inicialización de la base de datos (banco.py también la crea automáticamente).
-- Uso opcional: sqlite3 banco.db < schema.sql
-- Los importes y saldos se guardan en CENTAVOS (enteros).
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
