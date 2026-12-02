from io import BytesIO
from datetime import datetime, date

from django.utils import timezone

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

NARANJA = 'F2690D'
AZUL = '111111'
GRIS_FONDO = 'F4F6F9'
GRIS_BORDE = 'D9E1EC'

def _fecha_excel(valor):
    if isinstance(valor, datetime) and timezone.is_aware(valor):
        return timezone.localtime(valor).replace(tzinfo=None)
    return valor

def _redondear_horas(valor):
    if isinstance(valor, (int, float)):
        return int(round(valor))
    return valor
 
 
def _estadisticas(datos):
    resumen = datos.get('resumen', {})
    puntual = 0
    tardanza = 0
    faltas = 0

    for marcacion in datos.get('marcaciones', []):
        estado = str(marcacion.get('estado') or '').upper().strip()
        tipo = str(marcacion.get('tipo') or '').upper().strip()

        if estado == 'FALTA' or tipo == 'FALTA':
            faltas += 1
        elif tipo != 'SALIDA' and estado == 'PUNTUAL':
            puntual += 1
        elif tipo != 'SALIDA' and estado == 'TARDANZA':
            tardanza += 1

    return {
        'dias_trabajados': resumen.get('dias_trabajados', 0),
        'total_horas': resumen.get('total_horas', 0),
        'puntuales': resumen.get('total_puntuales', puntual),
        'tardanzas': resumen.get('total_tardanzas', tardanza),
        'faltas': resumen.get('total_faltas', faltas),
    }

def _aplicar_borde(celda, color=GRIS_BORDE):
    lado = Side(border_style='thin', color=color)
    celda.border = Border(left=lado, right=lado, top=lado, bottom=lado)

def _ajustar_columnas(hoja):
    for col_idx in range(1, hoja.max_column + 1):
        letra = get_column_letter(col_idx)
        ancho_max = 12
        for row_idx in range(3, hoja.max_row + 1):  # Ignora el título principal combinado
            valor = hoja.cell(row=row_idx, column=col_idx).value
            if valor is not None:
                ancho_max = max(ancho_max, len(str(valor)))
        hoja.column_dimensions[letra].width = min(ancho_max + 5, 38)

