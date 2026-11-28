from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import landscape, A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle
)


def generar_pdf(datos):

    buffer = BytesIO()

    documento = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=12 * mm,
        leftMargin=12 * mm,
        topMargin=14 * mm,
        bottomMargin=14 * mm
    )

    estilos = getSampleStyleSheet()

    elementos = []

    usuario = datos['usuario']
    resumen = datos['resumen']

    elementos.append(
        Paragraph(
            'REPORTE DE RESPALDO DE ASISTENCIAS',
            estilos['Title']
        )
    )

    elementos.append(Spacer(1, 8 * mm))

    elementos.append(
        Paragraph(
            f"<b>Trabajador:</b> {usuario['nombre']} "
            f"&nbsp;&nbsp; <b>DNI:</b> {usuario['dni']}",
            estilos['Normal']
        )
    )

    elementos.append(Spacer(1, 5 * mm))

    tabla_resumen = [
        ['Marcaciones', 'Entradas', 'Salidas', 'Días completos', 'Total horas'],
        [
            resumen['total_asistencias'],
            resumen['entradas'],
            resumen['salidas'],
            resumen['dias_trabajados'],
            resumen['total_horas']
        ]
    ]

    tabla = Table(tabla_resumen)

    tabla.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#263B5A')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 0.5, colors.grey),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('PADDING', (0, 0), (-1, -1), 8)
    ]))

    elementos.append(tabla)
    elementos.append(Spacer(1, 8 * mm))

    elementos.append(
        Paragraph('DETALLE DE MARCACIONES', estilos['Heading2'])
    )

    filas = [[
        'Fecha y hora',
        'Tipo',
        'Estado',
        'Confianza',
        'Sensor',
        'Dedo'
    ]]

    for m in datos['marcaciones']:

        filas.append([
            m['fecha_hora'].strftime('%d/%m/%Y %H:%M:%S'),
            m['tipo'],
            m['estado'],
            f"{m['confianza']}%",
            m['sensor'],
            f"{m['mano']} - {m['dedo']}"
        ])

    tabla = Table(filas, repeatRows=1)

    tabla.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#263B5A')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 0.4, colors.grey),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('PADDING', (0, 0), (-1, -1), 6)
    ]))

    elementos.append(tabla)

    elementos.append(Spacer(1, 8 * mm))

    elementos.append(
        Paragraph('RESUMEN DE JORNADAS', estilos['Heading2'])
    )

    filas = [['Fecha', 'Entrada', 'Salida', 'Horas', 'Estado']]

    for j in datos['jornadas']:

        filas.append([
            j['fecha'].strftime('%d/%m/%Y'),
            j['entrada'].strftime('%H:%M:%S') if j['entrada'] else '-',
            j['salida'].strftime('%H:%M:%S') if j['salida'] else '-',
            j['horas'] if j['horas'] is not None else '-',
            j['estado']
        ])

    tabla = Table(filas, repeatRows=1)

    tabla.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#263B5A')),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('GRID', (0, 0), (-1, -1), 0.4, colors.grey),
        ('PADDING', (0, 0), (-1, -1), 6)
    ]))

    elementos.append(tabla)

    documento.build(elementos)

    buffer.seek(0)

    return buffer