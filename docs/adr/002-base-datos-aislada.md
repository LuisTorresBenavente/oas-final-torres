# ADR 002: Datos aislados por servicio

## Contexto

Los tres servicios requieren persistencia relacional en PostgreSQL y deben poder evolucionar sin modificar tablas ajenas.

## Opciones evaluadas

- Compartir tablas y modelos entre los servicios.
- Una instancia PostgreSQL compartida con tablas de propiedad exclusiva.
- Instancias o bases de datos físicas separadas por servicio.

## Decisión

En esta versión, usar una instancia/base PostgreSQL compartida y una tabla exclusiva por servicio (`canchas`, `reservas`, `pagos`). Cada servicio crea únicamente su propia tabla al iniciar.

## Consecuencias

Se reducen costos y complejidad operativa iniciales. La separación es lógica; la instancia compartida sigue siendo un dominio común de fallo y no se deben agregar relaciones foráneas entre tablas de servicios distintos.

## Costo

Menor que mantener tres instancias PostgreSQL. Considerar almacenamiento, respaldos y alta disponibilidad en RDS al estimar producción.
