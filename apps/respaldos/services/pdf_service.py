from io import BytesIO
from datetime import datetime
from xml.sax.saxutils import escape

from django.utils import timezone

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    HRFlowable,
)


def _texto(valor):
    return escape(str(valor if valor not in (None, '') else '-'))


def _fecha(valor, formato='%d/%m/%Y %H:%M'):
    if valor is None:
        return '-'

    if isinstance(valor, datetime) and timezone.is_aware(valor):
        valor = timezone.localtime(valor)

    return valor.strftime(formato)


def _estadisticas(datos):
    resumen = datos.get('resumen', {})
    marcaciones = datos.get('marcaciones', [])

    puntual = 0
    tardanza = 0
    faltas = 0

    for m in marcaciones:
        estado = str(m.get('estado') or '').upper().strip()
        tipo = str(m.get('tipo') or '').upper().strip()

        if estado == 'FALTA' or tipo == 'FALTA':
            faltas += 1
        elif tipo != 'SALIDA' and estado == 'PUNTUAL':
            puntual += 1
        elif tipo != 'SALIDA' and estado == 'TARDANZA':
            tardanza += 1

    return {
        'dias_trabajados': resumen.get('dias_trabajados', 0),
        'total_horas': resumen.get('total_horas', 0),
        'faltas': resumen.get('total_faltas', faltas),
        'tardanzas': resumen.get('total_tardanzas', tardanza),
        'puntuales': resumen.get('total_puntuales', puntual),
    }

def _horarios_asignados(horarios, estilos):

    elementos = [
        Paragraph('HORARIOS ASIGNADOS', estilos['Seccion'])
    ]

    dias_semana = {
        1: 'Lunes',
        2: 'Martes',
        3: 'Miércoles',
        4: 'Jueves',
        5: 'Viernes',
        6: 'Sábado',
        7: 'Domingo',
    }

    if not horarios:
        elementos.append(
            Paragraph('No tiene horarios asignados.', estilos['Normal'])
        )
        return elementos

    for horario in horarios:

        dias = [
            dias_semana.get(dia, 'Desconocido')
            for dia in horario.get('dias', [])
        ]

        periodo_inicio = _fecha(
            horario.get('fecha_inicio'),
            '%d/%m/%Y'
        )

        periodo_fin = _fecha(
            horario.get('fecha_fin'),
            '%d/%m/%Y'
        ) if horario.get('fecha_fin') else 'Indefinido'

        entrada = _fecha(
            horario.get('hora_entrada'),
            '%H:%M'
        )

        salida = _fecha(
            horario.get('hora_salida'),
            '%H:%M'
        )
        informacion = [
            f"<b>Horario:</b> {_texto(horario.get('nombre'))}",
            f"<b>Periodo:</b> {periodo_inicio} - {periodo_fin}",
            f"<b>Días:</b> {_texto(', '.join(dias) or 'Sin días asignados')}",
            f"<b>Entrada:</b> {entrada}",
            f"<b>Salida:</b> {salida}",
        ]

        for linea in informacion:
            elementos.append(
                Paragraph(linea, estilos['Texto'])
            )

        elementos.append(Spacer(1, 3 * mm))

    return elementos

