from datetime import date
from django.db import transaction
from django.db.models import Q
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.horarios.models import Horario, AsignacionHorario, AsignacionDias
from apps.horarios.api.serializers import HorarioSerializer, AsignacionHorarioSerializer
from apps.usuarios.models import Usuarios

LIMITE_PRACTICANTES_POR_TURNO = 4
NOMBRES_DIAS = {1: 'Lunes', 2: 'Martes', 3: 'Miércoles', 4: 'Jueves', 5: 'Viernes', 6: 'Sábado', 7: 'Domingo'}


def es_administrador(user):
    rol = getattr(user, 'id_rol', None)
    nombre_rol = getattr(rol, 'nombre', '') if rol else ''
    return nombre_rol.strip().lower() == 'administrador'


def es_practicante(user):
    rol = getattr(user, 'id_rol', None)
    nombre_rol = getattr(rol, 'nombre', '') if rol else ''
    return nombre_rol.strip().lower() == 'practicante'


def obtener_franja_turno(horario):
    hora = getattr(horario, 'hora_entrada', None)
    if not hora:
        return None
    return 'manana' if hora.hour < 14 else 'tarde'


def validar_cupo_practicantes(usuario, franjas, fecha_inicio, fecha_fin):
    if not es_practicante(usuario) or not franjas:
        return None

    asignaciones_base = AsignacionHorario.objects.filter(
        estado_asignacion=True,
        usuarios_id_usuario__estado=True,
        usuarios_id_usuario__id_rol__nombre__iexact='practicante',
    ).exclude(usuarios_id_usuario=usuario)

    if fecha_fin:
        asignaciones_base = asignaciones_base.filter(fecha_inicio__lte=fecha_fin)
    asignaciones_base = asignaciones_base.filter(Q(fecha_fin__isnull=True) | Q(fecha_fin__gte=fecha_inicio))

    ocupados_por_franja = {'manana': set(), 'tarde': set()}
    for asig in asignaciones_base.select_related('horario_id_horario'):
        franja_asig = obtener_franja_turno(asig.horario_id_horario)
        if franja_asig in ocupados_por_franja:
            ocupados_por_franja[franja_asig].add(asig.usuarios_id_usuario_id)

    franjas_llenas = [
        'Mañana' if f == 'manana' else 'Tarde'
        for f in sorted(franjas)
        if len(ocupados_por_franja[f]) >= LIMITE_PRACTICANTES_POR_TURNO
    ]
    if franjas_llenas:
        return (
            f'Límite alcanzado: máximo {LIMITE_PRACTICANTES_POR_TURNO} practicantes '
            f'por turno. Turnos completos: {", ".join(franjas_llenas)}.'
        )
    return None


class HorarioListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        horarios = Horario.objects.all().order_by('hora_entrada', 'nombre')
        return Response(HorarioSerializer(horarios, many=True).data, status=status.HTTP_200_OK)

    def post(self, request):
        if not es_administrador(request.user):
            return Response({'detail': 'No tienes permisos para crear horarios.'}, status=status.HTTP_403_FORBIDDEN)

        data = request.data.copy()
        data.setdefault('estado_horario', True)
        data.setdefault('tolerancia_min', 10)

        serializer = HorarioSerializer(data=data)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


class HorarioDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def put(self, request, id_horario):
        if not es_administrador(request.user):
            return Response({'detail': 'No tienes permisos para editar horarios.'}, status=status.HTTP_403_FORBIDDEN)

        horario = Horario.objects.filter(pk=id_horario).first()
        if not horario:
            return Response({'detail': 'Horario no encontrado.'}, status=status.HTTP_404_NOT_FOUND)

        if AsignacionHorario.objects.filter(horario_id_horario=horario, estado_asignacion=True).exists():
            return Response(
                {'detail': 'No puedes editar este turno porque ya tiene colaboradores asignados.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = HorarioSerializer(horario, data=request.data, partial=True)
        if serializer.is_valid():
            serializer.save()
            return Response(serializer.data, status=status.HTTP_200_OK)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    def delete(self, request, id_horario):
        if not es_administrador(request.user):
            return Response({'detail': 'No tienes permisos para eliminar horarios.'}, status=status.HTTP_403_FORBIDDEN)

        horario = Horario.objects.filter(pk=id_horario).first()
        if not horario:
            return Response({'detail': 'Horario no encontrado.'}, status=status.HTTP_404_NOT_FOUND)

        if AsignacionHorario.objects.filter(horario_id_horario=horario, estado_asignacion=True).exists():
            return Response(
                {'detail': 'No puedes eliminar este turno porque está asignado a colaboradores activos.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        horario.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class AsignacionHorarioListCreateAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        asignaciones = (
            AsignacionHorario.objects.select_related('usuarios_id_usuario', 'usuarios_id_usuario__id_rol', 'horario_id_horario')
            .filter(estado_asignacion=True, usuarios_id_usuario__estado=True)
            .order_by('horario_id_horario__hora_entrada', 'usuarios_id_usuario__nombre')
        )
        return Response(AsignacionHorarioSerializer(asignaciones, many=True).data, status=status.HTTP_200_OK)

    def post(self, request):
        if not es_administrador(request.user):
            return Response({'detail': 'Solo el administrador puede asignar horarios.'}, status=status.HTTP_403_FORBIDDEN)

        usuario_id = request.data.get('usuarios_id_usuario')
        fecha_inicio = request.data.get('fecha_inicio') or str(date.today())
        fecha_fin = request.data.get('fecha_fin') or None

        bloques = request.data.get('bloques')
        if not bloques and request.data.get('horario_id_horario'):
            bloques = [{
                'horario_id_horario': request.data.get('horario_id_horario'),
                'dias': request.data.get('dias', []),
            }]

        if not usuario_id or not bloques:
            return Response(
                {'detail': 'Debes seleccionar un colaborador y al menos un bloque horario con sus días.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        usuario = Usuarios.objects.filter(pk=usuario_id, estado=True).first()
        if not usuario:
            return Response({'detail': 'Colaborador no encontrado.'}, status=status.HTTP_404_NOT_FOUND)

        dias_nuevos_totales = set()
        bloques_validados = []

        for idx, b in enumerate(bloques, start=1):
            h_id = b.get('horario_id_horario')
            dias_raw = b.get('dias', [])
            if not h_id or not dias_raw:
                return Response({'detail': f'Completa el turno y los días en el bloque #{idx}.'}, status=status.HTTP_400_BAD_REQUEST)

            horario = Horario.objects.filter(pk=h_id, estado_horario=True).first()
            if not horario:
                return Response({'detail': f'Turno no válido en el bloque #{idx}.'}, status=status.HTTP_404_NOT_FOUND)

            dias_limpios = sorted({int(d) for d in dias_raw if 1 <= int(d) <= 7})
            repetidos = dias_nuevos_totales.intersection(dias_limpios)
            if repetidos:
                lista_txt = ', '.join(NOMBRES_DIAS[d] for d in sorted(repetidos))
                return Response({'detail': f'Estás repitiendo días entre tus bloques: {lista_txt}.'}, status=status.HTTP_400_BAD_REQUEST)

            dias_nuevos_totales.update(dias_limpios)
            bloques_validados.append((horario, dias_limpios))

        asignaciones_previas = AsignacionHorario.objects.filter(
            usuarios_id_usuario=usuario,
            estado_asignacion=True,
        ).filter(Q(fecha_fin__isnull=True) | Q(fecha_fin__gte=fecha_inicio))

        dias_ocupados = set(
            AsignacionDias.objects.filter(
                asignacion_horario_id_asignacion__in=asignaciones_previas,
                dia_semana__in=dias_nuevos_totales,
            ).values_list('dia_semana', flat=True)
        )
        if dias_ocupados:
            lista_txt = ', '.join(NOMBRES_DIAS[d] for d in sorted(dias_ocupados))
            return Response({'detail': f'Este colaborador ya tiene un horario asignado para: {lista_txt}.'}, status=status.HTTP_400_BAD_REQUEST)

        franjas_solicitadas = {f for h, _ in bloques_validados if (f := obtener_franja_turno(h)) is not None}
        error_cupo = validar_cupo_practicantes(usuario, franjas_solicitadas, fecha_inicio, fecha_fin)
        if error_cupo:
            return Response({'detail': error_cupo}, status=status.HTTP_400_BAD_REQUEST)

        creadas = []
        with transaction.atomic():
            for horario, dias_limpios in bloques_validados:
                asignacion = AsignacionHorario.objects.create(
                    usuarios_id_usuario=usuario,
                    horario_id_horario=horario,
                    fecha_inicio=fecha_inicio,
                    fecha_fin=fecha_fin,
                    estado_asignacion=True,
                )
                AsignacionDias.objects.bulk_create([
                    AsignacionDias(asignacion_horario_id_asignacion=asignacion, dia_semana=d)
                    for d in dias_limpios
                ])
                creadas.append(asignacion)

        return Response(AsignacionHorarioSerializer(creadas, many=True).data, status=status.HTTP_201_CREATED)


class AsignacionHorarioDetailAPIView(APIView):
    permission_classes = [IsAuthenticated]

    def put(self, request, id_asignacion):
        return self._editar(request, id_asignacion)

    def patch(self, request, id_asignacion):
        return self._editar(request, id_asignacion)

    def _editar(self, request, id_asignacion):
        if not es_administrador(request.user):
            return Response({'detail': 'Solo el administrador puede editar asignaciones.'}, status=status.HTTP_403_FORBIDDEN)

        asignacion = AsignacionHorario.objects.select_related('usuarios_id_usuario', 'horario_id_horario').filter(pk=id_asignacion).first()
        if not asignacion:
            return Response({'detail': 'Asignación no encontrada.'}, status=status.HTTP_404_NOT_FOUND)

        usuario = asignacion.usuarios_id_usuario
        horario_id = request.data.get('horario_id_horario', asignacion.horario_id_horario_id)
        fecha_inicio = request.data.get('fecha_inicio') or asignacion.fecha_inicio
        fecha_fin = request.data.get('fecha_fin', asignacion.fecha_fin) or None

        horario = Horario.objects.filter(pk=horario_id, estado_horario=True).first()
        if not horario:
            return Response({'detail': 'Turno no válido.'}, status=status.HTTP_400_BAD_REQUEST)

        franja_nueva = obtener_franja_turno(horario)
        error_cupo = validar_cupo_practicantes(usuario, {franja_nueva} if franja_nueva else set(), fecha_inicio, fecha_fin)
        if error_cupo:
            return Response({'detail': error_cupo}, status=status.HTTP_400_BAD_REQUEST)

        dia_puntual = request.data.get('dia')
        if dia_puntual is not None:
            dia_num = int(dia_puntual)
            dias_actuales = list(
                AsignacionDias.objects.filter(asignacion_horario_id_asignacion=asignacion)
                .values_list('dia_semana', flat=True)
            )
            with transaction.atomic():
                if len(dias_actuales) <= 1 and dia_num in dias_actuales:
                    asignacion.horario_id_horario = horario
                    asignacion.fecha_inicio = fecha_inicio
                    asignacion.fecha_fin = fecha_fin
                    asignacion.save()
                    AsignacionDias.objects.filter(asignacion_horario_id_asignacion=asignacion).delete()
                    AsignacionDias.objects.create(asignacion_horario_id_asignacion=asignacion, dia_semana=dia_num)
                    resultado = asignacion
                else:
                    AsignacionDias.objects.filter(
                        asignacion_horario_id_asignacion=asignacion,
                        dia_semana=dia_num,
                    ).delete()
                    nueva = AsignacionHorario.objects.create(
                        usuarios_id_usuario=usuario,
                        horario_id_horario=horario,
                        fecha_inicio=fecha_inicio,
                        fecha_fin=fecha_fin,
                        estado_asignacion=True,
                    )
                    AsignacionDias.objects.create(asignacion_horario_id_asignacion=nueva, dia_semana=dia_num)
                    resultado = nueva

            return Response(AsignacionHorarioSerializer(resultado).data, status=status.HTTP_200_OK)

        dias_raw = request.data.get('dias')
        if dias_raw is not None:
            dias_nuevos = sorted({int(d) for d in dias_raw if 1 <= int(d) <= 7})
            if not dias_nuevos:
                return Response({'detail': 'Selecciona al menos un día.'}, status=status.HTTP_400_BAD_REQUEST)
        else:
            dias_nuevos = list(
                AsignacionDias.objects.filter(asignacion_horario_id_asignacion=asignacion)
                .values_list('dia_semana', flat=True)
            )

        otras = AsignacionHorario.objects.filter(
            usuarios_id_usuario=usuario,
            estado_asignacion=True,
        ).exclude(pk=asignacion.pk)
        if fecha_fin:
            otras = otras.filter(fecha_inicio__lte=fecha_fin)
        otras = otras.filter(Q(fecha_fin__isnull=True) | Q(fecha_fin__gte=fecha_inicio))

        dias_ocupados = set(
            AsignacionDias.objects.filter(
                asignacion_horario_id_asignacion__in=otras,
                dia_semana__in=dias_nuevos,
            ).values_list('dia_semana', flat=True)
        )
        if dias_ocupados:
            lista_txt = ', '.join(NOMBRES_DIAS[d] for d in sorted(dias_ocupados))
            return Response({'detail': f'Este colaborador ya tiene otra asignación activa en: {lista_txt}.'}, status=status.HTTP_400_BAD_REQUEST)

        with transaction.atomic():
            asignacion.horario_id_horario = horario
            asignacion.fecha_inicio = fecha_inicio
            asignacion.fecha_fin = fecha_fin
            asignacion.save()

            if dias_raw is not None:
                AsignacionDias.objects.filter(asignacion_horario_id_asignacion=asignacion).delete()
                AsignacionDias.objects.bulk_create([
                    AsignacionDias(asignacion_horario_id_asignacion=asignacion, dia_semana=d)
                    for d in dias_nuevos
                ])

        return Response(AsignacionHorarioSerializer(asignacion).data, status=status.HTTP_200_OK)

    def delete(self, request, id_asignacion):
        if not es_administrador(request.user):
            return Response({'detail': 'Solo el administrador puede eliminar asignaciones.'}, status=status.HTTP_403_FORBIDDEN)

        asignacion = AsignacionHorario.objects.filter(pk=id_asignacion).first()
        if not asignacion:
            return Response({'detail': 'Asignación no encontrada.'}, status=status.HTTP_404_NOT_FOUND)

        dia_param = request.query_params.get('dia')
        with transaction.atomic():
            if dia_param is not None:
                try:
                    dia_num = int(dia_param)
                except ValueError:
                    return Response({'detail': 'El día debe ser numérico.'}, status=status.HTTP_400_BAD_REQUEST)

                AsignacionDias.objects.filter(
                    asignacion_horario_id_asignacion=asignacion,
                    dia_semana=dia_num,
                ).delete()

                if not AsignacionDias.objects.filter(asignacion_horario_id_asignacion=asignacion).exists():
                    asignacion.delete()
            else:
                AsignacionDias.objects.filter(asignacion_horario_id_asignacion=asignacion).delete()
                asignacion.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)