def generar_excel(datos):
    wb = Workbook()
    ws = wb.active
    ws.title = 'Control de Asistencia'
    ws.sheet_view.showGridLines = True  # mantiene las líneas guía para mayor legibilidad

    usuario = datos.get('usuario', {})
    jornadas = datos.get('jornadas', [])
    estadisticas = _estadisticas(datos)
    
    ws.merge_cells('A1:E1')
    ws['A1'] = 'INFORME DE ASISTENCIA DEL TRABAJADOR'
    ws['A1'].font = Font(name='Calibri', bold=True, size=14, color='FFFFFF')
    ws['A1'].fill = PatternFill('solid', fgColor=NARANJA)
    ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
    ws.row_dimensions[1].height = 34

    # DATOS DEL TRABAJADOR 
    ws['A3'] = 'INFORMACIÓN DEL TRABAJADOR'
    ws['A3'].font = Font(name='Calibri', bold=True, size=11, color=AZUL)

    ws['D3'] = 'RESUMEN GENERAL'
    ws['D3'].font = Font(name='Calibri', bold=True, size=11, color=AZUL)
    ws.row_dimensions[3].height = 22

    informacion = [
        ('Nombre completo', usuario.get('nombre_completo') or '-'),
        ('DNI', usuario.get('dni') or '-'),
        ('Correo', usuario.get('correo') or '-'),
        ('Teléfono', usuario.get('telefono') or '-'),
        ('Rol', usuario.get('rol') or '-'),
    ]

    indicadores = [
        ('Días trabajados', estadisticas['dias_trabajados']),
        ('Horas trabajadas', estadisticas['total_horas']),
        ('Llegadas puntuales', estadisticas['puntuales']),
        ('Llegadas tardías', estadisticas['tardanzas']),
        ('Faltas', estadisticas['faltas']),
    ]

    for idx in range(5):
        fila = 4 + idx
        ws.row_dimensions[fila].height = 20

        # Datos del trabajador columnas A y B
        etiqueta_u, valor_u = informacion[idx]
        c_etiq_u = ws.cell(row=fila, column=1, value=etiqueta_u)
        c_val_u = ws.cell(row=fila, column=2, value=valor_u)

        c_etiq_u.font = Font(name='Calibri', bold=True, color=AZUL)
        c_etiq_u.fill = PatternFill('solid', fgColor=GRIS_FONDO)
        c_val_u.alignment = Alignment(horizontal='left', vertical='center')
        _aplicar_borde(c_etiq_u)
        _aplicar_borde(c_val_u)

        # Resumen numérico columna D y E 
        etiqueta_r, valor_r = indicadores[idx]
        c_etiq_r = ws.cell(row=fila, column=4, value=etiqueta_r)
        c_val_r = ws.cell(row=fila, column=5, value=valor_r)

        c_etiq_r.font = Font(name='Calibri', bold=True, color=AZUL)
        c_etiq_r.fill = PatternFill('solid', fgColor=GRIS_FONDO)
        c_val_r.alignment = Alignment(horizontal='center', vertical='center')
        if etiqueta_r == 'Horas trabajadas':
            c_val_r.number_format = '0'
        _aplicar_borde(c_etiq_r)
        _aplicar_borde(c_val_r)

    # DETALLE DE ASISTENCIAS a partir de la fila 10 
    fila_titulo_detalle = 10
    ws.cell(row=fila_titulo_detalle, column=1, value='REGISTRO DETALLADO DE JORNADAS')
    ws.cell(row=fila_titulo_detalle, column=1).font = Font(
        name='Calibri', bold=True, size=11, color=AZUL
    )
    ws.row_dimensions[fila_titulo_detalle].height = 22

    fila_header = 11
    encabezados = [
        'Fecha',
        'Hora de entrada',
        'Hora de salida',
        'Horas trabajadas',
        'Estado',
    ]

    for col_idx, texto in enumerate(encabezados, start=1):
        celda = ws.cell(row=fila_header, column=col_idx, value=texto)
        celda.font = Font(name='Calibri', bold=True, color='FFFFFF')
        celda.fill = PatternFill('solid', fgColor=NARANJA)
        celda.alignment = Alignment(horizontal='center', vertical='center')
        _aplicar_borde(celda, color=AZUL)

    ws.row_dimensions[fila_header].height = 25

    # Filas de jornadas con cebra suave 
    fill_par = PatternFill('solid', fgColor=GRIS_FONDO)

    for i, jornada in enumerate(jornadas):
        fila_actual = fila_header + 1 + i
        ws.row_dimensions[fila_actual].height = 20

        fecha_val = _fecha_excel(jornada.get('fecha'))
        entrada_val = _fecha_excel(jornada.get('entrada'))
        salida_val = _fecha_excel(jornada.get('salida'))
        horas_val = _redondear_horas(jornada.get('horas'))
        estado_val = jornada.get('estado') or '-'

        valores = [fecha_val, entrada_val, salida_val, horas_val, estado_val]

        for col_idx, val in enumerate(valores, start=1):
            celda = ws.cell(row=fila_actual, column=col_idx, value=val)
            celda.font = Font(name='Calibri', size=10)
            celda.alignment = Alignment(horizontal='center', vertical='center')
            _aplicar_borde(celda)

            if i % 2 == 1:
                celda.fill = fill_par

            # Formatos seguros según el tipo de dato
            if col_idx == 1 and isinstance(val, (datetime, date)):
                celda.number_format = 'dd/mm/yyyy'
            elif col_idx in (2, 3) and isinstance(val, datetime):
                celda.number_format = 'HH:mm'
            elif col_idx == 4 and isinstance(val, (int, float)):
                celda.number_format = '0.00'

    # Si no hay registros deja una fila informativa limpia
    if not jornadas:
        fila_vacia = fila_header + 1
        ws.merge_cells(start_row=fila_vacia, start_column=1, end_row=fila_vacia, end_column=5)
        celda_vacia = ws.cell(row=fila_vacia, column=1, value='Sin registros de asistencia en este periodo')
        celda_vacia.alignment = Alignment(horizontal='center', vertical='center')
        celda_vacia.font = Font(italic=True, color='666666')

    # Filtro nativo simple (compatible sin conflictuar con Table)
    if jornadas:
        ws.auto_filter.ref = f'A{fila_header}:E{ws.max_row}'

    # Ajuste final de anchos
    _ajustar_columnas(ws)
    ws.column_dimensions['C'].width = max(ws.column_dimensions['C'].width, 16)

    buffer = BytesIO()
    wb.save(buffer)
    buffer.seek(0)

    return buffer
