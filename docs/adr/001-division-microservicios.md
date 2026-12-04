# ADR 001: División en microservicios

## Contexto

CanchaYa Cloud necesita administrar canchas, reservas y pagos con ciclos de cambio y responsabilidades diferenciados.

## Opciones evaluadas

- Una aplicación monolítica.
- Tres microservicios: canchas, reservas y pagos.

## Decisión

Separar el dominio en tres servicios FastAPI. Reservas consulta Canchas para validar el recurso; Pagos solicita a Reservas la confirmación después del pago simulado.

## Consecuencias

Cada servicio se puede desarrollar y desplegar por separado. Las llamadas entre servicios requieren configuración de URLs, manejo explícito de fallas y observabilidad; una transacción distribuida no está incluida.

## Costo

La separación aumenta el consumo y la operación de contenedores frente a un monolito. En desarrollo local se ejecutan juntos con Docker Compose; estimar los recursos AWS en la calculadora antes de desplegar.
