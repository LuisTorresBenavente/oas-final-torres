# Caso de negocio: CanchaYa Cloud

## Problema

La reserva de canchas sintéticas suele coordinarse por mensajes o llamadas, lo que dificulta consultar disponibilidad, registrar reservas y confirmar pagos. CanchaYa Cloud centraliza este flujo en una aplicación web respaldada por servicios independientes.

## Tipos de usuarios

- **Administrador:** registra y mantiene la oferta de canchas, con su deporte, precio por hora y estado activo.
- **Cliente:** consulta las canchas, crea reservas y registra el pago simulado para confirmar una reserva.

## Casos de uso end-to-end

1. **Publicar una cancha:** el Administrador registra nombre, deporte y precio; el servicio de canchas la persiste y la muestra en el catálogo.
2. **Consultar canchas:** el Cliente carga el catálogo de canchas y revisa sus deportes, precios y estado.
3. **Reservar una cancha:** el Cliente elige cancha, fecha y hora; el servicio de reservas valida la cancha con el servicio de canchas y registra la reserva como `PENDIENTE`.
4. **Pagar y confirmar:** el Cliente registra un pago simulado asociado a una reserva; el servicio de pagos solicita su confirmación al servicio de reservas y, si tiene éxito, registra el pago.

## Microservicios y datos

Los servicios comparten una instancia PostgreSQL en el entorno inicial, pero cada uno es dueño exclusivo de su tabla. La separación es lógica, no implica bases de datos físicas independientes.

| Microservicio | Endpoints | Tabla PostgreSQL (propietaria) |
|---|---|---|
| Canchas (`8001`) | `GET /health`, `GET /api/canchas`, `POST /api/canchas`, `GET /api/canchas/{id}` | `canchas` (`id`, `nombre`, `deporte`, `precio_hora`, `activa`) |
| Reservas (`8002`) | `GET /health`, `GET /api/reservas`, `POST /api/reservas`, `PATCH /api/reservas/{id}/confirmar` | `reservas` (`id`, `cancha_id`, `cliente`, `fecha`, `hora`, `estado`) |
| Pagos (`8003`) | `GET /health`, `GET /api/pagos`, `POST /api/pagos` | `pagos` (`id`, `reserva_id`, `monto`, `metodo`, `estado`, `fecha_pago`) |