def generar_pdf(datos):
    buffer = BytesIO()

    documento = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        rightMargin=20 * mm,
        leftMargin=20 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title='Reporte de asistencia del trabajador',
        author='Sistema de Gestión de Asistencia',
    )

    estilos = getSampleStyleSheet()

    titulo = ParagraphStyle(
        'TituloReporte',
        parent=estilos['Title'],
        fontName='Helvetica-Bold',
        fontSize=17,
        leading=22,
        textColor=colors.HexColor('#263B5A'),
        alignment=1,
        spaceAfter=5 * mm,
    )

    subtitulo = ParagraphStyle(
        'Subtitulo',
        parent=estilos['Normal'],
        fontSize=9,
        textColor=colors.HexColor('#64748B'),
        alignment=1,
        spaceAfter=8 * mm,
    )

    seccion = ParagraphStyle(
        'Seccion',
        parent=estilos['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=11,
        leading=15,
        textColor=colors.HexColor('#263B5A'),
        spaceBefore=5 * mm,
        spaceAfter=2 * mm,
    )

    normal = ParagraphStyle(
        'Texto',
        parent=estilos['Normal'],
        fontSize=9,
        leading=14,
        textColor=colors.HexColor('#334155'),
        spaceAfter=2 * mm,
    )

    detalle = ParagraphStyle(
        'Detalle',
        parent=normal,
        leftIndent=4 * mm,
        fontSize=8.5,
        leading=12,
        spaceAfter=2 * mm,
    )

    usuario = datos['usuario']
    jornadas = datos.get('jornadas', [])
    estadisticas = _estadisticas(datos)

    elementos = [
        Paragraph('INFORME DE ASISTENCIA', titulo),
        Paragraph(
            'Historial de asistencia y horas trabajadas',
            subtitulo,
        ),
        HRFlowable(
            width='100%',
            thickness=1,
            color=colors.HexColor("#64748B"),
            spaceAfter=5 * mm,
        ),
        Paragraph('INFORMACIÓN DEL TRABAJADOR', seccion),
        Paragraph(
            f"<b>Nombre completo:</b> {_texto(usuario.get('nombre_completo'))}",
            normal,
        ),
        Paragraph(
            f"<b>DNI:</b> {_texto(usuario.get('dni'))}",
            normal,
        ),
        Paragraph(
            f"<b>Correo:</b> {_texto(usuario.get('correo'))}",
            normal,
        ),
        Paragraph(
            f"<b>Teléfono:</b> {_texto(usuario.get('telefono'))}",
            normal,
        ),
        Paragraph(
            f"<b>Rol:</b> {_texto(usuario.get('rol'))}",
            normal,
        ),
        * _horarios_asignados(
        datos.get('horarios', []),
        {'Seccion': seccion, 'Normal': normal, 'Texto': normal}
        ),
        Paragraph('RESUMEN DE ASISTENCIA', seccion),
        Paragraph(
            f"<b>Días trabajados:</b> {estadisticas['dias_trabajados']}",
            normal,
        ),
        Paragraph(
            f"<b>Horas trabajadas:</b> {round(estadisticas['total_horas'] or 0)} horas",
            normal,
        ),
        Paragraph(
            f"<b>Asistencias puntuales:</b> {estadisticas['puntuales']}",
            normal,
        ),
        Paragraph(
            f"<b>Asistencias tardías:</b> {estadisticas['tardanzas']}",
            normal,
        ),
        Paragraph(
            f"<b>Faltas:</b> {estadisticas['faltas']}",
            normal,
        ),
        Paragraph('DETALLE DE JORNADAS', seccion),
    ]

    if jornadas:
        for jornada in jornadas:
            fecha = _fecha(jornada.get('fecha'), '%d/%m/%Y')
            entrada = _fecha(jornada.get('entrada'), '%H:%M')
            salida = _fecha(jornada.get('salida'), '%H:%M')
            horas = jornada.get('horas')
            estado = jornada.get('estado', '-')

            elementos.append(
                Paragraph(
                    f"<b>{_texto(fecha)}</b> — "
                    f"Entrada: {_texto(entrada)} | "
                    f"Salida: {_texto(salida)} | "
                    f"Horas: {_texto(horas)} | "
                    f"Estado: {_texto(estado)}",
                    detalle,
                )
            )
    else:
        elementos.append(
            Paragraph('No se encontraron jornadas registradas.', normal)
        )

    elementos.extend([
        Spacer(1, 7 * mm),
        HRFlowable(
            width='100%',
            thickness=0.5,
            color=colors.HexColor('#CBD5E1'),
        ),
        Spacer(1, 3 * mm),
        Paragraph(
            f"Documento generado el {_fecha(timezone.now())}. "
            "Este reporte es de carácter informativo y no constituye un documento oficial.",
            ParagraphStyle(
                'Pie',
                parent=normal,
                fontSize=7.5,
                textColor=colors.HexColor('#64748B'),
            ),
        ),
    ])

    documento.build(elementos)
    buffer.seek(0)

    return buffer