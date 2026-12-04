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

CloudFront y su Origin Access Control (OAC) para el bucket privado de S3 están definidos en `infra/terraform/main.tf`. El Application Load Balancer se aprovisiona mediante AWS Load Balancer Controller al reconciliar `k8s/03-ingress.yaml`; después se configura su DNS como origen `/api/*` de CloudFront. Así se centraliza TLS para los usuarios y se puede cachear contenido estático, mientras las respuestas de API se envían sin caché.

## Costo

CloudFront y ALB generan cargos según uso; también pueden aplicar cargos de transferencia, solicitudes y balanceo. Validar región y tráfico en AWS Pricing Calculator antes de habilitarlos.
