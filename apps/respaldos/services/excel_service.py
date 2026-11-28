from io import BytesIO

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter


def generar_excel(datos):

    wb = Workbook()

    resumen = wb.active
    resumen.title = 'Resumen'

    usuario = datos['usuario']
    r = datos['resumen']

    resumen.append(['REPORTE DE RESPALDO DE ASISTENCIAS'])
    resumen.append(['Trabajador', usuario['nombre']])
    resumen.append(['DNI', usuario['dni']])
    resumen.append(['Correo', usuario['correo']])
    resumen.append(['Rol', usuario['rol']])
    resumen.append([])
    resumen.append(['Indicador', 'Total'])

    indicadores = [
        ('Marcaciones', r['total_asistencias']),
        ('Entradas', r['entradas']),
        ('Salidas', r['salidas']),
        ('Días trabajados', r['dias_trabajados']),
        ('Horas trabajadas', r['total_horas']),
        ('Jornadas incompletas', r['jornadas_incompletas']),
        ('Huellas registradas', r['total_huellas'])
    ]

    for fila in indicadores:
        resumen.append(list(fila))

    ws = wb.create_sheet('Marcaciones')

    ws.append([
        'ID',
        'Fecha y hora',
        'Tipo',
        'Estado',
        'Confianza',
        'Sensor',
        'Mano',
        'Dedo'
    ])

    for m in datos['marcaciones']:

        ws.append([
            m['id'],
            m['fecha_hora'].replace(tzinfo=None),
            m['tipo'],
            m['estado'],
            m['confianza'],
            m['sensor'],
            m['mano'],
            m['dedo']
        ])

    ws = wb.create_sheet('Jornadas')

    ws.append([
        'Fecha',
        'Entrada',
        'Salida',
        'Horas',
        'Estado'
    ])

    for j in datos['jornadas']:

        ws.append([
            j['fecha'],
            j['entrada'].replace(tzinfo=None) if j['entrada'] else None,
            j['salida'].replace(tzinfo=None) if j['salida'] else None,
            j['horas'],
            j['estado']
        ])

    ws = wb.create_sheet('Horarios')

    ws.append([
        'Horario',
        'Entrada',
        'Salida',
        'Tolerancia',
        'Fecha inicio',
        'Fecha fin',
        'Días'
    ])

    for h in datos['horarios']:

        ws.append([
            h['nombre'],
            str(h['hora_entrada']),
            str(h['hora_salida']),
            h['tolerancia'],
            h['fecha_inicio'],
            h['fecha_fin'],
            ', '.join(map(str, h['dias']))
        ])

    # Aplicar formato a las hojas de detalle.
    for hoja in wb.worksheets:

        for celda in hoja[1]:

            celda.font = Font(
                bold=True,
                color='FFFFFF'
            )

            celda.fill = PatternFill(
                'solid',
                fgColor='263B5A'
            )

            celda.alignment = Alignment(
                horizontal='center'
            )

        hoja.freeze_panes = 'A2'

        for columna in hoja.columns:

            letra = get_column_letter(columna[0].column)

            ancho = max(
                len(str(c.value)) if c.value is not None else 0
                for c in columna
            )

            hoja.column_dimensions[letra].width = min(
                ancho + 3,
                40
            )

    buffer = BytesIO()

    wb.save(buffer)

    buffer.seek(0)

    return buffer