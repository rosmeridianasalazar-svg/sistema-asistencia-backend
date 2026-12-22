from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from django.conf import settings
from django.utils import timezone
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Image,
    Table,
    TableStyle,
    HRFlowable,
)

EMPRESAS = {
    'NEXOS_TIENDAS': {
        'nombre': 'Nexos Tiendas S.A.C.',
        'ruc': '20447797144',
        'telefono': '51 323837',
        'celular': '51 323837',
        'direccion': 'Jr. Ayaviri 741 Urb. San José',
        'web': 'https://nexostiendas.com',
    },
    'GRUPO_NEXOS': {
        'nombre': 'Grupo Nexos Tiendas E.I.R.L.',
        'ruc': '20448823700',
        'telefono': '51 323837',
        'celular': '51 323837',
        'direccion': 'Jr. Ayaviri 741 Urb. San José',
        'web': 'https://nexostiendas.com',
    },
}


def fecha_espanol(fecha, cero_izquierda=False):
    meses = [
        'enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
        'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre',
    ]
    dia = f'{fecha.day:02d}' if cero_izquierda else f'{fecha.day}'
    conector = 'de' if cero_izquierda else 'del'
    return f'{dia} de {meses[fecha.month - 1]} {conector} {fecha.year}'


def obtener_estilos_base():
    estilos = getSampleStyleSheet()
    return {
        'titulo': ParagraphStyle(
            'Titulo', parent=estilos['Title'], fontName='Helvetica-Bold',
            fontSize=13, alignment=TA_CENTER, spaceBefore=15, spaceAfter=22,
        ),
        'cuerpo': ParagraphStyle(
            'Cuerpo', parent=estilos['Normal'], fontName='Helvetica',
            fontSize=10.5, leading=16, alignment=TA_JUSTIFY,
            firstLineIndent=30, spaceAfter=12,
        ),
        'estilo_fecha': ParagraphStyle(
            'EstiloFecha', parent=estilos['Normal'], fontName='Helvetica',
            fontSize=10.5, leading=15,
        ),
        'normal_sangria': ParagraphStyle(
            'NormalSangria', parent=estilos['Normal'], fontName='Helvetica',
            fontSize=10.5, leading=16, leftIndent=30,
        ),
        'firma': ParagraphStyle(
            'Firma', parent=estilos['Normal'], fontSize=9.5, alignment=TA_CENTER,
        ),
    }


def crear_plantilla_nexos(empresa):
    def dibujar_plantilla_nexos(canvas, doc):
        canvas.saveState()
        ancho, alto = A4
        color_naranja = colors.HexColor('#E88B00')
        color_negro = colors.HexColor('#222222')
        color_borde = colors.HexColor('#D0D0D0')

        # Borde exterior
        canvas.setStrokeColor(color_borde)
        canvas.setLineWidth(0.6)
        canvas.rect(0.8 * cm, 0.8 * cm, ancho - 1.6 * cm, alto - 1.6 * cm)

        # Gráfico inferior derecho
        cx, cy = ancho - 0.8 * cm, 0.8 * cm
        for radio, color in [(2.3, color_negro), (1.5, colors.white), (0.9, color_negro)]:
            canvas.setFillColor(color)
            p = canvas.beginPath()
            p.moveTo(cx, cy)
            p.arcTo(cx - radio * cm, cy - radio * cm, cx + radio * cm, cy + radio * cm, 90, 90)
            p.close()
            canvas.drawPath(p, fill=1, stroke=0)

        canvas.setStrokeColor(color_naranja)
        canvas.setFillColor(color_naranja)
        canvas.setLineWidth(2.8)
        nodos = [
            ((ancho - 2.3 * cm, 2.5 * cm), (ancho - 4.3 * cm, 3.6 * cm), 6),
            ((ancho - 1.8 * cm, 2.8 * cm), (ancho - 3.6 * cm, 5.2 * cm), 7),
            ((ancho - 1.2 * cm, 3.0 * cm), (ancho - 2.3 * cm, 6.2 * cm), 8),
            ((ancho - 0.9 * cm, 3.1 * cm), (ancho - 1.3 * cm, 5.4 * cm), 6.5),
        ]
        for (x1, y1), (x2, y2), radio in nodos:
            canvas.line(x1, y1, x2, y2)
            canvas.circle(x2, y2, radio, fill=1, stroke=0)

        # Barra bicolor inferior izquierda
        x_barra, y_base = 0.8 * cm, 1.2 * cm
        canvas.setFillColor(color_negro)
        canvas.rect(x_barra, y_base + 1.3 * cm, 0.25 * cm, 1.3 * cm, fill=1, stroke=0)
        canvas.setFillColor(color_naranja)
        canvas.rect(x_barra, y_base, 0.25 * cm, 1.3 * cm, fill=1, stroke=0)

        # Datos de contacto
        x_texto = 1.35 * cm
        canvas.setFont('Helvetica', 8.5)
        canvas.setFillColor(color_negro)
        canvas.drawString(x_texto, y_base + 2.15 * cm, f'Tel: {empresa["telefono"]}')
        canvas.drawString(x_texto, y_base + 1.65 * cm, f'Cel: {empresa["celular"]}')
        canvas.drawString(x_texto, y_base + 1.15 * cm, f'Dir: {empresa["direccion"]}')
        canvas.setFont('Helvetica-Bold', 8)
        canvas.drawString(x_texto, y_base + 0.65 * cm, 'RUC:')
        canvas.setFont('Helvetica', 8.5)
        canvas.drawString(x_texto + 0.85 * cm, y_base + 0.65 * cm, empresa['ruc'])
        canvas.setFont('Helvetica-Bold', 9)
        canvas.setFillColor(color_naranja)
        canvas.drawString(x_texto, y_base + 0.12 * cm, empresa['web'])

        canvas.restoreState()

    return dibujar_plantilla_nexos


