# ADR 003: Exposición con CloudFront y ALB

## Contexto

El frontend debe tener un punto de entrada público y enrutar las solicitudes a los servicios sin exponerlos individualmente.

## Opciones evaluadas

- Exponer cada servicio con un balanceador público.
- Usar ALB como entrada y CloudFront como distribución pública.
- Exponer un único balanceador sin CDN.

## Decisión

Adoptar CloudFront delante de un Application Load Balancer (ALB). El ALB enruta `/api/canchas`, `/api/reservas` y `/api/pagos` a sus respectivos servicios y las demás rutas al frontend. Los servicios y la base de datos permanecen privados.

## Consecuencias

Se centraliza TLS y el punto de entrada, con posibilidad de caché para contenido estático. La configuración de origen, invalidaciones, encabezados y reglas del ALB debe evitar cachear respuestas de API. Esta plantilla local no aprovisiona CloudFront ni ALB.

## Costo

CloudFront y ALB generan cargos según uso; también pueden aplicar cargos de transferencia, solicitudes y balanceo. Validar región y tráfico en AWS Pricing Calculator antes de habilitarlos.
