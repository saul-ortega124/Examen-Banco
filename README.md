# Sistema bancario de escritorio

Aplicación de escritorio en **Python + Tkinter + SQLite** para abrir cuentas, depositar, retirar y consultar saldo e historial. Usa datos ficticios. Examen práctico final.

## Archivos

| Archivo | Contenido |
|---|---|
| `banco.py` | Programa completo (se ejecuta con `python banco.py`) |
| `schema.sql` | Estructura de la base de datos (la app también la crea sola) |
| `Guia_Manual_y_Pruebas_Sistema_Bancario.docx` | Guía de instalación, manual de usuario y evidencia de pruebas |

## Diseño orientado a objetos (en `banco.py`)

| Clase | Responsabilidad |
|---|---|
| `BaseDatos` | Único que usa SQLite. Consultas parametrizadas. `registrar_movimiento` guarda saldo y movimiento en **una sola transacción** (rollback si algo falla). |
| `Banco` | Reglas bancarias: valida titular e importes, genera el número de cuenta y encapsula `abrir_cuenta`, `depositar`, `retirar`, `obtener_cuenta`. |
| `BancoApp` | Interfaz Tkinter: formularios, botones, saldo e historial. No contiene SQL ni reglas. |
| `ErrorBancario` | Excepción con mensajes claros para el usuario. |

Flujo: `BancoApp` → `Banco` → `BaseDatos` → SQLite. Los errores suben en sentido contrario y la ventana los muestra.

Decisiones: el dinero se guarda en **centavos enteros** (sin errores de punto flotante); la base tiene restricciones `CHECK` (saldo ≥ 0, importe > 0) y llave foránea como segunda defensa.

## Ejecutar

Requiere Python 3.9 o superior con Tkinter. No necesita instalar paquetes.

```
python banco.py
```

Al abrir el programa se crea `banco.db` automáticamente. El detalle de instalación está en el documento Word.