# --- TU FUNCIÓN EXISTENTE (PRACTICANTES) ---
def generar_pdf_constancia(datos, formulario):
    # ... mantienes tu código actual ...
    pass


# --- NUEVA FUNCIÓN (TRABAJADORES) ---
def generar_pdf_certificado(usuario, formulario):
    buffer = BytesIO()
    documento = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=2.8 * cm,
        leftMargin=2.8 * cm,
        topMargin=1.8 * cm,
        bottomMargin=3.2 * cm,
    )

    est = obtener_estilos_base()
    historia = []

    logo = Path(settings.BASE_DIR) / 'apps/constancias/img/nexos_tiendas.png'
    if logo.exists():
        imagen = Image(str(logo), width=4.8 * cm, height=2.8 * cm)
        imagen.hAlign = 'LEFT'
        historia.extend([imagen, Spacer(1, 10)])

    historia.append(Paragraph('<u>CERTIFICADO DE TRABAJO</u>', est['titulo']))

    empresa = EMPRESAS[formulario['empresa']]
    tratamiento = escape(formulario.get('tratamiento', 'SR.'))
    nombre = escape(usuario['nombre_completo'])
    dni = escape(str(usuario['dni']))
    area = escape(formulario['area'].lower())
    cargo = escape(formulario['cargo'].upper())
    empresa_nombre = escape(empresa['nombre'])

    texto_principal = (
        f'Por medio de la presente certificamos que el/la {tratamiento} '
        f'<b>{nombre}</b>; identificado(a) con DNI No {dni} '
        f'ha laborado en nuestra empresa <b>{empresa_nombre}</b> '
        f'con RUC N° {empresa["ruc"]} en el área de {area} '
        f'como <b>{cargo}</b>.'
    )
    historia.append(Paragraph(texto_principal, est['cuerpo']))
    historia.append(Paragraph('Durante el siguiente periodo:', est['normal_sangria']))
    historia.append(Spacer(1, 8))

    datos_fechas = [
        [
            Paragraph('● &nbsp;&nbsp; <b>Fecha Inicio</b>', est['estilo_fecha']),
            Paragraph(f': {fecha_espanol(formulario["fecha_inicio"], cero_izquierda=True)}.', est['estilo_fecha']),
        ],
        [
            Paragraph('● &nbsp;&nbsp; <b>Fecha Término</b>', est['estilo_fecha']),
            Paragraph(f': {fecha_espanol(formulario["fecha_fin"], cero_izquierda=True)}.', est['estilo_fecha']),
        ],
    ]
    tabla_fechas = Table(datos_fechas, colWidths=[4.8 * cm, 7.2 * cm])
    tabla_fechas.setStyle(TableStyle([
        ('LEFTPADDING', (0, 0), (-1, -1), 35),
        ('RIGHTPADDING', (0, 0), (-1, -1), 0),
        ('TOPPADDING', (0, 0), (-1, -1), 2),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 2),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    historia.append(tabla_fechas)
    historia.append(Spacer(1, 16))

    historia.append(Paragraph(
        'Es destacable que durante su labor y permanencia en nuestra empresa '
        'ha demostrado responsabilidad, honradez y eficiencia.',
        est['cuerpo'],
    ))
    historia.append(Paragraph(
        'Expedimos el certificado a solicitud del interesado(a) '
        'para los fines que vea conveniente.',
        est['cuerpo'],
    ))
    historia.append(Spacer(1, 18))

    lugar = escape(formulario['lugar_emision'])
    fecha_emision = fecha_espanol(timezone.localdate(), cero_izquierda=True)
    historia.append(Paragraph(f'{lugar}, {fecha_emision}.', est['normal_sangria']))

    historia.extend([
        Spacer(1, 110),
        HRFlowable(width='42%', thickness=0.8, color=colors.black, hAlign='CENTER'),
        Spacer(1, 4),
        Paragraph('<b>Firma y sello del representante</b>', est['firma']),
    ])

    plantilla = crear_plantilla_nexos(empresa)
    documento.build(historia, onFirstPage=plantilla, onLaterPages=plantilla)
    buffer.seek(0)
    return buffer.getvalue()
