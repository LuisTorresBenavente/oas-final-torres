# CanchaYa Cloud

> **Video de presentación:** _Agregar aquí el enlace al video._

Aplicación para registrar canchas, reservar horarios y simular pagos. La infraestructura AWS se administra con Terraform; EKS recibe los manifiestos declarativos de `k8s/`. El ALB de entrada lo reconcilia el AWS Load Balancer Controller a partir del Ingress de Kubernetes.

## Requisitos

- Docker Desktop con Docker Compose.
- AWS CLI autenticado con permisos para crear VPC, EKS, RDS, IAM, S3, CloudFront, ECR, CloudWatch y SNS.
- Terraform `>= 1.10`, `kubectl`, Helm y, para publicar imágenes, Docker.
- GitHub CLI `gh` para configurar variables del repositorio CI/CD.
- Confirmar la suscripción SNS desde el correo recibido.

**Costos:** EKS, NAT Gateway, RDS, ALB y CloudFront pueden generar cargos mientras están activos. Esta configuración usa un solo NAT Gateway, dos nodos `t3.small` y RDS Single-AZ para limitar el costo. Ejecuta `terraform destroy` al terminar la evaluación.

## Desarrollo local

```powershell
docker compose up --build
```

Abrir [http://localhost:8080](http://localhost:8080). La interfaz permite crear/listar canchas, reservar y registrar un pago de prueba. Detener los servicios con `docker compose down`; para borrar también la base local, usar `docker compose down --volumes`.

## Despliegue completo en AWS

### 1. Preparar el bucket remoto de estado

El backend S3 guarda el estado cifrado y usa el lock nativo `use_lockfile`. S3 no puede crear este bucket durante el primer `terraform apply`, por lo que este es el único recurso AWS de prerrequisito que se crea antes de Terraform. Usa un nombre globalmente único:

```powershell
$AccountId = aws sts get-caller-identity --query Account --output text
$StateBucket = "canchaya-terraform-state-$AccountId"
aws s3api create-bucket --bucket $StateBucket --region us-east-1
aws s3api put-bucket-versioning --bucket $StateBucket --versioning-configuration Status=Enabled
aws s3api put-bucket-encryption --bucket $StateBucket --server-side-encryption-configuration '{"Rules":[{"ApplyServerSideEncryptionByDefault":{"SSEAlgorithm":"AES256"}}]}'
aws s3api put-public-access-block --bucket $StateBucket --public-access-block-configuration BlockPublicAcls=true,IgnorePublicAcls=true,BlockPublicPolicy=true,RestrictPublicBuckets=true
```

Editar `infra/terraform/versions.tf` y reemplazar `REPLACE_WITH_UNIQUE_CANCHAYA_STATE_BUCKET` por `$StateBucket`. No versionar otro bucket ni el archivo de variables.

### 2. Aprovisionar toda la infraestructura base

```powershell
Copy-Item infra/terraform/terraform.tfvars.example infra/terraform/terraform.tfvars
notepad infra/terraform/terraform.tfvars
```

Completar `alert_email` y `github_repository` (`owner/repository`). El proveedor AWS y la VPC están fijados a `us-east-1`. Inicializar y aplicar:

```powershell
Set-Location infra/terraform
terraform init
terraform fmt -recursive
terraform validate
terraform plan -var-file=terraform.tfvars
terraform apply -var-file=terraform.tfvars
$Registry = terraform output -raw ecr_registry
$Cluster = terraform output -raw eks_cluster_name
$VpcId = terraform output -raw vpc_id
Set-Location ../..
```

Terraform crea VPC pública/privada en dos AZ, un NAT Gateway, EKS con dos nodos `t3.small`, RDS privado, el secreto de credenciales, tres repositorios ECR, el bucket privado y CloudFront, alarmas base/SNS, los roles IRSA, y el proveedor/rol OIDC de GitHub. Revisar y confirmar el correo de SNS.

### 3. Conectar kubectl e instalar los complementos

```powershell
aws eks update-kubeconfig --region us-east-1 --name $Cluster
helm repo add secrets-store-csi-driver https://kubernetes-sigs.github.io/secrets-store-csi-driver/charts
helm repo update
helm upgrade --install csi-secrets-store secrets-store-csi-driver/secrets-store-csi-driver --namespace kube-system --create-namespace --set syncSecret.enabled=true --set enableSecretRotation=true
kubectl apply -f https://raw.githubusercontent.com/aws/secrets-store-csi-driver-provider-aws/main/deployment/aws-provider-installer.yaml
```

Instalar métricas para que funcione el HPA:

```powershell
helm repo add metrics-server https://kubernetes-sigs.github.io/metrics-server/
helm repo update
helm upgrade --install metrics-server metrics-server/metrics-server --namespace kube-system --create-namespace
```

Instalar AWS Load Balancer Controller con el rol IRSA creado por Terraform:

```powershell
helm repo add eks https://aws.github.io/eks-charts
helm repo update
$AlbRole = terraform -chdir=infra/terraform output -raw alb_controller_role_arn
$AlbRoleSetting = "serviceAccount.annotations.eks\.amazonaws\.com/role-arn=$AlbRole"
helm upgrade --install aws-load-balancer-controller eks/aws-load-balancer-controller --namespace kube-system --set clusterName=$Cluster --set region=us-east-1 --set vpcId=$VpcId --set serviceAccount.create=true --set serviceAccount.name=aws-load-balancer-controller --set-string $AlbRoleSetting
```

### 4. Publicar las tres imágenes iniciales y desplegar Kubernetes

Autenticarse en ECR, construir y publicar las imágenes con una etiqueta inicial:

```powershell
aws ecr get-login-password --region us-east-1 | docker login --username AWS --password-stdin $Registry
docker build -t "$Registry/canchas-service:initial" -f services/canchas-service/Dockerfile services/canchas-service
docker build -t "$Registry/reservas-service:initial" -f services/reservas-service/Dockerfile services/reservas-service
docker build -t "$Registry/pagos-service:initial" -f services/pagos-service/Dockerfile services/pagos-service
docker push "$Registry/canchas-service:initial"
docker push "$Registry/reservas-service:initial"
docker push "$Registry/pagos-service:initial"
```

Crear namespace, ConfigMap y ServiceAccount; asociar el rol que permite leer **solo** el secreto de base de datos. Aplicar los servicios, secretos e Ingress:

```powershell
kubectl apply -f k8s/00-config.yaml
$SecretsRole = terraform -chdir=infra/terraform output -raw secrets_reader_role_arn
kubectl annotate serviceaccount canchaya-secrets-reader --namespace canchaya "eks.amazonaws.com/role-arn=$SecretsRole" --overwrite
kubectl apply -f k8s/01-secrets.yaml
kubectl apply -f k8s/02-services.yaml
$Deployments = @(
  @{name="canchas-service"; image="$Registry/canchas-service:initial"},
  @{name="reservas-service"; image="$Registry/reservas-service:initial"},
  @{name="pagos-service"; image="$Registry/pagos-service:initial"}
)
foreach ($Deployment in $Deployments) {
  kubectl set image "deployment/$($Deployment.name)" "app=$($Deployment.image)" --namespace canchaya
}
kubectl apply -f k8s/03-ingress.yaml
kubectl get deployments,services,hpa,ingress --namespace canchaya
```

Las referencias de imagen del manifiesto son valores de ejemplo; el bucle `kubectl set image` las reemplaza por las imágenes publicadas en tu cuenta ECR.

El Secrets Store CSI Driver obtiene DB_HOST/PORT/NAME/USER/PASSWORD de Secrets Manager mediante IRSA y sincroniza el Secret de Kubernetes que consumen los servicios. Los Services de aplicación son privados (`ClusterIP`); el Ingress crea un ALB `internet-facing` y enruta cada prefijo API al microservicio correspondiente.

### 5. Enlazar CloudFront con el ALB y activar su alarma

Esperar a que el controller cree el ALB y consultar su DNS y sufijo ARN:

```powershell
kubectl get ingress canchaya-api --namespace canchaya --watch
$AlbDns = aws elbv2 describe-load-balancers --names canchaya-public-alb --query 'LoadBalancers[0].DNSName' --output text
$AlbArn = aws elbv2 describe-load-balancers --names canchaya-public-alb --query 'LoadBalancers[0].LoadBalancerArn' --output text
$AlbSuffix = ($AlbArn -split ':loadbalancer/')[1]
```

Completar la segunda aplicación Terraform: agrega el origen y comportamiento `/api/*` sin caché a CloudFront y crea la alarma de errores 5XX del ALB.

```powershell
Set-Location infra/terraform
Add-Content terraform.tfvars "alb_origin_domain = `"$AlbDns`""
Add-Content terraform.tfvars "alb_arn_suffix = `"$AlbSuffix`""
terraform apply -var-file=terraform.tfvars
$CloudFrontUrl = "https://$(terraform output -raw cloudfront_domain_name)"
Write-Output $CloudFrontUrl
Set-Location ../..
```

El origen S3 queda privado detrás de OAC; CloudFront sirve `index.html` por defecto y reenvía `/api/*` al ALB.

### 6. Habilitar CI/CD de GitHub Actions con OIDC

No se almacenan access keys. Configurar estas variables de repositorio con `gh` desde el checkout autenticado:

```powershell
$GithubRole = terraform -chdir=infra/terraform output -raw github_actions_role_arn
gh variable set AWS_ROLE_ARN --body $GithubRole
gh variable set AWS_REGION --body us-east-1
gh variable set EKS_CLUSTER_NAME --body $Cluster
```

El workflow `.github/workflows/deploy.yml` se ejecuta en cada `push` a `main` que modifique `services/canchas-service/**`; construye y publica esa imagen con los primeros siete caracteres del SHA y actualiza el Deployment en el namespace `canchaya`. El trust OIDC de IAM está limitado al repositorio y rama `main`.

### 7. Probar aplicación y carga

Visitar `$CloudFrontUrl` para los flujos desde el navegador. También se puede llamar la API:

```powershell
Invoke-RestMethod "$CloudFrontUrl/api/canchas"
```

Con `hey` instalado, ejecutar una carga moderada de un minuto:

```powershell
go install github.com/rakyll/hey@latest
hey -z 1m -c 10 "$CloudFrontUrl/api/canchas"
```

Alternativamente, crear un script sencillo de k6 y ejecutar diez usuarios virtuales durante un minuto:

```powershell
@'
import http from "k6/http";
import { check } from "k6";
export const options = { vus: 10, duration: "1m" };
export default function () {
  const response = http.get(`${__ENV.BASE_URL}/api/canchas`);
  check(response, { "HTTP 200": (r) => r.status === 200 });
}
'@ | Set-Content -Encoding utf8 load-test.js
k6 run -e "BASE_URL=$CloudFrontUrl" load-test.js
Remove-Item load-test.js
```

El endpoint es de lectura; usa una carga breve y observa HPA/CloudWatch para no incurrir en costos innecesarios.

## Destruir limpiamente

Primero eliminar el Ingress para que el AWS Load Balancer Controller borre el ALB que administra; esperar a que el ALB desaparezca antes de eliminar la VPC:

```powershell
kubectl delete -f k8s/03-ingress.yaml --ignore-not-found
kubectl delete namespace canchaya --wait=true
$AlbState = aws elbv2 describe-load-balancers --names canchaya-public-alb --query 'LoadBalancers[0].State.Code' --output text 2>$null
while ($AlbState -and $AlbState -ne "None") {
  Start-Sleep -Seconds 10
  aws elbv2 describe-load-balancers --names canchaya-public-alb *> $null
  if ($LASTEXITCODE -ne 0) { $AlbState = "None" }
  else { $AlbState = aws elbv2 describe-load-balancers --names canchaya-public-alb --query 'LoadBalancers[0].State.Code' --output text }
}
terraform -chdir=infra/terraform destroy -var-file=terraform.tfvars
```

Terraform elimina EKS, RDS, NAT/VPC, ECR (incluidas las imágenes), Secrets Manager, bucket frontend, CloudFront, SNS, alarmas y roles. El bucket remoto de estado **se conserva** intencionalmente para no borrar el estado; se puede eliminar separadamente solo cuando ya no se necesite. No borres credenciales locales ni cambies el backend a un bucket vacío antes de destruir.

## Estructura

- `services/`: servicios FastAPI dueños de sus propias tablas.
- `frontend/`: frontend estático servido por S3/CloudFront.
- `infra/terraform/`: recursos de red, EKS, RDS, ECR, S3, CloudFront, IAM y monitoreo.
- `k8s/`: configuración, CSI/Secrets Manager, Deployments, Services, HPA e Ingress.
- `.github/workflows/deploy.yml`: pipeline OIDC para el servicio de canchas.
- `docs/`: caso de negocio, costos y ADR.
