# Modelo Relacional Normalizado en 3FN (`sistema_horarios_pro`)

Las **Claves Primarias** se muestran en <u>**negrita y subrayado**</u>.
Las **Claves Foráneas** están marcadas como `(fk)`.

* **EMPRESA** (<u>**id_empresa**</u>, nombre, cif¹)

* **DEPARTAMENTO** (<u>**id_departamento**</u>, id_empresa (fk), nombre, es_rotativo)
  donde
  `{id_empresa (fk) referencia a EMPRESA.id_empresa}`

* **ZONA** (<u>**id_zona**</u>, id_empresa (fk), id_departamento² (fk), nombre_zona)
  donde
  `{id_empresa (fk) referencia a EMPRESA.id_empresa}`
  `{id_departamento (fk) referencia a DEPARTAMENTO.id_departamento}`

* **TURNO** (<u>**id_turno**</u>, nombre_turno, hora_inicio, hora_fin)

* **NECESIDAD_TURNO**³ (<u>**id_departamento (fk) + id_turno (fk)**</u>, empleados_necesarios)
  donde
  `{id_departamento (fk) referencia a DEPARTAMENTO.id_departamento}`
  `{id_turno (fk) referencia a TURNO.id_turno}`

* **EMPLEADO** (<u>**id_empleado**</u>, dni¹, nombre_completo, vivienda, fecha_registro)

* **CONTRATO_EMPRESA** (<u>**id_contrato**</u>, id_empleado (fk), id_empresa (fk), fecha_alta, fecha_baja², motivo_baja)
  donde
  `{id_empleado (fk) referencia a EMPLEADO.id_empleado}`
  `{id_empresa (fk) referencia a EMPRESA.id_empresa}`

* **AUSENCIA** (<u>**id_ausencia**</u>, id_empleado (fk), tipo, fecha_inicio, fecha_fin, fecha_notificacion, porcentaje_cobro)
  donde
  `{id_empleado (fk) referencia a EMPLEADO.id_empleado}`

* **PERMISO_DEPARTAMENTO**³ (<u>**id_empleado (fk) + id_departamento (fk)**</u>, puede_trabajar)
  donde
  `{id_empleado (fk) referencia a EMPLEADO.id_empleado}`
  `{id_departamento (fk) referencia a DEPARTAMENTO.id_departamento}`

* **CONTABILIZACION_ROTACION**³ (<u>**id_empleado (fk) + id_departamento (fk)**</u>, le_corresponde, veces_realizadas, completado_en_ciclo)
  donde
  `{id_empleado (fk) referencia a EMPLEADO.id_empleado}`
  `{id_departamento (fk) referencia a DEPARTAMENTO.id_departamento}`

* **HORARIO** (<u>**id_horario + id_empleado (fk)**</u>, id_departamento (fk), id_departamento_anterior² (fk), id_turno (fk), fecha¹, estado, en_historial, fecha_envio_historial², fecha_asignacion, ultima_modificacion)
  donde
  `{id_empleado (fk) referencia a EMPLEADO.id_empleado}`
  `{id_departamento (fk) referencia a DEPARTAMENTO.id_departamento}`
  `{id_departamento_anterior (fk) referencia a DEPARTAMENTO.id_departamento}`
  `{id_turno (fk) referencia a TURNO.id_turno}`
  *(Nota: `id_horario` guarda el entero `YYYYMMDD` compartido por todos los trabajadores del mismo día y se diferencia en la clave primaria compuesta junto con `id_empleado`.)*

* **FICHAJE** (<u>**id_fichaje + id_empleado (fk)**</u>, id_empresa (fk), id_horario² (fk), hora_entrada, hora_salida², minutos_extra)
  donde
  `{id_empleado (fk) referencia a EMPLEADO.id_empleado}`
  `{id_empresa (fk) referencia a EMPRESA.id_empresa}`
  `{(id_horario, id_empleado) (fk) referencia compuesta a HORARIO(id_horario, id_empleado) ON UPDATE CASCADE ON DELETE RESTRICT}`
  *(Nota: `id_fichaje` guarda el entero `YYYYMMDD` compartido por todos los operarios de un mismo día y se diferencia en la clave primaria compuesta junto con `id_empleado`.)*

* **SALARIO_HISTORICO** (<u>**id_salario**</u>, id_empleado (fk), precio_hora, fecha_inicio, fecha_fin²)
  donde
  `{id_empleado (fk) referencia a EMPLEADO.id_empleado}`

* **NOMINA** (<u>**id_nomina**</u>, id_empleado¹ (fk), id_empresa¹ (fk), anio¹, mes¹, importe_bruto)
  donde
  `{id_empleado (fk) referencia a EMPLEADO.id_empleado}`
  `{id_empresa (fk) referencia a EMPRESA.id_empresa}`

* **EXCEPCION_ACCESO** (<u>**id_excepcion**</u>, id_empleado (fk), id_zona (fk), tipo, autorizado_por⁴ (fk), fecha_validez)
  donde
  `{id_empleado (fk) referencia a EMPLEADO.id_empleado}`
  `{id_zona (fk) referencia a ZONA.id_zona}`
  `{autorizado_por (fk) referencia a EMPLEADO.id_empleado}`

* **ACCESO_ZONA** (<u>**id_acceso**</u>, id_empleado (fk), id_zona (fk), fecha_hora, permitido, validacion_horario, origen, id_excepcion² (fk))
  donde
  `{id_empleado (fk) referencia a EMPLEADO.id_empleado}`
  `{id_zona (fk) referencia a ZONA.id_zona}`
  `{id_excepcion (fk) referencia a EXCEPCION_ACCESO.id_excepcion}`

* **USUARIO_SESION** (<u>**id_usuario_sesion**</u>, id_empleado¹ (fk), username¹, password_hash, salt, rol_app, activo, intentos_fallidos, bloqueado, ultimo_acceso², fecha_creacion)
  donde
  `{id_empleado (fk) referencia a EMPLEADO.id_empleado}` (relación 1:1 con `EMPLEADO`)

---

### Notas al pie del Modelo Relacional:
* **¹ Clave candidata (`UNIQUE`):** `cif` en `EMPRESA`, `dni` en `EMPLEADO`, `(id_empleado, fecha)` en `HORARIO`, `(id_empleado, id_empresa, anio, mes)` en `NOMINA`, y `id_empleado` y `username` en `USUARIO_SESION`.
* **² Atributo o Clave foránea anulable (`NULL`):** `id_departamento` en `ZONA` (zona común), `fecha_baja` en `CONTRATO_EMPRESA` (contrato activo), `id_departamento_anterior` y `fecha_envio_historial` en `HORARIO`, `id_horario` y `hora_salida` en `FICHAJE`, `fecha_fin` en `SALARIO_HISTORICO` (tramo salarial vigente), `id_excepcion` en `ACCESO_ZONA` y `ultimo_acceso` en `USUARIO_SESION`.
* **³ Tabla intermedia nacida de una relación N:M:** `NECESIDAD_TURNO`, `PERMISO_DEPARTAMENTO` y `CONTABILIZACION_ROTACION`.
* **⁴ Doble referencia a `EMPLEADO`:** `id_empleado` identifica al trabajador que recibe el permiso puntual y `autorizado_por` identifica al jefe o encargado que autoriza la excepción (regla `id_empleado <> autorizado_por` y motivo obligatorio validados en MySQL por los triggers `trg_validar_excepcion_jefe` y `trg_validar_excepcion_jefe_upd`).
