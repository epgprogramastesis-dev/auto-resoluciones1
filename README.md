# Generador de resoluciones académicas

Aplicación de escritorio para generar cuatro resoluciones DOCX por expediente de maestría o segunda especialidad. No requiere Microsoft Word.

## Instalación en Windows con VS Code

Abra esta carpeta en VS Code y, en PowerShell, ejecute:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
python app.py
```

Si PowerShell impide activar el entorno, ejecute una vez en esa terminal:

```powershell
Set-ExecutionPolicy -Scope Process Bypass
```

## Uso

1. Seleccione uno de los Excel de `datos`. La modalidad se detecta por el nombre.
2. Confirme la carpeta `plantillas` y elija la carpeta de salida.
3. Seleccione expedientes (Ctrl o Mayús para varios) y pulse **Validar**.
4. Pulse **Generar seleccionados** o **Generar todos**.

Cada expediente se guarda en `salida/<expediente_id>/` con cuatro DOCX. El archivo `salida/reporte_generacion.csv` registra éxitos y errores. Los archivos originales nunca se modifican.

Si ya existe un DOCX con el mismo nombre, se copia primero a `salida/_respaldos/<marca_de_tiempo>/`; el documento nuevo solo sustituye al anterior después de renderizarse y validarse correctamente.

## Pruebas

```powershell
pytest -q
```

Las pruebas generan sus propios Excel y DOCX temporales; no dependen de documentos institucionales.

## Crear un ejecutable

Desde el entorno virtual:

```powershell
pyinstaller --noconfirm --clean --windowed --name GeneradorResoluciones --add-data "plantillas;plantillas" --add-data "datos;datos" app.py
```

El ejecutable quedará en `dist\GeneradorResoluciones\GeneradorResoluciones.exe`. Para distribución interna conviene entregar toda la carpeta `dist\GeneradorResoluciones`.

## Reglas de datos

- La hoja leída siempre es `datos_resoluciones`; `LEEME` se ignora.
- `cantidad_autores` admite 1, 2 o 3. Los nombres obligatorios faltantes impiden generar.
- Los autores adicionales se ignoran con advertencia.
- La lista activa de uno, dos o tres autores se inserta con la forma `A`, `A y B` o `A, B y C`; los marcadores opcionales sobrantes de las plantillas quedan vacíos.
- La gramática se recalcula en Python y los tratamientos se normalizan a un punto final.
- Antes y después del renderizado se comprueba que no haya marcadores sin resolver.
