# Informe técnico final — CanchaYa Cloud

**Fecha:** 4 de diciembre de 2026  
**Estado:** Informe elaborado a partir del repositorio y de la información de despliegue proporcionada para AWS Academy.

> **Alcance de verificación:** el inventario AWS de este informe se consigna como reportado por el responsable del proyecto. La llamada de solo lectura `aws sts get-caller-identity` desde esta sesión devolvió `InvalidClientTokenId`; por lo tanto, no fue posible verificar directamente el estado actual de los recursos en la cuenta.

## 1. Datos Generales del Proyecto

| Dato | Valor |
|---|---|
| Proyecto | CanchaYa Cloud (AP10) |
| Autor | Luis Wilfredo Torres Benavente |
| Repositorio | [LuisTorresBenavente/oas-final-torres](https://github.com/LuisTorresBenavente/oas-final-torres) |
| Cuenta AWS | `590184068430` |
| Región | `us-east-1` |

## 2. Resumen Ejecutivo y Caso de Uso

CanchaYa Cloud digitaliza el descubrimiento y la reserva de canchas sintéticas, con un flujo de pago simulado para confirmar las reservas. El sistema contempla dos roles:

- **Administrador:** registra y mantiene canchas, sus deportes, precio por hora y estado activo.
- **Cliente:** consulta el catálogo, crea una reserva y registra el pago simulado.

Los cuatro flujos end-to-end son:

1. **Publicar cancha:** el Administrador registra una cancha y esta aparece en el catálogo.
2. **Consultar catálogo:** el Cliente revisa canchas, deporte, precio y estado.
3. **Crear reserva:** el Cliente selecciona cancha, fecha y hora. Reservas consulta a Canchas para validar que exista y, si la validación es satisfactoria, guarda la reserva como `PENDIENTE`.
4. **Pagar y confirmar:** Pagos registra el pago simulado y solicita a Reservas cambiar el estado a `CONFIRMADA`.

El caso de negocio y sus actores se describen en [caso.md](caso.md).

## 3. Arquitectura del Sistema

### Diagrama

- Diagrama exportado: [arquitectura.png](arquitectura.png).
- Fuente editable de diagrams.net: [arquitectura.drawio](arquitectura.drawio).

### Microservicios y contratos

Los servicios están implementados en Python con FastAPI, SQLAlchemy y PostgreSQL. Todos exponen `GET /health`; el tráfico entre ellos se realiza por los Services internos `ClusterIP` de Kubernetes.

| Servicio | Puerto | Responsabilidad y endpoints principales | Tabla propietaria |
|---|---:|---|---|
| `canchas-service` | 8001 | `GET /api/canchas`, `POST /api/canchas`, `GET /api/canchas/{id}` | `canchas` |
| `reservas-service` | 8002 | `GET /api/reservas`, `POST /api/reservas`, `PATCH /api/reservas/{id}/confirmar` | `reservas` |
| `pagos-service` | 8003 | `GET /api/pagos`, `POST /api/pagos` | `pagos` |

Reservas valida `cancha_id` mediante HTTP GET a Canchas antes de persistir. Pagos llama por HTTP PATCH a Reservas para confirmarla. El pago es una simulación: no se integra una pasarela financiera.

### Frontend y entrada de tráfico

El frontend estático y adaptable a móviles está en [frontend/index.html](../frontend/index.html). En AWS, la ruta prevista es:

```text
Usuarios -> CloudFront -> S3 privado con OAC
                         /api/* -> ALB -> Ingress EKS -> microservicio
```

El bucket privado entrega los archivos estáticos a través de Origin Access Control. El Ingress enruta `/api/canchas`, `/api/reservas` y `/api/pagos` a sus respectivos Services. El manifiesto de entrada es [03-ingress.yaml](../k8s/03-ingress.yaml).

### Persistencia

Los servicios comparten una instancia PostgreSQL, pero cada dominio es dueño de su propia tabla: `canchas`, `reservas` o `pagos`. El aislamiento es lógico; las tablas no se comparten ni dependen de claves foráneas entre servicios. Esta decisión se desarrolla en [ADR 002](adr/002-base-datos-aislada.md).

## 4. Decisiones Arquitectónicas (ADRs)

- **ADR 001 — División en microservicios:** separa canchas, reservas y pagos por responsabilidad; acepta el costo adicional de operar servicios distribuidos.
- **ADR 002 — Base de datos aislada:** usa una instancia PostgreSQL común en el despliegue inicial, con propiedad lógica de tablas por servicio para reducir costo y acoplamiento.
- **ADR 003 — Exposición CloudFront/ALB:** CloudFront distribuye el frontend desde S3 privado con OAC; AWS Load Balancer Controller crea el ALB a partir del Ingress y atiende las rutas API.

Los documentos completos están en [docs/adr/](adr/).

## 5. Infraestructura como Código (Terraform) y Despliegue en AWS

### Infraestructura definida

La infraestructura se describe principalmente en [infra/terraform/main.tf](../infra/terraform/main.tf), con proveedor y backend en [versions.tf](../infra/terraform/versions.tf), variables en [variables.tf](../infra/terraform/variables.tf) y salidas en [outputs.tf](../infra/terraform/outputs.tf).

- **Red:** VPC `10.0.0.0/16` en `us-east-1a` y `us-east-1b`, con dos subredes públicas, dos privadas y un único NAT Gateway.
- **EKS:** clúster `canchaya-eks`, Kubernetes `1.36`, y Managed Node Group `canchaya-workers` con dos instancias `t3.small`.
- **ECR:** repositorios `canchas-service`, `reservas-service` y `pagos-service`; `force_delete` permite eliminarlos junto con las imágenes al destruir.
- **RDS:** PostgreSQL 16.4, `db.t4g.micro`, 20 GB `gp3`, cifrado, Single-AZ y no público. El Security Group limita el ingreso TCP 5432 al Security Group de los nodos EKS.
- **Secrets Manager:** el secreto `canchaya/database` contiene `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` y `DB_PASSWORD`.
- **S3 y CloudFront:** bucket privado para `index.html`, cifrado y con OAC. Terraform agrega el origen ALB y el comportamiento `/api/*` cuando se entregan el DNS y el sufijo ARN del ALB.
- **Monitoreo:** SNS para notificaciones por correo; alarma de CPU RDS configurada a 80% por dos períodos de cinco minutos, y alarma ALB de errores 5XX creada cuando se conoce el ALB.
- **Etiquetas:** los recursos etiquetables reciben `Proyecto=AP10` y `Alumno=torres`.

El backend remoto utiliza S3, cifrado y `use_lockfile=true`. Su bucket debe existir antes de `terraform init`.

### Estado AWS Academy reportado

El responsable informa que los siguientes recursos están aprovisionados y activos en la cuenta `590184068430`, región `us-east-1`:

| Recurso reportado | Identificador o detalle |
|---|---|
| Backend remoto Terraform | S3 `canchaya-tfstate-590184068430`, cifrado AES256 |
| VPC | `canchaya-vpc` |
| Clúster EKS y workers | `canchaya-eks`; node group `canchaya-workers` |
| Add-ons EKS | `coredns`, `kube-proxy`, `vpc-cni` |
| Repositorios ECR | `canchas-service`, `reservas-service`, `pagos-service` |
| Secreto RDS | Secrets Manager `canchaya/database` |
| Bucket frontend | `canchaya-frontend-590184068430` |
| Alertas | SNS `canchaya-alerts`, suscripción por correo confirmada |

Este estado se basa en la información proporcionada y no en una lectura de AWS desde esta sesión. El inventario recibido no confirma por separado el estado activo de RDS, la distribución CloudFront, el ALB/Ingress ni las alarmas; conviene validarlos con credenciales vigentes y el estado remoto de Terraform.

### Adaptaciones reportadas para el sandbox

Para AWS Academy (`voclabs`) se reportan estas restricciones y adaptaciones:

- Se reutiliza el rol institucional `LabRole` en lugar de crear roles IAM y relaciones OIDC dinámicas.
- Se usan IDs fijos de políticas administradas CloudFront: `4135ea2d-6df8-44a3-9df3-4b5a84be39ad` (`Managed-CachingDisabled`) y `216adef6-5c7f-47e4-b989-5492eafa07d3` (`Managed-AllViewer`).
- La política SCP educativa `Pvoclabs2` bloquea, según lo informado, `iam:CreateRole`, `iam:GetRole` y `s3:GetBucketObjectLockConfiguration`.

**Brecha respecto al código versionado:** el `main.tf` actual todavía declara roles IAM y un proveedor OIDC de GitHub, y consulta las políticas de CloudFront por nombre con data sources. Por ello, las adaptaciones de `LabRole` y de IDs fijos no están reflejadas en la configuración Terraform del repositorio y no se debe asumir que un `terraform apply` con la SCP descrita pueda reproducirlas sin reconciliar el código con el despliegue del sandbox.

## 6. Orquestación en Kubernetes, Ejecución Local y CI/CD

Los manifiestos se encuentran en [k8s/](../k8s/), no en `infra/k8s/`:

- `00-config.yaml`: Namespace, ConfigMap con las URLs internas y ServiceAccount.
- `01-secrets.yaml`: SecretProviderClass del Secrets Store CSI Driver para obtener de Secrets Manager las credenciales de PostgreSQL y sincronizarlas con un Secret de Kubernetes.
- `02-services.yaml`: tres Deployments y Services `ClusterIP`, con probes `/health`, requests/limits y usuario no root; incluye HPA de `canchas-service` con 1–4 réplicas y objetivo de CPU de 50%.
- `03-ingress.yaml`: Ingress `internet-facing` con AWS Load Balancer Controller y reglas hacia los tres microservicios.

Para desarrollo local, [docker-compose.yml](../docker-compose.yml) levanta PostgreSQL 15, los servicios en `8001–8003` y Nginx en `8080`, con proxy inverso para `/api/*`.

El pipeline [deploy.yml](../.github/workflows/deploy.yml) se activa con cambios de `services/canchas-service/**` en `main`, construye y publica la imagen etiquetada con los primeros siete caracteres del SHA y actualiza el Deployment mediante `kubectl set image`. El workflow del repositorio requiere `AWS_ROLE_ARN`, región y nombre del clúster; su uso bajo la restricción SCP debe coordinarse con la adaptación de identidad realmente habilitada en AWS Academy.

## 7. Análisis de Costos y Recomendaciones FinOps

[costos.md](costos.md) incluye plantillas para registrar sesiones y elaborar una estimación con AWS Pricing Calculator; **no contiene importes mensuales ni sesiones rellenadas**.

Los principales componentes facturables son EKS, dos instancias EC2 `t3.small`, NAT Gateway y transferencia de datos, RDS `db.t4g.micro`, ALB, CloudFront, almacenamiento y solicitudes S3/ECR, y logs/monitoreo. El NAT Gateway, EKS, RDS y ALB pueden generar costos mientras permanecen activos, aunque el tráfico sea bajo.

Recomendaciones:

1. Registrar las horas activas, créditos y observaciones en la plantilla y calcular costos para `us-east-1`.
2. Apagar o destruir recursos no necesarios al terminar las pruebas.
3. Antes de destruir, eliminar el Ingress y esperar que AWS Load Balancer Controller retire el ALB.
4. Ejecutar `terraform destroy -var-file=terraform.tfvars` desde `infra/terraform`; conservar el bucket de estado hasta confirmar que no se requiere más el state.
5. Validar los costos reales en AWS Billing/Cost Explorer y el consumo de créditos de AWS Academy.

## 8. Conclusiones

CanchaYa Cloud define una arquitectura de microservicios con persistencia segregada por dominio, entrada web unificada, despliegue en EKS y pipeline para actualizar Canchas. La infraestructura Terraform contempla red, cómputo, base de datos, almacenamiento, distribución de contenido y alertas.

Para cerrar la entrega con trazabilidad operativa, se recomienda verificar los recursos del inventario reportado con credenciales AWS vigentes, completar la estimación FinOps y reconciliar la configuración Terraform de IAM/OIDC y las políticas CloudFront con las restricciones efectivas del sandbox antes de volver a aplicar la infraestructura.
